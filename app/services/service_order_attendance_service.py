"""Attendance planning, execution drafts and validation for order completion."""
from copy import deepcopy
from collections.abc import Mapping
from datetime import date, datetime, timezone
from app.domain.enums import (AttendanceResult, CollectionProcessingStatus, CollectionReviewStatus, PerfilUsuario,
    ServiceBehavior, ServiceOrderOrigin, ServiceOrderStatus, ServiceOrderTargetType)
from app.domain.field_limits import DATABASE_INTEGER_MAX, POWER_SUPPLY_MODEL_MAX, POWER_SUPPLY_WATTS_MAX
from app.domain.local_time import local_datetime
from app.domain.models import ServiceOrderAttendance
from app.domain.service_rules import pair_set
from app.domain.collection_processing import ACTION_COMPONENTS, PARTITIONS, resolve_context_binding, validate_obligations
from app.repositories.collection_repository import CollectionRepository
from app.repositories.collection_processing_repository import CollectionProcessingRepository
from app.repositories.service_order_repository import ServiceOrderRepository
from app.repositories.service_order_attendance_repository import ServiceOrderAttendanceRepository
from app.repositories.usuario_repository import UsuarioRepository
from app.services.service_authorization import require_actor
from app.services.asset_disposal_service import AssetDisposalService
from app.services.configuration_continuity_service import ConfigurationContinuityService
from app.transactions import atomic_service_operation


# Erro quando o horário do atendimento foi mudado por outra pessoa enquanto o formulário estava aberto.
class AttendanceTimeConflict(ValueError):
    def __init__(self, field):
        super().__init__('O horário mudou desde que você abriu o formulário. Confira os horários atuais e reaplique a edição.')
        self.field = field


# Atendimentos da OS: planejar ações, registrar a execução e validar tudo antes de concluir.
class ServiceOrderAttendanceService:
    # Campos aceitos em cada formulário e componentes válidos para cada tipo de alvo.
    CONTEXT_FIELDS = {'laboratorio_id', 'laboratorio_nome', 'estacao_id', 'estacao_codigo'}
    EXECUTION_FIELDS = {'executada', 'quantidade_executada', 'justificativa', 'observacao'}
    PLANNING_FIELDS = {'componente', 'acao', 'prevista', 'quantidade_prevista', 'observacao'}
    POWER_SUPPLY_FIELDS = {'proposed_power_supply_model', 'proposed_power_supply_watts', 'proposed_power_supply_dual_voltage'}
    TARGET_COMPONENTS = {'COMPUTER_CASE': {'GABINETE', 'CPU', 'PLACA', 'RAM', 'DISCO', 'SO', 'BIOS', 'FIRMWARE_DISCO', 'FONTE'}, 'MONITOR': {'MONITOR'},
        'WORKSTATION': {'ELETRICA', 'REDE', 'PERIFERICO', 'CONEXOES', 'ATIVO', 'ESTACAO'},
        'LABORATORY': {'ELETRICA', 'REDE', 'EQUIPAMENTO_COLETIVO', 'LABORATORIO'}}

    # Monta o serviço com os repositórios de atendimento e de OS.
    def __init__(self):
        self.repository = ServiceOrderAttendanceRepository()
        self.orders = ServiceOrderRepository()

    # Confere se o usuário é técnico ativo.
    @staticmethod
    def actor(user):
        return require_actor(user, (PerfilUsuario.TECNICO,))

    # Trava a OS e seus atendimentos (e as coletas e gabinetes ligados) antes de qualquer mudança.
    def lock_order(self, identity, extra_cases=(), *, require_eligible_assets=True):
        """Shared R3 graph: cases -> collections -> orders -> attendances.

        Discovery includes all targets of related multi-target orders. The outer
        P1B guard admits the operation before any discovery query or autoflush.
        """
        self.positive(identity)
        for case_id in extra_cases:
            self.positive(case_id)
        cases, collections, orders, attendances = CollectionProcessingRepository().lock_graph(extra_cases, [identity])
        order = next((row for row in orders if row.id == identity), None)
        # OS concluída ou cancelada não aceita mais mudança nos atendimentos.
        if order is None or order.status in (ServiceOrderStatus.FINALIZADA, ServiceOrderStatus.CANCELADA):
            raise ValueError('Terminal or missing service orders cannot change attendances.')
        rows = [row for row in attendances if row.service_order_id == identity]
        # Gabinete ou monitor que já foi baixado não pode receber atendimento.
        if require_eligible_assets:
            disposal = AssetDisposalService()
            for item in (order, *rows):
                if item.target_type == ServiceOrderTargetType.COMPUTER_CASE:
                    disposal.require_eligible('COMPUTER_CASE', item.computer_case_id)
                elif item.target_type == ServiceOrderTargetType.MONITOR:
                    disposal.require_eligible('MONITOR', item.monitor_id)
            for case_id in extra_cases:
                disposal.require_eligible('COMPUTER_CASE', case_id)
        return order, rows

    # Recusa campos que o formulário não deveria enviar.
    @staticmethod
    def fields(data, allowed):
        if not isinstance(data, Mapping) or set(data) - set(allowed):
            raise ValueError('Unexpected or controlled attendance fields.')

    # Limpa o texto; se for obrigatório, recusa vazio.
    @staticmethod
    def text(value, required=False):
        if value is not None and not isinstance(value, str):
            raise ValueError('Text fields must contain text.')
        value = value.strip() if value else None
        if required and not value:
            raise ValueError('A non-empty explanation is required.')
        return value

    # Confere que o valor é um número inteiro positivo (id ou quantidade).
    @staticmethod
    def positive(value):
        if type(value) is not int or value <= 0:
            raise ValueError('Expected a positive integer identity or quantity.')
        return value

    # Converte a data do atendimento; exige fuso horário e não aceita data no futuro.
    @staticmethod
    def date(value):
        if value in (None, ''):
            return None
        try:
            result = datetime.fromisoformat(value) if isinstance(value, str) else value
            if not isinstance(result, datetime) or result.tzinfo is None or result.utcoffset() is None:
                raise ValueError()
            result = result.astimezone(timezone.utc)
            if result > datetime.now(timezone.utc):
                raise ValueError()
            return result
        except (TypeError, ValueError, OverflowError):
            raise ValueError('Attendance dates require an explicit timezone and cannot be in the future.') from None

    # Confere se o alvo do atendimento combina com o alvo e o serviço da OS.
    def compatible(self, order, kind, identity):
        # A OS precisa estar classificada antes de mexer nos atendimentos.
        if not order.classification_rules:
            raise ValueError('Classify the service order before editing its attendances.')
        # Fora do serviço só de registro, o atendimento tem que ser no gabinete da própria OS.
        if (order.required_behavior != ServiceBehavior.RECORD
                and (kind != ServiceOrderTargetType.COMPUTER_CASE or order.target_type != kind)):
            raise ValueError('This service requires the computer case target of the order.')
        same_scope = kind == order.target_type
        if same_scope:
            field = self.repository.TARGETS[kind.value][1]
            if getattr(order, field) != identity:
                raise ValueError('Attendance target differs from the service order target.')
        # Alvo diferente da OS só é aceito para gabinetes numa OS de laboratório que permite inspecionar gabinetes.
        elif kind != ServiceOrderTargetType.COMPUTER_CASE or not self._allows_additional_case_targets(order):
            raise ValueError('Attendance target is incompatible with the service snapshot.')
        if self.repository.target(kind.value, identity) is None:
            self._missing_target()

    # Erro padrão para alvo inexistente.
    @staticmethod
    def _missing_target():
        raise ValueError('Attendance target does not exist.')

    # Diz se uma OS de laboratório pode incluir atendimentos em gabinetes (serviço com GABINETE/INSPECIONAR).
    @staticmethod
    def _allows_additional_case_targets(order):
        return (
            order.target_type == ServiceOrderTargetType.LABORATORY
            and ('GABINETE', 'INSPECIONAR') in pair_set(order.classification_rules['acoes_permitidas'])
        )

    # Tipos de alvo que podem receber atendimento nesta OS.
    def registration_target_types(self, order):
        types = [order.target_type]
        if self._allows_additional_case_targets(order):
            types.append(ServiceOrderTargetType.COMPUTER_CASE)
        return types

    # Lista os alvos que ainda podem ser incluídos na OS (tira os que já têm atendimento).
    def registration_target_choices(self, order, attendances, kind, user):
        self.actor(user)
        if kind not in self.registration_target_types(order):
            return []

        _, field = self.repository.TARGETS[kind.value]
        identity = getattr(order, field) if kind == order.target_type else None
        if kind == order.target_type and identity is None:
            return []
        excluded_ids = [getattr(row, field) for row in attendances if row.target_type == kind]
        return self.repository.target_choices(kind.value, identity=identity, excluded_ids=excluded_ids)

    # Valida a lista de ações do atendimento contra as regras do serviço da OS.
    def validate_actions(self, order, attendance, actions, complete=False):
        if not isinstance(actions, list):
            raise ValueError('Actions must be a structured list.')
        allowed = pair_set(order.classification_rules['acoes_permitidas'])
        validate_obligations(attendance.context, order.classification_rules)
        seen = set()
        # Na conclusão, cada atendimento precisa ter pelo menos uma ação.
        if complete and not actions:
            raise ValueError('Complete all existing attendances with explicit actions.')
        for action in actions:
            if not isinstance(action, dict):
                raise ValueError('Invalid attendance action.')
            # A sequência de cada ação não pode se repetir.
            sequence = self.positive(action.get('sequencia'))
            if sequence in seen:
                raise ValueError('Action sequences must be unique.')
            seen.add(sequence)
            # O par componente/ação tem que estar entre os permitidos pelo serviço e combinar com o alvo.
            component, verb = action.get('componente'), action.get('acao')
            if not isinstance(component, str) or not isinstance(verb, str) or (component, verb) not in allowed:
                raise ValueError('Action is incompatible with the service snapshot.')
            if component not in self.TARGET_COMPONENTS[attendance.target_type.value]:
                raise ValueError('Action is incompatible with the effective attendance target.')
            # Previsto e executado são sim/não; a quantidade executada tem que bater com "executada".
            if type(action.get('prevista')) is not bool or (action.get('executada') is not None and type(action['executada']) is not bool):
                raise ValueError('Planned and executed flags require booleans.')
            planned, executed = action.get('quantidade_prevista'), action.get('quantidade_executada')
            if planned is not None:
                self.positive(planned)
            if executed is not None and (type(executed) is not int or executed < 0
                or (action.get('executada') is True and executed == 0) or (action.get('executada') is False and executed != 0)):
                raise ValueError('Executed quantity disagrees with execution.')
            # Na conclusão, toda ação precisa dizer se foi executada ou não.
            if complete and action.get('executada') is None:
                raise ValueError('Complete all existing attendances with explicit execution results.')
            # Se o que foi feito difere do planejado, a justificativa é obrigatória.
            divergent = action.get('executada') is not None and (action['prevista'] != action['executada']
                or (planned is not None and executed is not None and planned != executed))
            if divergent and not self.text(action.get('justificativa')):
                raise ValueError('Execution differing from planning requires a justification.')

    # Monta uma ação planejada (componente, ação, prevista, quantidade), ainda sem execução.
    def plan(self, data, sequence, actor=None, reason=None):
        self.fields(data, self.PLANNING_FIELDS)
        if type(data.get('prevista')) is not bool:
            raise ValueError('Planned flag requires a boolean.')
        action = {'sequencia': sequence, 'componente': data.get('componente'), 'acao': data.get('acao'),
            'prevista': data['prevista'], 'executada': None, 'quantidade_prevista': data.get('quantidade_prevista'),
            'quantidade_executada': None, 'justificativa': None, 'observacao': self.text(data.get('observacao'))}
        if actor:
            action.update(adicionada_por_id=actor.id, adicionada_em=datetime.now(timezone.utc).isoformat(), motivo_acrescimo=reason)
        return action

    # REGISTRA UM ATENDIMENTO na OS: alvo, ações planejadas e, se o serviço muda a configuração, a configuração de referência.
    @atomic_service_operation
    def register_attendance(self, order_id, user, data):
        self.actor(user)
        self.fields(data, {'target_type', 'target_id', 'actions'})
        kind = ServiceOrderTargetType(data.get('target_type'))
        identity = self.positive(data.get('target_id'))
        order, rows = self.lock_order(order_id, [identity] if kind == ServiceOrderTargetType.COMPUTER_CASE else [])
        self.actor(user)
        # O alvo tem que combinar com a OS e o serviço.
        self.compatible(order, kind, identity)
        # Em OS automática de coleta, o atendimento nasce da associação da coleta, não por aqui.
        if order.required_behavior == ServiceBehavior.OBSERVABLE and order.origin != ServiceOrderOrigin.MANUAL:
            raise ValueError('Automatic observable attendances originate in collection association.')
        # O mesmo alvo não pode ter dois atendimentos na mesma OS.
        field = self.repository.TARGETS[kind.value][1]
        if any(row.target_type == kind and getattr(row, field) == identity for row in rows):
            raise ValueError('This target is already explicitly included in the order.')
        plans = data.get('actions', [])
        if not isinstance(plans, list):
            raise ValueError('Actions must be a list of explicit planned pairs.')
        row = ServiceOrderAttendance(service_order_id=order.id, target_type=kind, **{field: identity},
            registered_at=datetime.now(timezone.utc), context=self.repository.context(kind.value, identity),
            required_behavior=order.required_behavior, actions=[self.plan(item, i + 1) for i, item in enumerate(plans)])
        self.validate_actions(order, row, row.actions)
        # Serviço que muda a configuração: os componentes planejados têm que ser de uma única partição (hardware, sistema, firmware...).
        if order.required_behavior == ServiceBehavior.OBSERVABLE:
            components = {'PLACA_MAE' if item['componente'] == 'PLACA' else item['componente']
                for item in row.actions if item['prevista'] is True}
            partitions = [name for name, groups in PARTITIONS.items() if components and components <= groups]
            if len(partitions) != 1:
                raise ValueError('Select explicit planned components belonging to one observable service partition.')
            # Guarda a configuração confirmada atual do gabinete como referência; sem ela, não dá para planejar.
            configuration = CollectionProcessingRepository().current_configuration(identity)
            if configuration is None:
                raise ValueError('The computer case needs a confirmed configuration before planning observable service.')
            row.reference_configuration_id = configuration.id
            row.context['servico_coleta'] = {'versao': 1, 'particao': partitions[0],
                'componentes_obrigatorios': sorted(components)}
            # Planning fixes the confirmed reference, not a fictitious observed
            # divergence. No evidence, execution actor or intervention is created.
            row.divergence_source_collection_id = None
        # Registration has no separate actor column. Responsibility is explicit
        # draft data; do not fabricate it merely because this actor included a target.
        validate_obligations(row.context, order.classification_rules)
        self.repository.add(row)
        self.orders.commit()
        return row

    # Busca um atendimento ainda aberto da OS, com a OS travada.
    def current(self, order_id, attendance_id):
        self.positive(attendance_id)
        order, rows = self.lock_order(order_id)
        row = next((item for item in rows if item.id == attendance_id), None)
        if row is None or row.completed_at is not None:
            raise ValueError('Missing or completed attendance cannot be edited.')
        self.compatible(order, row.target_type, getattr(row, self.repository.TARGETS[row.target_type.value][1]))
        return order, row

    # Salva o rascunho do atendimento: responsável, datas, resultado e execução das ações.
    @atomic_service_operation
    def update_attendance_draft(self, order_id, attendance_id, user, data, *, expected_timestamps=None):
        self.actor(user)
        order, row = self.current(order_id, attendance_id)
        self.actor(user)
        # Campos aceitos dependem do serviço: data da intervenção (configuração) ou dados da fonte (troca de fonte).
        allowed = {'responsible_technician_id', 'serviced_at', 'result_code', 'result_description', 'execution'}
        if order.required_behavior == ServiceBehavior.OBSERVABLE:
            allowed.add('intervention_at')
        if order.required_behavior == ServiceBehavior.POWER_SUPPLY:
            allowed |= self.POWER_SUPPLY_FIELDS
        self.fields(data, allowed)
        changes = {}
        for name, value in data.items():
            if name == 'execution':
                continue
            if name == 'result_description': value = self.text(value)
            elif name in ('serviced_at', 'intervention_at'):
                value = self.date(value)
                # Se outra pessoa mudou o horário desde que o formulário abriu, recusa para não sobrescrever.
                if expected_timestamps is not None and name in expected_timestamps:
                    # current() locks and reloads the attendance before this comparison.
                    stored = getattr(row, name)
                    display_time = local_datetime(stored) if stored is not None else None
                    stored_utc = display_time.astimezone(timezone.utc) if display_time is not None else None
                    if expected_timestamps[name] != stored_utc:
                        raise AttendanceTimeConflict(name)
                    if display_time is not None and value is not None:
                        projected = display_time.replace(tzinfo=None, microsecond=display_time.microsecond // 1000 * 1000)
                        if local_datetime(value).replace(tzinfo=None) == projected:
                            value = self.date(stored_utc)
            elif name in self.POWER_SUPPLY_FIELDS: value = self.power_supply_value(name, value)
            elif name == 'result_code': value = AttendanceResult(value) if value not in (None, '') else None
            # O técnico responsável tem que ser um técnico ativo.
            elif value is not None:
                # Equal numeric values must still satisfy the identity type contract.
                self.positive(value)
                if value != row.responsible_technician_id:
                    person = UsuarioRepository().find_current_by_id(value)
                    if person is None or not person.ativo or person.perfil != PerfilUsuario.TECNICO:
                        raise ValueError('Attendance responsibility requires an active technician.')
            changes[name] = value
        # Aplica a execução de cada ação (executada, quantidade, justificativa) pela sequência.
        actions = deepcopy(row.actions)
        updates = data.get('execution', [])
        if not isinstance(updates, list):
            raise ValueError('Execution updates must be a list.')
        seen = set()
        for update in updates:
            self.fields(update, self.EXECUTION_FIELDS | {'sequencia'})
            sequence = self.positive(update.get('sequencia'))
            action = next((item for item in actions if item['sequencia'] == sequence), None)
            if action is None or sequence in seen:
                raise ValueError('Execution must refer to distinct existing sequences.')
            seen.add(sequence)
            for name in self.EXECUTION_FIELDS & set(update):
                action[name] = self.text(update[name]) if name in ('justificativa', 'observacao') else update[name]
        # Valida as ações de novo e só então grava as mudanças.
        self.validate_actions(order, row, actions)
        for name, value in changes.items(): setattr(row, name, value)
        row.actions = actions
        self.orders.commit()
        return row

    # Valida os dados da fonte nova: modelo (texto), potência (watts) e bivolt (sim/não).
    def power_supply_value(self, field, value):
        if value is None:
            return None
        if field == 'proposed_power_supply_model':
            model = self.text(value, True)
            if '\x00' in model or any(0xd800 <= ord(char) <= 0xdfff for char in model):
                raise ValueError('Informe um modelo de fonte com texto válido.')
            if len(model) > POWER_SUPPLY_MODEL_MAX:
                raise ValueError('O modelo da fonte excede o limite de %d caracteres.' % POWER_SUPPLY_MODEL_MAX)
            return model
        if field == 'proposed_power_supply_watts':
            watts = self.positive(value)
            if watts > POWER_SUPPLY_WATTS_MAX:
                raise ValueError('A potência excede o limite de armazenamento em watts.')
            return watts
        if type(value) is not bool:
            raise ValueError('Informe bivolt como sim, não ou desconhecido.')
        return value

    # Acrescenta ações a um atendimento já planejado, com motivo obrigatório.
    @atomic_service_operation
    def extend_attendance(self, order_id, attendance_id, user, data):
        actor = self.actor(user)
        self.fields(data, {'actions', 'reason'})
        reason = self.text(data.get('reason'), True)
        order, row = self.current(order_id, attendance_id)
        actor = self.actor(user)
        additions = data.get('actions')
        if not isinstance(additions, list) or not additions:
            raise ValueError('Select an action to append.')
        actions = deepcopy(row.actions)
        sequence = max((item['sequencia'] for item in actions), default=0)
        actions.extend(self.plan(item, sequence + i + 1, actor, reason) for i, item in enumerate(additions))
        self.validate_actions(order, row, actions)
        context = deepcopy(row.context)
        service = context.get('servico_coleta')
        # Se o serviço muda a configuração, amplia os componentes obrigatórios e registra quem ampliou e por quê.
        if order.required_behavior == ServiceBehavior.OBSERVABLE and service:
            previous = set(service['componentes_obrigatorios'])
            components = {'PLACA_MAE' if item['componente'] == 'PLACA' else item['componente']
                for item in additions if item['prevista'] is True}
            service['componentes_obrigatorios'] = sorted(previous | components)
            validate_obligations(context, order.classification_rules)
            context.setdefault('ampliacoes_servico', []).append({'autor_id': actor.id,
                'registrado_em': datetime.now(timezone.utc).isoformat(), 'motivo': reason,
                'componentes_anteriores': sorted(previous), 'componentes_acrescentados': sorted(components - previous)})
            row.context = context
        row.actions = actions
        # Componentes novos podem já estar cobertos por evidências existentes; reavalia essa cobertura.
        if order.required_behavior == ServiceBehavior.OBSERVABLE and service:
            added_components = components - previous
            if added_components:
                from app.services.collection_processing_service import CollectionProcessingService
                CollectionProcessingService().reconcile_planned_coverage(order, row, added_components, actor, reason)
        self.orders.commit()
        return row

    # Corrige o contexto do atendimento (laboratório/estação declarados), guardando o antes e o depois.
    @atomic_service_operation
    def complement_context(self, order_id, attendance_id, user, data):
        actor = self.actor(user)
        self.fields(data, {'context', 'origin', 'reason'})
        order, row = self.current(order_id, attendance_id)
        after = data.get('context')
        if not isinstance(after, dict):
            raise ValueError('Context must be a structured object.')
        self.fields(after, self.CONTEXT_FIELDS)
        after = deepcopy(after)
        for name in ('laboratorio_id', 'estacao_id'):
            if after.get(name) is not None:
                kind = 'LABORATORY' if name == 'laboratorio_id' else 'WORKSTATION'
                if self.repository.target(kind, self.positive(after[name])) is None: self._missing_target()
        station = self.repository.target('WORKSTATION', after['estacao_id']) if after.get('estacao_id') else None
        # A estação declarada tem que pertencer ao laboratório declarado.
        if station and after.get('laboratorio_id') and station.laboratory_id != after['laboratorio_id']:
            raise ValueError('Declared station and laboratory are incompatible.')
        for name in ('laboratorio_nome', 'estacao_codigo'):
            if name in after: after[name] = self.text(after[name])
        context = deepcopy(row.context)
        chain = context.setdefault('complementos', [])
        before = deepcopy(chain[-1]['depois'] if chain else {k:v for k,v in context.items() if k in self.CONTEXT_FIELDS})
        if before == after:
            raise ValueError('Context is unchanged.')
        chain.append({'autor_id': actor.id, 'registrado_em': datetime.now(timezone.utc).isoformat(),
            'motivo': self.text(data.get('reason'), True), 'origem': self.text(data.get('origin'), True),
            'antes': before, 'depois': after})
        row.context = context
        self.orders.commit()
        return row

    # CONFERE SE OS ATENDIMENTOS ESTÃO COMPLETOS para concluir a OS.
    def validate_completion(self, order, rows):
        for row in rows:
            # O atendimento não pode estar já concluído nem ter comportamento diferente da OS.
            if row.required_behavior != order.required_behavior or row.completed_at is not None:
                raise ValueError('Attendance is incompatible or already completed.')
            # Exige técnico responsável, data, resultado e descrição do resultado.
            if row.responsible_technician_id is None or row.serviced_at is None or row.result_code is None or not self.text(row.result_description):
                raise ValueError('Complete all existing attendances with responsibility, date, result and description.')
            self.date(row.serviced_at)
            # O alvo continua compatível e todas as ações dizem se foram executadas.
            self.compatible(order, row.target_type, getattr(row, self.repository.TARGETS[row.target_type.value][1]))
            self.validate_actions(order, row, row.actions, complete=True)
            # Fora do serviço só de registro, o técnico responsável precisa estar ativo.
            if order.required_behavior != ServiceBehavior.RECORD:
                responsible = UsuarioRepository().find_current_by_id(row.responsible_technician_id)
                if responsible is None or not responsible.ativo or responsible.perfil != PerfilUsuario.TECNICO:
                    raise ValueError('Cada atendimento deve ter um técnico responsável ativo.')

    # Componentes que foram de fato executados no atendimento (os que a evidência tem que cobrir).
    def executed_observable_components(self, row):
        collection_codes = {action_code: group for group, action_code in ACTION_COMPONENTS.items()}
        groups = {collection_codes.get(action['componente'], action['componente']) for action in row.actions
            if action.get('executada') is True}
        if not groups:
            # This edge has a separate product decision pending. Do not let
            # an empty coverage subset pass as proof of an intervention.
            raise ValueError('O encerramento observável sem ações executadas aguarda definição.')
        return groups

    # VALIDA A EVIDÊNCIA ESCOLHIDA: a coleta tem que provar a mudança feita no atendimento.
    def selected_evidence(self, order, row, link):
        """Read and validate one exact link; the caller holds R3 for writes."""
        # O vínculo tem que ser deste atendimento e deste gabinete.
        if link.attendance_id != row.id or link.computer_case_id != row.computer_case_id:
            raise ValueError('O vínculo deve pertencer a este atendimento e gabinete.')
        # A coleta tem que ser válida, processada e com a revisão aprovada, gerando uma configuração.
        collection = CollectionRepository().find_by_id(link.collection_id)
        if (collection is None or collection.computer_case_id != row.computer_case_id
                or not collection.is_valid or collection.processing_status != CollectionProcessingStatus.PROCESSED
                or collection.review_status != CollectionReviewStatus.APPROVED
                or collection.review_decided_at is None or collection.resulting_configuration_id is None):
            raise ValueError('A coleta vinculada precisa estar processada e aprovada.')
        # A coleta tem que ter sido feita depois da intervenção (senão não prova nada).
        intervention = self.date(row.intervention_at)
        if intervention is None or collection.collected_at is None or collection.collected_at <= intervention:
            raise ValueError('A coleta precisa ser estritamente posterior à intervenção registrada.')
        # A comparação aprovada tem que ser a mesma usada no vínculo (mesma configuração de base).
        context = collection.association_context or {}
        resolve_context_binding(context)
        if (context.get('versao_comparacao') != link.comparison_version or link.comparison_version == 1
                or context.get('origem_configuracao_id') != link.compared_configuration_id
                or collection.reference_configuration_id != link.compared_configuration_id):
            raise ValueError('A base e o binding do vínculo devem corresponder à comparação aprovada.')
        # O que foi executado tem que estar dentro da partição do atendimento.
        groups = self.executed_observable_components(row)
        partition = (row.context.get('servico_coleta') or {}).get('particao')
        if partition not in PARTITIONS or not groups <= PARTITIONS[partition]:
            raise ValueError('A execução precisa corresponder à partição do atendimento.')
        # O vínculo tem que cobrir tudo o que foi executado, e só componentes permitidos pelo serviço.
        covered = set(link.related_components)
        permitted_actions = pair_set(order.classification_rules['acoes_permitidas'])
        service_components = {component for component, _ in permitted_actions}
        permitted_groups = {group for group in PARTITIONS[partition]
            if ACTION_COMPONENTS.get(group, group) in service_components}
        if not groups <= covered or not covered <= permitted_groups:
            raise ValueError('O vínculo precisa cobrir todas as ações executadas no serviço.')
        # A aprovação tem que apontar para a configuração resultante deste gabinete.
        repository = CollectionProcessingRepository()
        configuration = repository.configuration(link.compared_configuration_id)
        result = repository.configuration(collection.resulting_configuration_id)
        if (configuration is None or result is None or result.computer_case_id != row.computer_case_id
                or (result.id != configuration.id and result.source_collection_id != collection.id)):
            raise ValueError('A decisão aprovada precisa apontar para sua configuração resultante.')
        # A continuidade entre a configuração anterior e a coleta tem que estar provada para os componentes executados.
        if ConfigurationContinuityService().evaluate(row, configuration, collection, groups)['status'] != 'PROVEN':
            raise ValueError('O vínculo precisa demonstrar continuidade para os componentes executados.')
        return collection

    # Troca de fonte: exige a ação FONTE/SUBSTITUIR executada e os dados da fonte nova.
    def power_supply_change(self, row):
        if not any(action['componente'] == 'FONTE' and action['acao'] == 'SUBSTITUIR'
                   and action['executada'] is True for action in row.actions):
            raise ValueError('Registre a substituição da fonte como executada.')
        values = {field: self.power_supply_value(field, getattr(row, field)) for field in self.POWER_SUPPLY_FIELDS}
        model = values['proposed_power_supply_model']
        watts = values['proposed_power_supply_watts']
        if model is None or watts is None:
            raise ValueError('Informe o modelo da fonte e uma potência positiva em watts.')
        case = self.repository.target('COMPUTER_CASE', row.computer_case_id)
        if case is None:
            self._missing_target()
        return case, {'modelo': model, 'potencia_watts': watts, 'bivolt': values['proposed_power_supply_dual_voltage']}

    # Para a tela de conclusão: lista as evidências de cada atendimento e diz por que uma não serve.
    def completion_options(self, order, rows):
        """Display current evidence eligibility. Finish rechecks it under locks."""
        if order.required_behavior != ServiceBehavior.OBSERVABLE or not order.classification_rules:
            return {}
        options = {row.id: [] for row in rows}
        by_id = {row.id: row for row in rows}
        if not by_id:
            return options
        for link in CollectionProcessingRepository().evidences(attendance_ids=list(by_id)):
            row = by_id[link.attendance_id]
            try:
                self.validate_completion(order, [row])
                self.selected_evidence(order, row, link)
            except ValueError as error:
                reason = str(error)
            else:
                reason = None
            options[row.id].append({'link': link, 'reason': reason})
        return options

    # Histórico de atendimentos de um alvo (técnico ou coordenador).
    def list_history(self, kind, identity, user):
        require_actor(user, (PerfilUsuario.TECNICO, PerfilUsuario.COORDENADOR))
        kind = ServiceOrderTargetType(kind).value
        self.repository.context(kind, self.positive(identity))
        return self.repository.history(kind, identity)

    # Filtros aceitos na consulta de histórico de manutenção.
    HISTORY_PARAMETERS = frozenset({'target_type', 'target_id', 'laboratory_id', 'workstation_id', 'start', 'end'})

    # Consulta do histórico de manutenção com filtros combináveis (alvo, laboratório, estação, período).
    def search_history(self, user, args):
        """Validated, combinable maintenance-history filters.

        Unknown, repeated or malformed parameters raise ValueError with a
        Portuguese message; a valid filter without matches is simply an empty
        result. Returns (rows, normalized filters).
        """
        require_actor(user, (PerfilUsuario.TECNICO, PerfilUsuario.COORDENADOR))
        keys = list(args.keys())
        # Recusa parâmetro desconhecido ou repetido.
        if set(keys) - self.HISTORY_PARAMETERS:
            raise ValueError('Parâmetro de consulta desconhecido.')
        values = {}
        for key in keys:
            raw = args.getlist(key) if hasattr(args, 'getlist') else [args[key]]
            if len(raw) != 1:
                raise ValueError('Parâmetro de consulta repetido.')
            values[key] = raw[0].strip() if isinstance(raw[0], str) else raw[0]

        # Lê um id do filtro; tem que ser número dentro do limite do banco.
        def identity(name, label):
            value = values.get(name)
            if not value:
                return None
            # Length first: int() of an enormous digit string raises on its own,
            # and anything above the INTEGER column range can never exist.
            if not (value.isascii() and value.isdecimal()) or len(value) > 10 or not 0 < int(value) <= DATABASE_INTEGER_MAX:
                raise ValueError(f'Selecione {label} da lista.')
            return int(value)

        # Lê uma data do filtro no formato AAAA-MM-DD.
        def day(name, label):
            value = values.get(name)
            if not value:
                return None
            try:
                if len(value) != 10:
                    raise ValueError
                return date.fromisoformat(value)
            except ValueError:
                raise ValueError(f'Informe {label} no formato AAAA-MM-DD.') from None

        kind = None
        if values.get('target_type'):
            try:
                kind = ServiceOrderTargetType(values['target_type'])
            except ValueError:
                raise ValueError('Selecione um tipo de alvo válido.') from None
        target_id = identity('target_id', 'o alvo')
        if target_id is not None and kind is None:
            raise ValueError('Selecione o tipo de alvo antes de escolher o alvo.')
        laboratory_id = identity('laboratory_id', 'o laboratório')
        workstation_id = identity('workstation_id', 'a estação')
        start, end = day('start', 'a data inicial'), day('end', 'a data final')
        # A data inicial não pode ser depois da final.
        if start and end and start > end:
            raise ValueError('A data inicial não pode ser posterior à data final.')
        for kind_name, ident in (('LABORATORY', laboratory_id), ('WORKSTATION', workstation_id)):
            if ident is not None and self.repository.target(kind_name, ident) is None:
                raise ValueError('O laboratório ou a estação escolhidos não existem.')
        # A estação escolhida tem que ser do laboratório escolhido.
        if laboratory_id is not None and workstation_id is not None:
            if self.repository.target('WORKSTATION', workstation_id).laboratory_id != laboratory_id:
                raise ValueError('A estação escolhida não pertence ao laboratório escolhido.')
        if kind is not None and target_id is not None:
            self.repository.context(kind.value, target_id)  # existing target, else ValueError
        rows = []
        # Só consulta o banco se pelo menos um filtro foi informado.
        if any(item is not None for item in (target_id, laboratory_id, workstation_id, start, end)):
            rows = self.repository.search_history(
                kind=kind.value if kind and target_id is not None else None, identity=target_id,
                laboratory_id=laboratory_id, workstation_id=workstation_id, start=start, end=end)
        return rows, {'kind': kind, 'target_id': target_id, 'laboratory_id': laboratory_id,
                      'workstation_id': workstation_id, 'start': start, 'end': end}

    # Lista os alvos para o filtro do histórico, incluindo os já baixados.
    def history_target_choices(self, kind, user):
        require_actor(user, (PerfilUsuario.TECNICO, PerfilUsuario.COORDENADOR))
        return self.repository.target_choices(kind.value, include_disposed=True)

    # Lista os atendimentos de uma OS.
    def list_for_order(self, order_id, user):
        require_actor(user, (PerfilUsuario.TECNICO, PerfilUsuario.COORDENADOR))
        return self.orders.list_attendances(order_id)

    # Lista os técnicos ativos (para escolher o responsável).
    def technicians(self):
        return UsuarioRepository().listar({'perfil': PerfilUsuario.TECNICO, 'ativo': True})

    # Mostra o contexto atual (laboratório/estação) de um alvo.
    def current_context(self, kind, identity, user):
        require_actor(user, (PerfilUsuario.TECNICO, PerfilUsuario.COORDENADOR))
        return self.repository.context(ServiceOrderTargetType(kind).value, self.positive(identity))
