"""Integral controlled review with explicit consent and one admitted transaction."""
from copy import deepcopy
from dataclasses import dataclass
from datetime import date, datetime, timezone
from sqlalchemy import inspect

from app.domain.collection_comparison import compare_collection, project_confirmed_configuration, project_observation
from app.domain.collection_processing import (CONFIGURATION_FIELDS, configuration_report, controlled_proposal,
    comparison_algorithm_version, resolve_context_binding)
from app.domain.enums import PerfilUsuario, CollectionReviewStatus as Review, CollectionProcessingStatus as Processing
from app.domain.models import CaseConfiguration, Usuario
from app.domain.ram import summarize_memory
from app.extensions import db
from app.repositories.case_configuration_repository import CaseConfigurationRepository
from app.services.collection_processing_service import CollectionProcessingService
from app.services.service_authorization import require_actor
from app.repositories.asset_disposal_repository import AssetDisposalRepository
from app.services.asset_disposal_service import AssetDisposalService
from app.transactions import atomic_service_operation


# Resultado da revisão: situação, coleta, mensagem, configuração gerada e o "carimbo" da conferência.
@dataclass(frozen=True)
class ReviewResult:
    status: str
    collection_id: int
    message: str
    configuration_id: int | None = None
    token: dict | None = None


# REVISÃO DA CONFIGURAÇÃO: o técnico confere e aprova ou recusa a mudança que a coleta mostrou.
class ConfigurationService:
    # Monta o serviço com o repositório de configurações e o serviço de processamento de coletas.
    def __init__(self):
        self.repository = CaseConfigurationRepository()
        self.processing = CollectionProcessingService()

    # Confere se o usuário é técnico ativo.
    @staticmethod
    def actor(user):
        return require_actor(user, (PerfilUsuario.TECNICO,))

    # Confere, só lendo do banco, se o usuário é técnico ativo (para telas de consulta).
    def read_actor(self, user):
        # Read authorization must use persisted capacity without refreshing a
        # caller's dirty Usuario instance or autoflushing any pending work.
        user = user._get_current_object() if hasattr(user, '_get_current_object') else user
        state = inspect(user, raiseerr=False)
        if not isinstance(user, Usuario) or state is None or state.identity is None:
            raise PermissionError('An active persisted technician is required.')
        stored = self.repository.actor_snapshot(state.identity[0])
        if stored is None or not stored['ativo'] or stored['perfil'] != PerfilUsuario.TECNICO:
            raise PermissionError('An active persisted technician is required.')

    # Confere que o id é um número inteiro positivo.
    @staticmethod
    def identity(value):
        return CollectionProcessingService.identity(value)

    # Copia os campos da configuração do gabinete para um dicionário.
    @staticmethod
    def mapping(configuration):
        return {field: deepcopy(getattr(configuration, field)) for field in CONFIGURATION_FIELDS}

    # Converte a proposta gravada na coleta no formato da configuração; precisa estar completa e válida.
    @staticmethod
    def proposal_mapping(proposal):
        if not isinstance(proposal, dict) or set(proposal) != set(CONFIGURATION_FIELDS.values()):
            raise ValueError('The fixed proposal must contain the entire controlled configuration, without extra fields.')
        mapping = {field: deepcopy(proposal[stored]) for field, stored in CONFIGURATION_FIELDS.items()}
        if project_confirmed_configuration(mapping)['errors']:
            raise ValueError('The fixed controlled proposal has invalid required fields or occurrences.')
        return mapping

    # Grupos que ficaram indeterminados na comparação (sem decisão automática possível).
    @staticmethod
    def unresolved(comparison):
        # A new disk composition contains its declared firmware distribution,
        # without claiming that an old/new physical unit was paired or flashed.
        # CPU equivalence cannot be supplied by a human "checked" flag.
        return [group for group, item in comparison['controlled'].items() if item['status'] == 'INDETERMINATE'
            and not (group == 'FIRMWARE_DISCO' and comparison['controlled']['DISCO']['status'] == 'DIFFERENT')]

    # "Carimbo" da conferência: base, coleta relevante, quem conferiu e quando.
    @staticmethod
    def token(receipt):
        if receipt.review_checked_at is None:
            return None
        return {'base_id': receipt.reference_configuration_id, 'relevant_id': receipt.reviewed_relevant_collection_id,
            'checked_by_id': receipt.review_checked_by_id, 'checked_at': receipt.review_checked_at.isoformat()}

    # Trava a coleta, o gabinete e o que está ligado a eles, e confere se a revisão ainda pode ser decidida.
    def locked(self, identity, user):
        self.identity(identity)
        self.actor(user)
        receipt, case, collections, orders, attendances = self.processing.locked(identity)
        actor = self.actor(user)
        # Só coleta válida, já processada e com revisão aberta tem algo a decidir.
        if (not receipt.is_valid or receipt.processing_status != Processing.PROCESSED
                or receipt.review_status is None or receipt.reference_configuration_id is None):
            raise ValueError('This receipt has no processed controlled review to decide.')
        resolve_context_binding(receipt.association_context or {})
        version = comparison_algorithm_version(receipt.association_context['versao_comparacao'])
        # A configuração de base da revisão tem que ser deste gabinete e a mesma usada na comparação.
        base = self.repository.configuration(receipt.reference_configuration_id)
        if base is None or base.computer_case_id != case.id or receipt.association_context['origem_configuracao_id'] != base.id:
            raise ValueError('The fixed review reference is inconsistent with its case or comparison context.')
        # O gabinete precisa ter uma configuração confirmada atual.
        current = self.processing.repository.current_configuration(case.id)
        if current is None:
            raise ValueError('The case has no confirmed configuration.')
        return actor, receipt, case, collections, base, current, version

    # Refaz a comparação entre a configuração de base e a coleta para garantir que a proposta não foi alterada.
    def review_comparison(self, receipt, base, version):
        reference = self.mapping(base)
        proposal = self.proposal_mapping(receipt.controlled_proposal)
        original = compare_collection(reference, self.processing.report(receipt.id), algorithm_version=version)
        # A comparação refeita tem que dar o mesmo resultado que foi gravado (mesma proposta, mesmos grupos alterados).
        if (not original['valid'] or controlled_proposal(reference, original) != receipt.controlled_proposal
                or sorted(original['changed_groups']) != sorted(receipt.different_components or [])):
            raise ValueError('The fixed proposal does not match its original report/reference/comparison.')
        # Every new version uses this receipt as its origin, even for changes
        # outside RAM. Its required observation must reconstruct this proposal.
        observed_memory = original['after']['RAM']
        # A RAM proposta tem que ser exatamente a que a coleta mostrou.
        if observed_memory['availability'] != 'KNOWN' or observed_memory['value'] != proposal['memory_modules']:
            raise ValueError('The version source does not contain the proposed RAM occurrences.')
        return proposal, compare_collection(reference, configuration_report(proposal), algorithm_version=version)

    # Revisões abertas que usavam uma configuração antiga ficam como ULTRAPASSADAS.
    @staticmethod
    def invalidate_pending_reviews(case_id, current_id, collections, now):
        """No commit/raise: expected supersession must survive the outer guard."""
        for row in collections:
            if row.computer_case_id == case_id and row.review_status == Review.PENDING and row.reference_configuration_id != current_id:
                row.review_status = Review.SUPERSEDED
                row.review_superseded_at = now

    # Grava e devolve o resultado da revisão.
    def finish(self, status, receipt, message, configuration_id=None):
        # Expected conflicts are values. Raising after persisting ULTRAPASSADA
        # would make atomic_service_operation roll back that very invalidation.
        self.repository.commit()
        return ReviewResult(status, receipt.id, message, configuration_id, self.token(receipt))

    # PASSO 1 DA REVISÃO: o técnico registra que conferiu a base e a coleta exibidas na tela (ainda sem aplicar nada).
    @atomic_service_operation
    def check_collection_review(self, identity, user, base_seen, relevant_seen):
        self.identity(base_seen)
        self.identity(relevant_seen)
        actor, receipt, case, collections, base, current, version = self.locked(identity, user)
        # Gabinete baixado não passa por revisão.
        AssetDisposalService().require_eligible('COMPUTER_CASE', case.id)
        now = datetime.now(timezone.utc)
        self.invalidate_pending_reviews(case.id, current.id, collections, now)
        # Se a base ficou antiga, esta proposta não pode mais ser aplicada.
        if receipt.review_status == Review.SUPERSEDED:
            return self.finish('superseded', receipt, 'A base foi superada; esta proposta não pode substituir a configuração atual.')
        # Revisão já decidida não pode ser conferida de novo.
        if receipt.review_status != Review.PENDING:
            return self.finish('conflict', receipt, 'A revisão já tem decisão e sua conferência não pode ser alterada.')
        # Se a tela mostrava dados antigos, pede para atualizar e conferir de novo.
        if base_seen != current.id or relevant_seen != case.latest_relevant_collection_id:
            return self.finish('needs_conference', receipt, 'A informação exibida ficou antiga. Atualize a tela e confira o contexto atual.')
        # Confere a proposta e grava quem conferiu e quando.
        self.review_comparison(receipt, base, version)
        receipt.reviewed_relevant_collection_id = relevant_seen
        receipt.review_checked_by_id = actor.id
        receipt.review_checked_at = now
        return self.finish('checked', receipt, 'Conferência registrada para a base e a informação relevante exibidas; nenhuma configuração foi aplicada.')

    # Valida o "carimbo" de conferência enviado pelo formulário.
    @staticmethod
    def expected_token(token):
        if not isinstance(token, dict) or set(token) != {'base_id', 'relevant_id', 'checked_by_id', 'checked_at'}:
            raise ValueError('Supply the exact review conference token that was displayed.')
        for field in ('base_id', 'relevant_id', 'checked_by_id'):
            ConfigurationService.identity(token[field])
        value = token['checked_at']
        try:
            parsed = datetime.fromisoformat(value) if isinstance(value, str) else None
            if parsed is None or parsed.tzinfo is None or parsed.utcoffset() is None:
                raise ValueError()
        except (ValueError, TypeError):
            raise ValueError('The expected conference instant requires an explicit timezone.') from None
        return {**token, 'checked_at': parsed.astimezone(timezone.utc)}

    # Confere se o carimbo enviado é o mesmo gravado na coleta.
    @staticmethod
    def matches_token(receipt, token):
        return (receipt.reference_configuration_id == token['base_id']
            and receipt.reviewed_relevant_collection_id == token['relevant_id']
            and receipt.review_checked_by_id == token['checked_by_id']
            and receipt.review_checked_at == token['checked_at'])

    # PASSO 2 DA REVISÃO: o técnico aprova ou recusa a mudança de configuração inteira.
    @atomic_service_operation
    def decide_collection(self, identity, user, action, token, reason=None):
        # Só existem duas decisões: aprovar ou recusar; recusar exige motivo.
        if action not in ('APPROVE', 'REJECT'):
            raise ValueError('Choose an explicit integral approval or rejection.')
        expected = self.expected_token(token)
        if reason is not None:
            reason = self.processing.reason(reason)
        if action == 'REJECT' and not reason:
            raise ValueError('A non-empty rejection reason is required.')
        actor, receipt, case, collections, base, current, version = self.locked(identity, user)
        target = Review.APPROVED if action == 'APPROVE' else Review.REJECTED
        # Se já foi decidida, repetir a mesma decisão não faz nada; uma decisão diferente é recusada.
        if receipt.review_status in (Review.APPROVED, Review.REJECTED):
            # A replay validates the original token, not today's current base;
            # another legitimate confirmation may already have advanced it.
            if receipt.review_status != target or receipt.review_reason != reason or not self.matches_token(receipt, expected):
                return self.finish('conflict', receipt, 'O comando diverge da decisão já registrada; o histórico foi preservado.')
            return self.finish('already_decided', receipt, 'Decisão existente preservada, sem novo ato.', receipt.resulting_configuration_id)
        # Gabinete baixado não passa por revisão.
        AssetDisposalService().require_eligible('COMPUTER_CASE', case.id)
        now = datetime.now(timezone.utc)
        self.invalidate_pending_reviews(case.id, current.id, collections, now)
        # Se a base ficou antiga, a proposta é preservada no histórico, mas não é aplicada.
        if receipt.review_status == Review.SUPERSEDED:
            return self.finish('superseded', receipt, 'Proposta ultrapassada preservada no histórico; nenhuma confirmação foi aplicada.')
        # A decisão exige uma conferência feita pelo próprio técnico, na base e na coleta atuais.
        if (not self.matches_token(receipt, expected) or expected['checked_by_id'] != actor.id
                or expected['base_id'] != current.id or expected['relevant_id'] != case.latest_relevant_collection_id):
            return self.finish('needs_conference', receipt, 'Confira novamente a base e a informação relevante atuais com seu próprio usuário.')
        # Refaz a comparação para garantir que a proposta não mudou.
        proposal, comparison = self.review_comparison(receipt, base, version)
        # Não dá para aprovar se a comparação tem algum grupo indeterminado; aí só recusar com motivo.
        if action == 'APPROVE' and (not comparison['valid'] or self.unresolved(comparison)):
            return self.finish('indeterminate', receipt,
                'A proposta integral contém comparação inconclusiva. Conferir não declara equivalência nem troca; obtenha informação demonstrável ou recuse com motivo.')
        result = None
        events = []
        # APROVAÇÃO: se algum grupo mudou, cria uma NOVA VERSÃO da configuração do gabinete a partir da coleta.
        if action == 'APPROVE':
            if comparison['changed_groups']:
                memory_modules = proposal.pop('memory_modules')
                # O resumo da RAM fica na própria versão: recalculado da coleta se a RAM mudou;
                # senão, a nova versão herda o resumo da versão de referência.
                if comparison['controlled']['RAM']['status'] == 'DIFFERENT':
                    ram_summary = summarize_memory(memory_modules)
                else:
                    ram_summary = {'ram_manufacturer': base.ram_manufacturer,
                                   'ram_total_capacity_bytes': base.ram_total_capacity_bytes,
                                   'ram_frequency_hz': base.ram_frequency_hz}
                proposal['bios_date'] = date.fromisoformat(proposal['bios_date']) if isinstance(proposal['bios_date'], str) else proposal['bios_date']
                # Nova versão = versão atual + 1, com a coleta de origem e quem confirmou.
                result = CaseConfiguration(computer_case_id=case.id, version_number=current.version_number + 1,
                    source_collection_id=receipt.id, confirmed_by_id=actor.id, confirmed_at=now, **proposal, **ram_summary,
                    cpu_anchor_collection_id=receipt.id if comparison['controlled']['CPU']['status'] == 'DIFFERENT' else base.cpu_anchor_collection_id,
                    motherboard_anchor_collection_id=receipt.id if comparison['controlled']['PLACA_MAE']['status'] == 'DIFFERENT' else base.motherboard_anchor_collection_id)
                self.repository.add(result)
                self.repository.flush()
                # Atualiza também os detalhes de processador e placa-mãe do gabinete.
                events = self.adjust_details(case, receipt, result, comparison, collections, version, now)
            # Se nada mudou, a configuração atual continua valendo.
            else:
                result = base
            receipt.resulting_configuration_id = result.id
            receipt.observation_adjustments_on_decision = {'versao': 1, 'eventos': events}
        # Grava a decisão: aprovada ou recusada, por quem, quando e com qual motivo.
        receipt.review_status = target
        receipt.review_decided_by_id = actor.id
        receipt.review_decided_at = now
        receipt.review_reason = reason
        # Com a nova versão, outras revisões abertas na versão anterior ficam ultrapassadas.
        if action == 'APPROVE' and result.id != base.id:
            self.invalidate_pending_reviews(case.id, result.id, collections, now)
        return self.finish('approved' if action == 'APPROVE' else 'rejected', receipt,
            'Decisão integral registrada. OS, chamado, fonte e dados independentes permanecem sob seus próprios fluxos.',
            result.id if result else None)

    # Escolhe de qual coleta vêm os detalhes de processador (núcleos, threads) e placa-mãe (slots de memória).
    def adjust_details(self, case, receipt, configuration, comparison, collections, version, now):
        events = []
        rows = {row.id: row for row in collections if row.computer_case_id == case.id}
        reference = self.mapping(configuration)
        for group, pointer, anchor_id, fields in (
            ('CPU', 'cpu_details_collection_id', configuration.cpu_anchor_collection_id, ('cpu_cores', 'cpu_threads', 'cpu_architecture')),
            ('PLACA_MAE', 'motherboard_details_collection_id', configuration.motherboard_anchor_collection_id, ('motherboard_total_memory_slots',))):
            # O período do componente atual precisa ter uma coleta de origem.
            anchor = rows.get(anchor_id)
            if anchor is None:
                raise ValueError('The confirmed component period has no source observation.')
            changed = comparison['controlled'][group]['status'] == 'DIFFERENT'
            old_id = getattr(case, pointer)
            previous = rows.get(old_id)
            if previous is not None:
                previous_comparison = compare_collection(reference, self.processing.report(previous.id), algorithm_version=version)
                if (previous.collected_at < anchor.collected_at or not previous_comparison['valid']
                        or previous_comparison['controlled'][group]['status'] != 'EQUAL'):
                    previous = None
            # Candidatas: coletas válidas, processadas, depois da origem, em que o componente estava igual ao confirmado.
            candidates = []
            for row in rows.values():
                if not row.is_valid or row.processing_status != Processing.PROCESSED or row.collected_at < anchor.collected_at:
                    continue
                observed = compare_collection(reference, self.processing.report(row.id), algorithm_version=version)
                if not observed['valid'] or observed['controlled'][group]['status'] != 'EQUAL':
                    continue
                if not changed and previous and (row.collected_at < previous.collected_at
                        or any(getattr(previous, field) is not None and getattr(row, field) is None for field in fields)):
                    continue
                if any(getattr(row, field) is not None for field in fields):
                    candidates.append(row)
            selected = None
            # Fica com a mais recente; se houver empate com dados diferentes, não escolhe nenhuma.
            if candidates:
                newest = max(row.collected_at for row in candidates)
                tied = [row for row in candidates if row.collected_at == newest]
                # Never invent a winner for equal times with different details.
                if len({tuple(getattr(row, field) for field in fields) for row in tied}) == 1:
                    selected = tied[0] if previous not in tied else previous
            # Sem candidata: usa a própria coleta (se o componente mudou) ou mantém a anterior.
            if selected is None:
                selected = receipt if changed else (previous or (anchor if old_id is not None else None))
            # Se mudou a coleta de referência, registra o ajuste.
            if selected is not None and selected.id != old_id:
                setattr(case, pointer, selected.id)
                events.append({'grupo': 'CPU_DETALHES' if group == 'CPU' else 'PLACA_DETALHES',
                    'aplicada_em': now.isoformat(), 'coleta_anterior_id': old_id, 'coleta_nova_id': selected.id})
        return events

    # Lista as revisões (30 por página), com filtro por situação e por gabinete.
    def list_reviews(self, user, page=1, state=None, case_id=None):
        with db.session.no_autoflush:
            self.read_actor(user)
            self.identity(page)
            if case_id is not None:
                self.identity(case_id)
            rows = self.repository.review_queue(page, state, case_id)
            return rows[:30], len(rows) > 30

    # Monta a tela de uma revisão: base, versões, comparação, coleta relevante e evidências.
    def get_review(self, identity, user):
        with db.session.no_autoflush:
            self.read_actor(user)
            row = self.repository.review_snapshot(self.identity(identity))
            if row is None or row['review_status'] is None:
                raise LookupError('Controlled review not found.')
            case = self.repository.case_snapshot(row['computer_case_id'])
            versions = self.repository.version_snapshots(case['id'])
            base = self.repository.configuration_snapshot(row['reference_configuration_id'])
            context = row['association_context'] or {}
            resolve_context_binding(context)
            version = comparison_algorithm_version(context['versao_comparacao'])
            proposal = self.proposal_mapping(row['controlled_proposal'])
            comparison = compare_collection({field: base[field] for field in CONFIGURATION_FIELDS}, configuration_report(proposal), algorithm_version=version)
            relevant_id = case['latest_relevant_collection_id']
            relevant = self.repository.review_snapshot(relevant_id) if relevant_id else None
            observed = project_observation(self.processing.report(relevant_id))['controlled'] if relevant_id else {}
            return {'review': row, 'case': case, 'base': base, 'current': versions[0], 'versions': versions,
                'comparison': comparison, 'unresolved': self.unresolved(comparison), 'relevant': relevant,
                'relevant_controlled': observed, 'evidences': self.repository.evidence_snapshots(identity),
                'asset_disposed': AssetDisposalRepository().collection_disposed(identity)}

    # Histórico do gabinete: versões de configuração e decisões tomadas.
    def history(self, case_id, user):
        with db.session.no_autoflush:
            self.read_actor(user)
            self.identity(case_id)
            case = self.repository.case_snapshot(case_id)
            if case is None:
                raise LookupError('Computer case not found.')
            return {'case': case, 'versions': self.repository.version_snapshots(case_id), 'decisions': self.repository.decisions(case_id)}
