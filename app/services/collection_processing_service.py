"""One admitted transaction per collection; review decisions belong to stage 13.3."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone

from app.domain.collection_comparison import compare_collection, project_observation
from app.domain.collection_json import parse_report
from app.domain.collection_processing import (CONFIGURATION_FIELDS, PARTITIONS, PROCESSING_BINDING,
    binding_metadata, resolve_binding, resolve_context_binding, controlled_proposal, validate_obligations,
    collection_service_obligations, comparison_algorithm_version)
from app.domain.enums import (PerfilUsuario, CollectionProcessingStatus as Processing,
    CollectionAssociationStatus as Association, CollectionReviewStatus, CollectionAttemptResult,
    RegistrationStatus, ServiceBehavior, ServiceOrderOrigin, ServiceOrderStatus, ServiceOrderTargetType)
from app.domain.models import CollectionAttempt, ServiceOrder, ServiceOrderAttendance, ServiceOrderEvidence
from app.extensions import db
from app.repositories.collection_repository import CollectionRepository
from app.repositories.collection_processing_repository import CollectionProcessingRepository
from app.repositories.registration_repository import RegistrationRepository
from app.repositories.service_order_attendance_repository import ServiceOrderAttendanceRepository
from app.services.service_authorization import require_actor
from app.services.asset_disposal_service import AssetDisposalService, DisposedAssetError
from app.services.configuration_continuity_service import ConfigurationContinuityService
from app.transactions import atomic_service_operation, rollback_preserving_error

# Onde o gabinete guarda a coleta de referência de cada grupo observado (kernel, boot, vídeo, rede...).
OBSERVATION_POINTERS = {'KERNEL': 'kernel_collection_id', 'BOOT': 'boot_collection_id',
    'SECURE_BOOT': 'secure_boot_collection_id', 'VIDEO': 'video_collection_id', 'AUDIO': 'audio_collection_id',
    'REDE': 'network_collection_id', 'USB': 'usb_collection_id'}
# Status que encerram uma OS.
TERMINAL = (ServiceOrderStatus.FINALIZADA, ServiceOrderStatus.CANCELADA)


# Erro de processamento com código e mensagem (fica gravado como diagnóstico da coleta).
class ProcessingConflict(ValueError):
    def __init__(self, code, message, field='collection'):
        self.diagnostics = [{'campo': field, 'codigo': code, 'mensagem': message}]
        super().__init__(message)


# PROCESSAMENTO DA COLETA: compara com a configuração confirmada, abre OS automática ou liga a coleta como evidência.
class CollectionProcessingService:
    # Monta o serviço com os repositórios de processamento e de coletas.
    def __init__(self):
        self.repository = CollectionProcessingRepository()
        self.receipts = CollectionRepository()

    # Confere que o id é um número inteiro positivo.
    @staticmethod
    def identity(value):
        if type(value) is not int or value <= 0:
            raise ValueError('A positive integer identity is required.')
        return value

    # Confere se o usuário é técnico ativo.
    @staticmethod
    def actor(user):
        return require_actor(user, (PerfilUsuario.TECNICO,))

    # Valida o motivo técnico: texto obrigatório.
    @staticmethod
    def reason(value):
        if not isinstance(value, str) or not value.strip() or len(value) > 65536 or '\x00' in value:
            raise ValueError('A non-empty technical reason is required.')
        return value.strip()

    # Confere que a data tem fuso horário e converte para UTC.
    @staticmethod
    def utc(value):
        if value is None or value.tzinfo is None or value.utcoffset() is None:
            raise ValueError('Persisted timestamps require a timezone.')
        return value.astimezone(timezone.utc)

    # Relê o JSON original guardado da coleta.
    def report(self, identity):
        parsed = parse_report(self.receipts.report_text(identity))
        if parsed.errors or not isinstance(parsed.value, dict):
            raise ProcessingConflict('REPORT_UNREADABLE', 'The preserved report cannot be interpreted.')
        return parsed.value

    # Copia a configuração confirmada do gabinete para um dicionário.
    @staticmethod
    def reference(configuration):
        return {key: deepcopy(getattr(configuration, key)) for key in CONFIGURATION_FIELDS}

    # Monta uma "configuração" a partir de uma coleta, só para comparar uma coleta com outra.
    @staticmethod
    def observed_reference(reference, report):
        # This adapter is for comparisons between observations, never a new
        # confirmed configuration. Omissions are checked separately by callers.
        projection = project_observation(report)
        comparison = {'after': projection['controlled']}
        proposal = controlled_proposal(reference, comparison)
        return {attr: proposal[stored] for attr, stored in CONFIGURATION_FIELDS.items()}

    # Trava o patrimônio, o gabinete, as coletas, as OS e os atendimentos dele, nessa ordem.
    def locked(self, identity, extra_orders=()):
        initial = self.receipts.find_by_id(self.identity(identity))
        if initial is None:
            raise LookupError('Collection not found.')
        tag, case_id = initial.asset_tag, initial.computer_case_id
        # Coleta de patrimônio sem gabinete precisa passar antes pelo cadastro inicial.
        if case_id is None:
            raise ProcessingConflict('REGISTRATION_REQUIRED', 'Route this receipt through initial registration first.')
        RegistrationRepository().lock_tag(tag)
        cases, collections, orders, attendances = self.repository.lock_graph([case_id], extra_orders)
        receipt = next((row for row in collections if row.id == identity), None)
        case = next((row for row in cases if row.id == case_id), None)
        if receipt is None or case is None or receipt.asset_tag != tag or case.asset_tag != tag:
            raise ProcessingConflict('CONTEXT_CHANGED', 'The collection target changed; refresh and retry explicitly.')
        return receipt, case, collections, orders, attendances

    # Processa uma coleta, a pedido de um técnico.
    @atomic_service_operation
    def process_collection(self, identity, user):
        actor = self.actor(user)
        return self._process_admitted(identity, actor)

    # Processa uma coleta pelo canal interno confiável.
    @atomic_service_operation
    def process_trusted_collection(self, identity):
        """Internal capability only: no HTTP route or synthetic technician."""
        return self._process_admitted(identity)

    # Encaminha ou processa a coleta; se falhar, desfaz tudo e grava o erro como diagnóstico.
    def _process_admitted(self, identity, actor=None):
        self.identity(identity)
        receipt = self.receipts.find_by_id(identity)
        if receipt is None:
            raise LookupError('Collection not found.')
        # Routing is a separate branch/case, with its existing single commit.
        # It never runs after processing effects, and does not call a public
        # committing operation inside the processing transaction.
        # Patrimônio novo, base de cadastro ou cadastro recusado: vai para o fluxo de cadastro, não para o processamento.
        if receipt.is_valid and (receipt.computer_case_id is None or receipt.processing_status in (
                Processing.REGISTRATION_BASE, Processing.NOT_APPLIED_REJECTION)):
            from app.services.registration_service import RegistrationService
            RegistrationService()._route(identity, actor)
            return self.receipts.find_by_id(identity)
        # Gabinete conhecido: trava, processa e confirma tudo numa transação só.
        try:
            receipt, case, collections, orders, attendances = self.locked(identity)
            if actor is not None:
                self.actor(actor)
            self._process(receipt, case, collections, orders, attendances)
            self.repository.commit()
            return receipt
        # Se deu erro, desfaz tudo e registra a tentativa com o diagnóstico (falta de permissão não é registrada).
        except Exception as error:
            # Admission is outside this try. Caller-owned work must never be
            # rolled back or committed by failure logging. No raw driver text,
            # report data or submitted values are recorded in diagnostics.
            rollback_preserving_error(db.session(), error)
            if isinstance(error, PermissionError):
                # A refused permission is not a processing failure of the
                # collection: no diagnostic attempt is recorded for it.
                raise
            if not db.session.is_active or db.session().get_transaction() is not None:
                # A failed cleanup must not be followed by a diagnostic commit
                # that could accidentally confirm the failed processing work.
                raise
            diagnostics = getattr(error, 'diagnostics', [{'campo': 'collection', 'codigo': 'PROCESSING_ERROR',
                'mensagem': 'Processing failed; no processing effects were confirmed. Retry after review.'}])
            try:
                self.receipts.add_attempt(CollectionAttempt(collection_id=identity,
                    result=CollectionAttemptResult.PROCESSING_FAILURE, received_at=datetime.now(timezone.utc),
                    errors=diagnostics))
                self.repository.commit()
            except Exception as logging_error:
                rollback_preserving_error(db.session(), error)
                error.add_note('Processing diagnostics could not be stored (' + type(logging_error).__name__ + ').')
            raise

    # PROCESSA A COLETA DE UM GABINETE CONHECIDO: o coração da comparação automática.
    def _process(self, receipt, case, collections, orders, attendances):
        # Coleta já processada não é processada de novo.
        if receipt.processing_status in (Processing.PROCESSED, Processing.HISTORICAL):
            return
        if not receipt.is_valid:
            raise ProcessingConflict('INVALID_RECEIPT', 'An invalid receipt cannot be processed.')
        # Gabinete baixado não recebe processamento.
        try:
            AssetDisposalService().require_eligible('COMPUTER_CASE', case.id)
        except DisposedAssetError as error:
            raise ProcessingConflict('ASSET_DISPOSED', str(error)) from error
        # Coleta que esperava cadastro só segue se o cadastro foi aprovado.
        if receipt.registration_request_id is not None:
            request = receipt.registration_request
            if request is None or request.status != RegistrationStatus.APPROVED:
                raise ProcessingConflict('REGISTRATION_NOT_APPROVED', 'Initial registration has not approved this waiting collection.')
        if receipt.processing_status not in (Processing.RECEIVED, Processing.WAITING_REGISTRATION):
            raise ProcessingConflict('STATE_NOT_ELIGIBLE', 'This collection is not eligible for known-case processing.')
        now = datetime.now(timezone.utc)
        # Data da coleta não pode estar mais de 5 minutos no futuro.
        collected = self.utc(receipt.collected_at)
        if collected > now + timedelta(minutes=5):
            raise ProcessingConflict('FUTURE_COLLECTION', 'The collection exceeds the five-minute future tolerance; retry when admissible.')
        by_id = {row.id: row for row in collections}
        # Precisa existir configuração confirmada para servir de base.
        configuration = self.repository.current_configuration(case.id)
        if configuration is None:
            raise ProcessingConflict('REFERENCE_MISSING', 'A confirmed configuration is required.')
        # COMPARA a configuração confirmada com a coleta (e os grupos observados com as últimas coletas de cada grupo).
        reference = self.reference(configuration)
        report = self.report(receipt.id)
        current = {group: self.report(getattr(case, pointer)) if getattr(case, pointer) else None
            for group, pointer in OBSERVATION_POINTERS.items()}
        comparison = compare_collection(reference, report, current,
            algorithm_version=comparison_algorithm_version(PROCESSING_BINDING))
        # Comparação inválida: nada é aplicado e os erros viram diagnóstico.
        if not comparison['valid']:
            error = ProcessingConflict('INVALID_COMPARISON', 'The complete comparison is invalid; no group was applied.')
            error.diagnostics = [{'campo': row['field'], 'codigo': row['code'], 'mensagem': row['message']}
                for row in comparison['errors']]
            raise error
        # Coleta mais antiga que a última já processada: fica como HISTÓRICA, sem efeito.
        latest = by_id.get(case.latest_eligible_collection_id)
        if latest is not None and collected <= self.utc(latest.collected_at):
            # Mesmo horário da última, mas com dados diferentes: conflito, pede verificação.
            if collected == self.utc(latest.collected_at) and not self.equivalent(reference, self.report(latest.id), report, True):
                raise ProcessingConflict('TEMPORAL_TIE_CONFLICT',
                    'Equal collection timestamps have divergent or unproven state (reference collection ' + str(latest.id) + ').')
            receipt.processing_status = Processing.HISTORICAL
            receipt.processed_at = now
            receipt.automatic_application = {'versao': 1, 'eventos': []}
            if collected == self.utc(latest.collected_at):
                receipt.association_status = Association.NOT_NEEDED
                receipt.association_context = {'versao': 1, 'avaliada_em': now.isoformat(),
                    'origem_configuracao_id': configuration.id, 'versao_comparacao': PROCESSING_BINDING,
                    'comparacao': binding_metadata(), 'componentes': [], 'candidatos': [], 'resultado': [],
                    'indeterminacoes': [], 'particoes': {}, 'avisos': [{'group': 'TIME',
                        'code': 'TEMPORAL_TIE_EQUIVALENT',
                        'message': 'Equivalent timed state retained as historical; no ID winner was selected.'}]}
            return
        # Grupos que mudaram e grupos que ficaram indeterminados.
        changed = set(comparison['changed_groups'])
        uncertain = [{'grupo': group, 'estado': item['status'], 'disponibilidade': item['after']['availability'],
            'codigo': item['reason']} for group, item in comparison['controlled'].items()
            if item['status'] == 'INDETERMINATE' or item.get('requires_conference')]
        # Contexto da associação: base usada, componentes que mudaram, candidatos e resultado.
        context = {'versao': 1, 'avaliada_em': now.isoformat(), 'origem_configuracao_id': configuration.id,
            'versao_comparacao': PROCESSING_BINDING, 'comparacao': binding_metadata(),
            'componentes': sorted(changed), 'candidatos': [], 'resultado': [],
            'indeterminacoes': uncertain, 'particoes': {}, 'proveniencia': deepcopy(comparison['provenance']),
            'avisos': deepcopy(comparison['ambiguities'])}
        # Para cada partição (hardware, sistema, firmware...), procura atendimentos abertos que esperam essa mudança.
        followup = False
        for partition, groups in PARTITIONS.items():
            differences = changed & groups
            active = self.partition_attendances(case.id, partition, orders, attendances)
            followup = followup or bool(active)
            if not differences and not active:
                continue
            obligations = set(differences)
            followup_groups = {group for row in active for group in self.obligations(row)} & groups
            obligations.update(followup_groups)
            state = {'componentes': sorted(obligations), 'novas_diferencas': sorted(differences),
                'acompanhamento': sorted(followup_groups), 'pendente': True, 'atendimentos': []}
            context['particoes'][partition] = state
            # Coverage is evaluated per component: a new RAM difference must
            # neither silence a proved CPU return nor expand that CPU service.
            # With no candidate service, new differences still share one OS per
            # partition instead of creating an OS for every component.
            # Avalia, componente por componente, quais atendimentos abertos podem receber esta coleta como evidência.
            evaluations = {group: [self.candidate(row, receipt, configuration, partition, {group},
                reference, report, orders) for row in active if group in differences or group in self.obligations(row)]
                for group in sorted(obligations)}
            evaluations = {group: [item for item in items if item['avaliacao'] != 'INCOMPATIVEL']
                for group, items in evaluations.items()}
            context['candidatos'].extend(item for items in evaluations.values() for item in items)
            # Mudança que nenhum atendimento espera: abre uma OS AUTOMÁTICA (origem coleta) e liga a coleta como evidência.
            unclaimed = {group for group in differences if not evaluations[group]}
            if unclaimed:
                row = self.create_automatic(receipt, configuration, partition, unclaimed, now)
                orders.append(row.service_order)
                attendances.append(row)
                evidence = self.link_evidence(receipt, row, configuration.id, unclaimed, changed, now)
                self.record_coverage(context, partition, evidence)
            # Mudança esperada por exatamente um atendimento, sem dúvida: liga a coleta como evidência dele.
            for group, candidates in evaluations.items():
                if group in unclaimed or len(candidates) != 1 or candidates[0]['avaliacao'] != 'INEQUIVOCO':
                    continue
                if comparison['controlled'][group]['status'] not in ('EQUAL', 'DIFFERENT'):
                    continue
                row = next(item for item in active if item.id == candidates[0]['atendimento_id'])
                evidence = self.link_evidence(receipt, row, configuration.id, {group}, changed, now)
                self.record_coverage(context, partition, evidence)
            self.refresh_partition(context, partition)
        # Grava o contexto e diz se a associação ficou ligada, sem necessidade ou à espera de definição técnica.
        receipt.association_context = context
        self.set_association_state(receipt)
        # Se algo mudou, abre a REVISÃO da configuração (pendente) com a proposta da nova configuração.
        if changed or followup:
            self.prepare_evidence_review(receipt, configuration, reference, comparison, now)
        # Atualiza as referências dos grupos observados e dos detalhes de processador e placa.
        events = self.apply_observations(case, receipt, configuration, comparison, by_id, now)
        # Atualiza a última coleta relevante (que trouxe algo diferente) e a última coleta processada.
        relevant = by_id.get(case.latest_relevant_collection_id)
        if relevant is None or not self.equivalent(reference, self.report(relevant.id), report):
            case.latest_relevant_collection_id = receipt.id
        case.latest_eligible_collection_id = receipt.id
        receipt.processing_status = Processing.PROCESSED
        receipt.processed_at = now
        receipt.automatic_application = {'versao': 1, 'eventos': events}

    # Diz se duas coletas mostram o mesmo estado (comparando uma com a outra).
    def equivalent(self, reference, before, after, include_observed=False):
        prior = project_observation(before)
        current = project_observation(after)
        comparison = compare_collection(self.observed_reference(reference, before), after,
            {group: before for group in OBSERVATION_POINTERS},
            algorithm_version=comparison_algorithm_version(PROCESSING_BINDING))
        if not comparison['valid']:
            return False
        # Unknown correspondence must remain visible instead of disappearing
        # through a hash or Python equality of two missing values.
        for group, item in comparison['controlled'].items():
            if (group in ('BIOS', 'SO') and current['controlled'][group]['availability'] in ('ABSENT', 'NULL')
                    and item['status'] == 'NOT_OBSERVED' and not include_observed):
                # Optional omission preserves known controlled state; it is not
                # new controlled information that invalidates a conference.
                continue
            if prior['controlled'][group]['availability'] != current['controlled'][group]['availability']:
                return False
            if prior['controlled'][group]['availability'] in ('ABSENT', 'NULL') and item['status'] == 'NOT_OBSERVED':
                # Equal omissions of an optional group are no new controlled
                # observation. A known-but-unresolved CPU/firmware comparison
                # still fails below instead of disappearing as equality.
                continue
            if item['status'] != 'EQUAL':
                return False
        return not include_observed or all(item['status'] == 'EQUAL' for item in comparison['observed'].values())

    # Componentes que um atendimento precisa comprovar (do serviço de coleta ou das ações planejadas).
    @staticmethod
    def obligations(attendance):
        service = attendance.context.get('servico_coleta')
        if service is not None:
            return collection_service_obligations(attendance.context)
        return {'PLACA_MAE' if item['componente'] == 'PLACA' else item['componente']
            for item in attendance.actions if item.get('prevista') is True}

    # Atendimentos abertos deste gabinete que tratam da partição informada.
    def partition_attendances(self, case_id, partition, orders, attendances):
        by_id = {row.id: row for row in orders}
        result = []
        for row in attendances:
            order = by_id.get(row.service_order_id)
            if row.computer_case_id != case_id or row.completed_at or order is None or order.status in TERMINAL:
                continue
            if row.required_behavior != ServiceBehavior.OBSERVABLE:
                continue
            service = row.context.get('servico_coleta')
            if service and service.get('particao') == partition:
                result.append(row)
            elif not service and order.classification_rules:
                components = {item['componente'] for item in order.classification_rules['acoes_permitidas']}
                aliases = {'PLACA' if group == 'PLACA_MAE' else group for group in PARTITIONS[partition]}
                if components & aliases:
                    result.append(row)
        return result

    # AVALIA SE UM ATENDIMENTO PODE RECEBER ESTA COLETA COMO EVIDÊNCIA: inequívoco, incompatível ou precisa de definição técnica.
    def candidate(self, attendance, receipt, configuration, partition, groups, reference, report, orders):
        result = {'particao': partition, 'atendimento_id': attendance.id, 'os_id': attendance.service_order_id,
            'componentes': sorted(groups), 'acoes': deepcopy(attendance.actions),
            'configuracao_referencia_id': attendance.reference_configuration_id,
            'coleta_origem_divergencia_id': attendance.divergence_source_collection_id,
            'evidencias_consideradas': [row.id for row in self.repository.evidences(attendance_ids=[attendance.id])],
            'avaliacao': 'DEFINICAO_TECNICA', 'motivo': 'Origin or planned service requires technical definition.'}
        # A continuidade entre a configuração de referência do atendimento e a coleta tem que estar provada.
        continuity = ConfigurationContinuityService().evaluate(attendance, configuration, receipt, groups)
        result['continuidade'] = continuity
        if continuity['status'] != 'PROVEN':
            result.update(avaliacao='INCOMPATIVEL' if continuity['status'] == 'INCOMPATIBLE' else 'DEFINICAO_TECNICA',
                motivo=continuity['reason'])
            return result
        # Os componentes têm que estar entre as obrigações do atendimento.
        if not groups <= self.obligations(attendance):
            return result
        order = next(row for row in orders if row.id == attendance.service_order_id)
        # A coleta tem que ser depois da abertura da OS e depois da intervenção.
        if self.utc(receipt.collected_at) < self.utc(order.opened_at):
            result['motivo'] = 'Collection predates service opening; it cannot prove a later intervention.'
            return result
        if attendance.intervention_at and self.utc(receipt.collected_at) <= self.utc(attendance.intervention_at):
            result['motivo'] = 'Collection is not strictly later than the intervention.'
            return result
        # Compara com a coleta de origem da divergência e com a base: é inequívoco se o estado bate com um dos dois.
        origin_id = continuity.get('source_collection_id') or attendance.divergence_source_collection_id
        if origin_id is None:
            return result
        origin = self.report(origin_id)
        origin_projection = project_observation(origin)
        projected = project_observation(report)
        current_version = comparison_algorithm_version(PROCESSING_BINDING)
        against_origin = compare_collection(self.observed_reference(reference, origin), report, algorithm_version=current_version)
        against_base = compare_collection(reference, report, algorithm_version=current_version)
        if not against_origin['valid'] or not against_base['valid']:
            return result
        same_origin = all(origin_projection['controlled'][group]['availability'] == 'KNOWN'
            and projected['controlled'][group]['availability'] == 'KNOWN'
            and against_origin['controlled'][group]['status'] == 'EQUAL' for group in groups)
        returned = all(against_base['controlled'][group]['status'] == 'EQUAL' for group in groups)
        if same_origin or returned:
            result.update(avaliacao='INEQUIVOCO', motivo='Same service, reference, obligation and observed origin/return.')
        return result

    # CRIA A OS AUTOMÁTICA: OS de gabinete, origem coleta, com um atendimento ligado à configuração de referência.
    def create_automatic(self, receipt, configuration, partition, groups, now):
        order = ServiceOrder(origin=ServiceOrderOrigin.COLLECTION, required_behavior=ServiceBehavior.OBSERVABLE,
            target_type=ServiceOrderTargetType.COMPUTER_CASE, computer_case_id=receipt.computer_case_id,
            status=ServiceOrderStatus.ABERTA, opened_at=now)
        self.repository.add(order)
        self.repository.flush()
        context = ServiceOrderAttendanceRepository().context('COMPUTER_CASE', receipt.computer_case_id)
        context['servico_coleta'] = {'versao': 1, 'particao': partition, 'componentes_obrigatorios': sorted(groups)}
        row = ServiceOrderAttendance(service_order_id=order.id, target_type=ServiceOrderTargetType.COMPUTER_CASE,
            computer_case_id=receipt.computer_case_id, registered_at=now, context=context,
            required_behavior=ServiceBehavior.OBSERVABLE, reference_configuration_id=configuration.id,
            divergence_source_collection_id=receipt.id, actions=[])
        self.repository.add(row)
        self.repository.flush()
        return row

    # LIGA A COLETA COMO EVIDÊNCIA de um atendimento (cria o vínculo ou amplia os componentes cobertos).
    def link_evidence(self, receipt, attendance, configuration_id, groups, detected, now,
                      comparison_binding=PROCESSING_BINDING):
        comparison_algorithm_version(comparison_binding)
        existing = next((row for row in self.repository.evidences(receipt.id) if row.attendance_id == attendance.id), None)
        if existing is None:
            existing = ServiceOrderEvidence(attendance_id=attendance.id, computer_case_id=receipt.computer_case_id,
                collection_id=receipt.id, compared_configuration_id=configuration_id,
                comparison_version=comparison_binding, linked_at=now,
                related_components=sorted(groups), detected_components=sorted(set(groups) & set(detected)))
            self.repository.add(existing)
        else:
            # Um vínculo existente não pode trocar a comparação nem a configuração de base.
            resolve_binding(existing.comparison_version)
            if existing.comparison_version != comparison_binding or existing.compared_configuration_id != configuration_id:
                raise ValueError('Coverage extension cannot replace the original comparison or reference.')
            existing.related_components = sorted(set(existing.related_components) | set(groups))
            existing.detected_components = sorted(set(existing.detected_components) | (set(groups) & set(detected)))
        self.repository.flush()
        return existing

    # Registra no contexto da coleta qual atendimento e quais componentes a evidência cobre.
    @staticmethod
    def record_coverage(context, partition, evidence):
        """Mirror a real UNIQUE link, never an intended plan, in the context."""
        result = next((item for item in context['resultado'] if item['atendimento_id'] == evidence.attendance_id), None)
        if result is None:
            result = {'particao': partition, 'atendimento_id': evidence.attendance_id,
                'evidencia_id': evidence.id, 'componentes': []}
            context['resultado'].append(result)
        if result['evidencia_id'] != evidence.id or result['particao'] != partition:
            raise ValueError('Association context does not match its original evidence.')
        result['componentes'] = sorted(evidence.related_components)

    # Recalcula o que ainda falta cobrir numa partição.
    @staticmethod
    def refresh_partition(context, partition):
        state = context['particoes'][partition]
        links = [item for item in context['resultado'] if item['particao'] == partition]
        covered = {group for item in links for group in item['componentes']}
        state['atendimentos'] = sorted({item['atendimento_id'] for item in links})
        state['componentes_pendentes'] = sorted(set(state['componentes']) - covered)
        state['pendente'] = bool(state['componentes_pendentes'] or state.get('pendencias_atendimentos'))

    # Define a situação da associação: ligada, sem necessidade ou aguardando definição técnica.
    @staticmethod
    def set_association_state(receipt):
        context = receipt.association_context
        pending = any(not item.get('associacao_definida') for item in context['indeterminacoes']) or any(
            item['pendente'] for item in context['particoes'].values())
        receipt.association_status = Association.TECHNICAL_DEFINITION if pending else (
            Association.LINKED if context['resultado'] else Association.NOT_NEEDED)

    # Abre a revisão da configuração (pendente), guardando a base, a proposta e os grupos que mudaram.
    @staticmethod
    def prepare_evidence_review(receipt, configuration, reference, comparison, now):
        """No commit or decision: the original proposal/reference/time stay fixed."""
        if receipt.review_status is not None:
            return
        receipt.review_status = CollectionReviewStatus.PENDING
        receipt.reference_configuration_id = configuration.id
        receipt.controlled_proposal = controlled_proposal(reference, comparison)
        receipt.different_components = sorted(comparison['changed_groups'])
        receipt.review_created_at = now

    # Atualiza no gabinete as referências dos grupos observados e dos detalhes de processador e placa-mãe.
    def apply_observations(self, case, receipt, configuration, comparison, by_id, now):
        events = []
        def transition(group, pointer, value):
            old = getattr(case, pointer)
            if old != value:
                setattr(case, pointer, value)
                events.append({'grupo': group, 'aplicada_em': now.isoformat(), 'coleta_anterior_id': old,
                    'coleta_nova_id': value})
        # Grupos observados (kernel, boot, vídeo...): se mudou, a coleta vira a nova referência.
        for group, pointer in OBSERVATION_POINTERS.items():
            item = comparison['observed'][group]
            if item['after']['availability'] == 'KNOWN' and item['status'] != 'EQUAL':
                transition(group, pointer, receipt.id)
        # Detalhes de processador e placa: só atualiza se o componente continua igual ao confirmado.
        for group, pointer, anchor, fields in (
            ('CPU', 'cpu_details_collection_id', configuration.cpu_anchor_collection_id,
             ('cpu_cores', 'cpu_threads', 'cpu_architecture')),
            ('PLACA_MAE', 'motherboard_details_collection_id', configuration.motherboard_anchor_collection_id,
             ('motherboard_total_memory_slots',))):
            period = by_id.get(anchor)
            if comparison['controlled'][group]['status'] != 'EQUAL' or period is None:
                continue
            if self.utc(receipt.collected_at) < self.utc(period.collected_at):
                continue
            values = tuple(getattr(receipt, field) for field in fields)
            if all(value is None for value in values):
                continue
            previous = by_id.get(getattr(case, pointer))
            if previous and any(getattr(previous, field) is not None and getattr(receipt, field) is None for field in fields):
                continue
            last = by_id.get(case.latest_eligible_collection_id)
            # A return after an intervening different component is a new period
            # observation, even if its scalar details equal the old A reading.
            interrupted = last is not None and compare_collection(self.reference(configuration), self.report(last.id),
                algorithm_version=comparison_algorithm_version(PROCESSING_BINDING))['controlled'][group]['status'] != 'EQUAL'
            if previous is None or interrupted or tuple(getattr(previous, field) for field in fields) != values:
                transition(group + '_DETALHES' if group == 'CPU' else 'PLACA_DETALHES', pointer, receipt.id)
        return events

    # Fila de coletas para a tela, com filtros (30 por página).
    @atomic_service_operation
    def list_pending(self, user, page=1, state=None, diagnostic=None, case_id=None, pending=True):
        self.actor(user)
        self.identity(page)
        if case_id is not None:
            self.identity(case_id)
        if diagnostic and (not isinstance(diagnostic, str) or len(diagnostic) > 80):
            raise ValueError('Invalid diagnostic filter.')
        rows = self.repository.queue(page, state, diagnostic, case_id, pending)
        return rows[:30], len(rows) > 30

    # Quando um atendimento ganha componentes novos, confere se as evidências que ele já tem também cobrem esses componentes.
    def reconcile_planned_coverage(self, order, attendance, added_groups, actor, reason):
        """Non-committing extension helper for an already R3-locked attendance.

        lock_order discovers all collections of the target cases before OS and
        attendance locks. Eligible evidence belongs to that same case by FK;
        this helper takes no late lock and never calls a public committing API.
        Compare the immutable original reference/report, not today's config or
        a later collection. A plan alone is never evidence of an observation.
        """
        self.actor(actor)
        service = attendance.context['servico_coleta']
        partition = service['particao']
        now = datetime.now(timezone.utc)
        for evidence in self.repository.evidences(attendance_ids=[attendance.id]):
            resolve_binding(evidence.comparison_version)
            if evidence.comparison_version == 1:
                continue  # Legacy receipt projections are not this algorithm.
            receipt = self.receipts.find_by_id(evidence.collection_id)
            if (receipt is None or receipt.processing_status != Processing.PROCESSED
                    or receipt.review_status not in (None, CollectionReviewStatus.PENDING)
                    or receipt.computer_case_id != attendance.computer_case_id):
                continue
            context = self.checked_context(receipt)
            if context['versao_comparacao'] != evidence.comparison_version:
                raise ValueError('Evidence and its association context have different original comparison bindings.')
            if context['origem_configuracao_id'] != evidence.compared_configuration_id:
                continue
            if receipt.id != attendance.divergence_source_collection_id and self.utc(receipt.collected_at) < self.utc(order.opened_at):
                continue
            if attendance.intervention_at and self.utc(receipt.collected_at) <= self.utc(attendance.intervention_at):
                continue
            configuration = self.repository.configuration(evidence.compared_configuration_id)
            if configuration is None or configuration.computer_case_id != attendance.computer_case_id:
                raise ValueError('Evidence has no matching original confirmed configuration.')
            continuity = ConfigurationContinuityService()
            if continuity.evaluate(attendance, configuration, receipt, set(evidence.related_components))['status'] != 'PROVEN':
                continue
            comparison = compare_collection(self.reference(configuration), self.report(receipt.id),
                algorithm_version=comparison_algorithm_version(evidence.comparison_version))
            supported = {group for group in added_groups if comparison['valid']
                and comparison['controlled'][group]['status'] in ('EQUAL', 'DIFFERENT')
                and continuity.evaluate(attendance, configuration, receipt, {group})['status'] == 'PROVEN'}
            if supported:
                evidence = self.link_evidence(receipt, attendance, evidence.compared_configuration_id,
                    supported, comparison['changed_groups'], now, comparison_binding=evidence.comparison_version)
            state = context['particoes'].setdefault(partition, {'componentes': [], 'pendente': True, 'atendimentos': []})
            state['componentes'] = sorted(set(state['componentes']) | self.obligations(attendance))
            state['acompanhamento'] = sorted(set(state.get('acompanhamento', [])) | self.obligations(attendance))
            self.record_coverage(context, partition, evidence)
            missing = self.obligations(attendance) - set(evidence.related_components)
            pending = [item for item in state.get('pendencias_atendimentos', []) if item['atendimento_id'] != attendance.id]
            if missing:
                pending.append({'atendimento_id': attendance.id, 'componentes': sorted(missing),
                    'motivo': 'The original collection does not support the newly planned coverage; obtain or define eligible evidence.'})
            state['pendencias_atendimentos'] = pending
            self.refresh_partition(context, partition)
            trail = {'autor_id': actor.id, 'registrado_em': now.isoformat(), 'motivo': reason,
                'atendimento_id': attendance.id, 'evidencia_id': evidence.id,
                'componentes_acrescentados': sorted(added_groups), 'cobertura_sustentada': sorted(supported),
                'componentes_pendentes': sorted(missing)}
            if receipt.association_decided_by_id is not None:
                trail['definicao_anterior'] = {'autor_id': receipt.association_decided_by_id,
                    'registrado_em': receipt.association_decided_at.isoformat(), 'motivo': receipt.association_reason}
            context.setdefault('ampliacoes_planejamento', []).append(trail)
            context['avaliada_em'] = now.isoformat()
            receipt.association_context = context
            self.set_association_state(receipt)
            if receipt.association_status != Association.LINKED:
                receipt.association_decided_by_id = None
                receipt.association_decided_at = None
                receipt.association_reason = None

    # Lê o contexto da associação da coleta; a coleta precisa estar processada.
    def checked_context(self, receipt):
        context = deepcopy(receipt.association_context)
        if not receipt.is_valid or receipt.processing_status != Processing.PROCESSED or not isinstance(context, dict):
            raise ValueError('Process the collection before defining its association.')
        resolve_context_binding(context)
        if context['versao_comparacao'] == 1:
            raise ValueError('Legacy initial-registration context is read-only in this workflow.')
        return context

    # ASSOCIAÇÃO FEITA PELO TÉCNICO: liga a coleta a um atendimento escolhido (ou cria OS automática) para os componentes escolhidos.
    def human_link(self, receipt, case, orders, attendances, partition, components, attendance_id,
                   actor, reason, new_actions=None):
        """Shared non-committing association helper, under the complete R3 locks."""
        from app.services.service_order_attendance_service import ServiceOrderAttendanceService
        context = self.checked_context(receipt)
        self.actor(actor)
        AssetDisposalService().require_eligible('COMPUTER_CASE', case.id)
        # Partição e componentes precisam ser válidos e da mesma partição.
        if not isinstance(partition, str) or partition not in PARTITIONS or not isinstance(components, list) or not components or any(
                not isinstance(item, str) for item in components) or len(set(components)) != len(components):
            raise ValueError('Choose a partition and distinct explicit components.')
        groups = set(components)
        if not groups <= PARTITIONS[partition]:
            raise ValueError('Evidence coverage cannot cross service partitions.')
        if new_actions is not None and not isinstance(new_actions, list):
            raise ValueError('An explicit extension plan must be a list of actions.')
        if new_actions == []:
            new_actions = None
        # Confere a base original e refaz a comparação; não aceita grupos indeterminados.
        continuity_service = ConfigurationContinuityService()
        configuration = self.check_reference_chain(receipt, case, context, groups, continuity_service)
        reference = self.reference(configuration)
        report = self.report(receipt.id)
        original_binding = context['versao_comparacao']
        comparison = compare_collection(reference, report, algorithm_version=comparison_algorithm_version(original_binding))
        self.check_comparison_groups(comparison, groups)
        now = datetime.now(timezone.utc)
        # Sem atendimento escolhido: reaproveita o vínculo anterior ou cria uma OS automática (só para mudanças comprovadas).
        if attendance_id is None:
            previous_link = next((item for item in context['resultado'] if item['particao'] == partition
                and groups <= set(item['componentes'])), None)
            if previous_link is not None:
                # Repeated own-service requests take the normal validation path
                # too: a terminal target or invalid binding cannot bypass guards
                # simply because its component list compares equal.
                attendance_id = previous_link['atendimento_id']
        if attendance_id is None:
            if new_actions:
                raise ValueError('Classify a new automatic service before planning its actions.')
            if not groups <= set(comparison['changed_groups']):
                raise ValueError('A new automatic attendance requires supported detected differences.')
            row = self.create_automatic(receipt, configuration, partition, groups, now)
        # Com atendimento escolhido: aplica todas as regras de destino e não duplica um vínculo que já existe.
        else:
            row, order, previous_groups, new_context, actions = self.check_link_target(
                receipt, case, attendances, orders, configuration, groups, partition, attendance_id,
                new_actions, actor, reason, continuity_service)
            existing = next((item for item in self.repository.evidences(receipt.id) if item.attendance_id == row.id), None)
            if existing is not None:
                resolve_binding(existing.comparison_version)
                if existing.comparison_version != original_binding or existing.compared_configuration_id != configuration.id:
                    raise ValueError('Coverage cannot replace the original comparison or reference.')
                recorded = next((item for item in context['resultado'] if item['atendimento_id'] == row.id), None)
                decision_needed = any(item['grupo'] in groups and item['estado'] == 'DIFFERENT'
                    and not item.get('associacao_definida') for item in context['indeterminacoes'])
                if (new_actions is None and groups <= previous_groups and groups <= set(existing.related_components)
                        and recorded is not None and recorded['evidencia_id'] == existing.id
                        and groups <= set(recorded['componentes']) and not decision_needed):
                    return existing
            if order.classification_rules:
                row.context = new_context
                row.actions = actions
        # Cria ou amplia o vínculo de evidência.
        evidence = self.link_evidence(receipt, row, configuration.id, groups, comparison['changed_groups'], now,
            comparison_binding=original_binding)
        if (row.divergence_source_collection_id is None and row.reference_configuration_id == configuration.id
                and set(comparison['changed_groups']) & groups):
            # A manual service may fix its first real, supported divergence only
            # after this explicit association. Never fabricate or replace it.
            row.divergence_source_collection_id = receipt.id
        # Atualiza a cobertura da partição e registra o que ainda falta.
        state = context['particoes'].setdefault(partition, {'componentes': sorted(groups), 'pendente': True, 'atendimentos': []})
        if not groups <= set(state['componentes']):
            state['componentes'] = sorted(set(state['componentes']) | groups)
        self.record_coverage(context, partition, evidence)
        missing = self.obligations(row) - set(evidence.related_components)
        pending = [item for item in state.get('pendencias_atendimentos', []) if item['atendimento_id'] != row.id]
        if missing:
            pending.append({'atendimento_id': row.id, 'componentes': sorted(missing),
                'motivo': 'Additional planned components still need eligible evidence.'})
        state['pendencias_atendimentos'] = pending
        self.refresh_partition(context, partition)
        # Registra quem fez a associação, quando e por quê.
        context.setdefault('definicoes', []).append({'autor_id': actor.id, 'registrado_em': now.isoformat(),
            'motivo': reason, 'resultado': {'atendimento_id': row.id, 'evidencia_id': evidence.id,
            'particao': partition, 'componentes': sorted(groups)}})
        for item in context['indeterminacoes']:
            # A human may choose service coverage for a proved aggregate
            # firmware difference. This records association only; it never
            # asserts a physical unit pairing or resolves an unknown comparison.
            if item['grupo'] in groups and item['estado'] == 'DIFFERENT':
                item['associacao_definida'] = True
        context['avaliada_em'] = now.isoformat()
        receipt.association_context = context
        self.set_association_state(receipt)
        # Associação completa: grava quem decidiu; incompleta: limpa a decisão.
        if receipt.association_status == Association.LINKED:
            receipt.association_decided_by_id = actor.id
            receipt.association_decided_at = now
            receipt.association_reason = reason
        else:
            receipt.association_decided_by_id = None
            receipt.association_decided_at = None
            receipt.association_reason = None
        # Abre a revisão da configuração, se ainda não existe.
        self.prepare_evidence_review(receipt, configuration, reference, comparison, now)
        return evidence

    # Confere a configuração base da associação; se ela já foi substituída, exige a prova de continuidade.
    def check_reference_chain(self, receipt, case, context, groups, continuity_service):
        """Original reference of the association and, when a successor exists, the proof of its chain.

        Read-only. Shared by the association and by the selector, so the screen
        applies the same successor-chain rule the backend applies on confirmation.
        Returns the original configuration.
        """
        current_configuration = self.repository.current_configuration(case.id)
        configuration = self.repository.configuration(context['origem_configuracao_id'])
        if current_configuration is None or configuration is None or configuration.computer_case_id != case.id:
            raise ValueError('The original confirmed reference does not belong to this case.')
        if current_configuration.id != configuration.id:
            # The late link belongs to B's original comparison, even though B
            # already established a successor. Prove that chain before using C1.
            if receipt.reference_configuration_id != configuration.id:
                raise ValueError('The approved review and the association context have different original references.')
            proof = continuity_service.approved_origin_chain(receipt, current_configuration, groups)
            if proof['status'] != 'PROVEN':
                raise ValueError('The confirmed reference changed and continuity is unproven: ' + proof['reason'])
        return configuration

    # A associação nunca transforma uma comparação indeterminada em mudança comprovada.
    @staticmethod
    def check_comparison_groups(comparison, groups):
        """A technical association never turns an indeterminate comparison into a proved change."""
        if not comparison['valid'] or any(comparison['controlled'][group]['status'] not in ('EQUAL', 'DIFFERENT') for group in groups):
            raise ValueError('Technical association cannot force an indeterminate comparison into a proved change.')

    # REGRAS DE DESTINO: diz se um atendimento pode receber esta coleta como evidência (usado na tela e na gravação).
    def check_link_target(self, receipt, case, attendances, orders, configuration, groups, partition,
                          attendance_id, new_actions, actor, reason, continuity_service):
        """Every rule that decides whether an attendance may receive this evidence.

        Pure with respect to the database and the ORM objects (it only deep-copies
        what it simulates), so it serves both the association itself and the
        selector shown to the technician: the screen offers exactly what the
        backend would accept. Returns (row, order, previous_groups, new_context,
        actions); ``new_context`` and ``actions`` are None for an unclassified order.
        """
        from app.services.service_order_attendance_service import ServiceOrderAttendanceService
        new_context = actions = None
        self.identity(attendance_id)
        # Atendimento aberto, deste gabinete e de serviço que muda a configuração.
        row = next((item for item in attendances if item.id == attendance_id), None)
        if row is None or row.computer_case_id != case.id or row.required_behavior != ServiceBehavior.OBSERVABLE or row.completed_at:
            raise ValueError('The selected attendance is not an open observable target of this case.')
        # OS não pode estar encerrada.
        order = next((item for item in orders if item.id == row.service_order_id), None)
        if order is None or order.status in TERMINAL or order.required_behavior != ServiceBehavior.OBSERVABLE:
            raise ValueError('The selected service order is terminal or incompatible.')
        # Continuidade comprovada entre a referência e a coleta.
        continuity = continuity_service.evaluate(row, configuration, receipt, groups)
        if continuity['status'] != 'PROVEN':
            raise ValueError('The selected attendance has no demonstrated component continuity for this reference: ' + continuity['reason'])
        service = row.context.get('servico_coleta')
        # Mesma partição do serviço.
        if service and service.get('particao') != partition:
            raise ValueError('The selected attendance belongs to another service partition.')
        own_origin = row.divergence_source_collection_id == receipt.id
        # A coleta tem que ser depois da abertura da OS e depois da intervenção.
        if not own_origin and self.utc(receipt.collected_at) < self.utc(order.opened_at):
            raise ValueError('A pre-opening collection cannot be associated as later evidence.')
        if row.intervention_at and self.utc(receipt.collected_at) <= self.utc(row.intervention_at):
            raise ValueError('Evidence must be strictly later than the intervention.')
        previous_groups = self.obligations(row)
        # OS sem classificação não pode ampliar obrigação; com classificação, as ações novas são validadas.
        if not order.classification_rules:
            if not service or not groups <= previous_groups or new_actions:
                raise ValueError('Classify the service before extending its original obligation.')
        else:
            new_context = deepcopy(row.context)
            new_context['servico_coleta'] = {'versao': 1, 'particao': partition,
                'componentes_obrigatorios': sorted(previous_groups | groups)}
            validate_obligations(new_context, order.classification_rules)
            planner = ServiceOrderAttendanceService()
            actions = deepcopy(row.actions)
            if new_actions is not None:
                if not isinstance(new_actions, list) or not new_actions:
                    raise ValueError('An explicit non-empty extension plan is required.')
                sequence = max((item['sequencia'] for item in actions), default=0)
                actions.extend(planner.plan(item, sequence + index + 1, actor, reason)
                    for index, item in enumerate(new_actions))
            planner.validate_actions(order, row, actions)
            if not groups <= previous_groups:
                aliases = {'PLACA' if item == 'PLACA_MAE' else item for item in groups - previous_groups}
                if not new_actions or not aliases <= {item['componente'] for item in new_actions}:
                    raise ValueError('Extending an obligation requires explicit compatible planned actions.')
            # Prepare locally. Idempotent requests must not dirty the ORM,
            # append audit entries or replace the original human decision.
        return row, order, previous_groups, new_context, actions

    # Ação da tela: o técnico define a associação de uma coleta.
    @atomic_service_operation
    def define_collection_association(self, identity, user, partition, components, attendance_id=None, reason=None):
        actor = self.actor(user)
        reason = self.reason(reason)
        extra_orders = []
        if attendance_id is not None:
            self.identity(attendance_id)
            # Discovery only; never mutate or acquire a later-level row here.
            target = ServiceOrderAttendanceRepository().find_by_id(attendance_id)
            if target is None:
                raise ValueError('Attendance not found.')
            extra_orders.append(target.service_order_id)
        receipt, case, collections, orders, attendances = self.locked(identity, extra_orders)
        evidence = self.human_link(receipt, case, orders, attendances, partition, components, attendance_id, actor, reason)
        self.repository.commit()
        return evidence

    # Ação da tela: amplia os componentes cobertos por uma evidência existente.
    @atomic_service_operation
    def extend_evidence_coverage(self, evidence_id, user, components, reason, actions=None):
        actor = self.actor(user)
        reason = self.reason(reason)
        existing = self.repository.evidence(self.identity(evidence_id))
        if existing is None:
            raise ValueError('Evidence not found.')
        attendance = ServiceOrderAttendanceRepository().find_by_id(existing.attendance_id)
        if attendance is None:
            raise ValueError('Attendance not found.')
        receipt, case, collections, orders, attendances = self.locked(existing.collection_id, [attendance.service_order_id])
        existing = next((row for row in self.repository.evidences(receipt.id) if row.id == evidence_id), None)
        if existing is None:
            raise ValueError('Evidence changed; refresh.')
        row = next(item for item in attendances if item.id == existing.attendance_id)
        service = row.context.get('servico_coleta')
        if not service:
            raise ValueError('Define the collection service partition before extending evidence.')
        result = self.human_link(receipt, case, orders, attendances, service['particao'], components, row.id,
            actor, reason, actions)
        self.repository.commit()
        return result

    # Detalhes de processamento da coleta para a tela: evidências, tentativas e atendimentos que podem receber a coleta.
    @atomic_service_operation
    def processing_details(self, identity, user, attempt_page=1):
        self.actor(user)
        self.identity(attempt_page)
        receipt = self.receipts.find_by_id(self.identity(identity))
        if receipt is None:
            raise LookupError('Collection not found.')
        context = receipt.association_context
        binding = resolve_context_binding(context) if context else None
        evidences = self.repository.evidences(receipt.id)
        for evidence in evidences:
            resolve_binding(evidence.comparison_version)
        case = receipt.computer_case
        latest = self.receipts.find_by_id(case.latest_eligible_collection_id) if case and case.latest_eligible_collection_id else None
        old_diagnostic = bool(latest and receipt.collected_at and self.utc(latest.collected_at) > self.utc(receipt.collected_at))
        attempts = self.repository.attempt_page(identity, attempt_page)
        return {'binding': binding, 'evidences': evidences, 'diagnostics_historical': old_diagnostic,
            'attempts': attempts[:30], 'attempt_page': attempt_page, 'more_attempts': len(attempts) > 30,
            'eligible_attendances': self.eligible_attendances(receipt)}

    # Lista, por partição, os atendimentos que a associação aceitaria (mesmas regras da gravação).
    def eligible_attendances(self, receipt):
        """Attendances the association would accept, per service partition: {partition: [options]}.

        Each candidate goes through ``check_link_target``, the same rule the
        association applies under its locks (case, behavior, open state, order
        status, classification, partition, continuity, timing). A candidate the
        backend would refuse is not offered. The association still revalidates
        everything at confirmation, so a stale screen can never link anything.
        """
        context = receipt.association_context
        if (receipt.computer_case_id is None or receipt.processing_status != Processing.PROCESSED
                or not isinstance(context, dict) or context.get('versao_comparacao') not in (2, 3)):
            return {}
        case = receipt.computer_case
        origin_id = context.get('origem_configuracao_id')
        configuration = self.repository.configuration(origin_id) if type(origin_id) is int else None
        if configuration is None or configuration.computer_case_id != case.id:
            return {}
        rows = db.session.execute(
            db.select(ServiceOrderAttendance, ServiceOrder)
            .join(ServiceOrder, ServiceOrder.id == ServiceOrderAttendance.service_order_id)
            .where(ServiceOrderAttendance.computer_case_id == receipt.computer_case_id,
                   ServiceOrderAttendance.required_behavior == ServiceBehavior.OBSERVABLE,
                   ServiceOrderAttendance.completed_at.is_(None),
                   ServiceOrder.status.notin_(TERMINAL))
            .order_by(ServiceOrder.id, ServiceOrderAttendance.id)).all()
        attendances = [attendance for attendance, _ in rows]
        orders = [order for _, order in rows]
        continuity = ConfigurationContinuityService()
        try:
            # Same preconditions the association checks before any attendance:
            # case eligibility and the (single) comparison of this collection.
            AssetDisposalService().require_eligible('COMPUTER_CASE', case.id)
            comparison = compare_collection(self.reference(configuration), self.report(receipt.id),
                algorithm_version=comparison_algorithm_version(context['versao_comparacao']))
        except (ValueError, KeyError, LookupError):
            return {}
        result = {}
        for partition, state in (context.get('particoes') or {}).items():
            if partition not in PARTITIONS:
                continue
            considered = set(state.get('componentes') or PARTITIONS[partition])
            # The technician may tick only some components, and continuity and
            # obligations depend on that subset. Offer an attendance when the
            # whole set or at least one single component would be accepted.
            candidates = [considered] + [{item} for item in sorted(considered)] if len(considered) > 1 else [considered]
            options = []
            for attendance, order in rows:
                accepted = False
                for groups in candidates:
                    try:
                        self.check_reference_chain(receipt, case, context, groups, continuity)
                        self.check_comparison_groups(comparison, groups)
                        self.check_link_target(receipt, case, attendances, orders, configuration, groups,
                                               partition, attendance.id, None, None, None, continuity)
                    except (ValueError, KeyError, LookupError):
                        continue
                    accepted = True
                    break
                if not accepted:
                    continue
                options.append({'attendance_id': attendance.id, 'order_id': order.id,
                                'partition': (attendance.context.get('servico_coleta') or {}).get('particao'),
                                'order_status': order.status.value})
            result[partition] = options
        return result

    # Evidência principal de um atendimento: a coleta mais recente (empates voltam todos).
    def principal_evidence(self, attendance_id):
        """Dynamic principal only. Equal newest timestamps return all tied refs."""
        rows = self.repository.evidences(attendance_ids=[attendance_id])
        if not rows:
            return []
        for row in rows:
            resolve_binding(row.comparison_version)
        newest = max(self.utc(row.collection.collected_at) for row in rows)
        return [row for row in rows if self.utc(row.collection.collected_at) == newest]
