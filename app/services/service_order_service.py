from __future__ import annotations

from collections.abc import Mapping
from copy import deepcopy
from app.domain.enums import ServiceBehavior, ServiceOrderOrigin
from app.domain.service_rules import snapshot_rules, validate_rules, pair_set
from app.domain.collection_processing import validate_obligations
from app.services.service_authorization import require_actor
from app.services.service_order_attendance_service import ServiceOrderAttendanceService
from app.services.asset_disposal_service import AssetDisposalService
from datetime import datetime, timezone

from app.domain.enums import (
    MaintenanceType,
    PerfilUsuario,
    ProblemScope,
    ServiceOrderStatus,
    ServiceOrderTargetType,
    TicketHistoryEvent,
    TicketScope,
    TicketStatus,
)
from app.domain.models import ServiceOrder, Ticket, TicketHistory, Usuario, ServiceOrderClassificationChange
from app.extensions import db
from app.repositories.computer_case_repository import ComputerCaseRepository
from app.repositories.collection_processing_repository import CollectionProcessingRepository
from app.repositories.laboratory_repository import LaboratoryRepository
from app.repositories.monitor_repository import MonitorRepository
from app.repositories.problem_type_repository import ProblemTypeRepository
from app.repositories.service_order_attendance_repository import ServiceOrderAttendanceRepository
from app.repositories.service_order_repository import ServiceOrderRepository
from app.repositories.ticket_repository import TicketRepository
from app.repositories.workstation_repository import WorkstationRepository
from app.transactions import atomic_service_operation


def order_targets_asset(order) -> bool:
    """True for OS whose own target is a computer case or a monitor."""
    return order.target_type in (ServiceOrderTargetType.COMPUTER_CASE, ServiceOrderTargetType.MONITOR)


class ServiceOrderService:
    """Use cases for technical service order execution."""

    PROBLEM_SCOPE_BY_TARGET = {
        ServiceOrderTargetType.LABORATORY: ProblemScope.LABORATORY,
        ServiceOrderTargetType.WORKSTATION: ProblemScope.WORKSTATION,
        ServiceOrderTargetType.COMPUTER_CASE: ProblemScope.COMPUTER_CASE,
        ServiceOrderTargetType.MONITOR: ProblemScope.MONITOR,
    }

    def __init__(
        self,
        service_order_repository: ServiceOrderRepository | None = None,
        ticket_repository: TicketRepository | None = None,
        problem_type_repository: ProblemTypeRepository | None = None,
        laboratory_repository: LaboratoryRepository | None = None,
        workstation_repository: WorkstationRepository | None = None,
        computer_case_repository: ComputerCaseRepository | None = None,
        monitor_repository: MonitorRepository | None = None,
    ) -> None:
        self.service_order_repository = service_order_repository or ServiceOrderRepository()
        self.ticket_repository = ticket_repository or TicketRepository()
        self.problem_type_repository = problem_type_repository or ProblemTypeRepository()
        self.laboratory_repository = laboratory_repository or LaboratoryRepository()
        self.workstation_repository = workstation_repository or WorkstationRepository()
        self.computer_case_repository = computer_case_repository or ComputerCaseRepository()
        self.monitor_repository = monitor_repository or MonitorRepository()

    @atomic_service_operation
    def create_for_ticket(self, ticket: Ticket, technician: Usuario, data: Mapping[str, object]) -> ServiceOrder:
        """Creates an OS from an existing ticket and moves the ticket into technical handling."""
        self._ensure_technician(technician)
        # The same ticket lock used by resolution protects both the status
        # check and OS construction; no stale caller object can reopen it.
        ticket = self.ticket_repository.lock_for_resolution(ticket.id)
        if ticket is None:
            raise ValueError("Ticket no longer exists.")
        if ticket.status in (TicketStatus.RESOLVIDO, TicketStatus.CANCELADO):
            raise ValueError("Closed or canceled tickets cannot originate service orders.")

        target_type, target_ids = self._target_from_ticket(ticket)
        service_order = self._build_service_order(
            technician=technician,
            data={**dict(data), **target_ids, "target_type": target_type.value},
            ticket=ticket,
        )
        previous_status = ticket.status
        ticket.status = TicketStatus.EM_ATENDIMENTO
        ticket.assigned_to_user = technician
        self._add_ticket_history(
            ticket,
            "Service order created for ticket.",
            technician,
            previous_status,
            ticket.status,
        )
        db.session.add(service_order)
        return self.service_order_repository.commit(service_order)

    @atomic_service_operation
    def create_standalone(self, technician: Usuario, data: Mapping[str, object]) -> ServiceOrder:
        """Creates a standalone technical OS, useful for preventive or planned work."""
        self._ensure_technician(technician)
        service_order = self._build_service_order(technician=technician, data=data, ticket=None)
        return self.service_order_repository.save(service_order)

    @atomic_service_operation
    def update_service_order(self, service_order: ServiceOrder, data: Mapping[str, object], user=None) -> ServiceOrder:
        self._ensure_technician(user)
        service_order = self._lock_for_edit(service_order, user)
        self._reject_system_fields(data)
        if set(data) & {'problem_type_id', 'maintenance_type', 'target_type', 'computer_case_id', 'monitor_id', 'workstation_id', 'laboratory_id'}:
            raise ValueError('Use tracked classification; narrative editing cannot change service or target.')
        if service_order.status in (ServiceOrderStatus.FINALIZADA, ServiceOrderStatus.CANCELADA):
            raise ValueError("Finished or canceled service orders cannot be edited.")

        service_order.diagnosis = self._normalize_optional_text(data.get("diagnosis", service_order.diagnosis or ""))
        service_order.performed_service = self._normalize_optional_text(
            data.get("performed_service", service_order.performed_service or "")
        )
        service_order.notes = self._normalize_optional_text(data.get("notes", service_order.notes or ""))
        return self.service_order_repository.commit(service_order)

    @atomic_service_operation
    def change_status(
        self,
        service_order: ServiceOrder,
        status: object,
        user: Usuario,
        reason: object,
    ) -> ServiceOrder:
        self._ensure_technician(user)
        service_order = self._lock_for_edit(service_order, user)
        if service_order.status in (ServiceOrderStatus.FINALIZADA, ServiceOrderStatus.CANCELADA):
            raise ValueError("Finished or canceled service orders cannot change status.")

        new_status = self._normalize_status(status)
        if new_status in (ServiceOrderStatus.FINALIZADA, ServiceOrderStatus.CANCELADA):
            raise ValueError("Use the finish or cancel action for final service order statuses.")
        if new_status == service_order.status:
            raise ValueError("Service order already has this status.")

        notes = self._append_note(
            service_order.notes,
            self._normalize_required_text(reason, "Reason is required."),
        )
        service_order.status = new_status
        service_order.notes = notes
        return self.service_order_repository.commit(service_order)

    @atomic_service_operation
    def finish_service_order(self, service_order: ServiceOrder, user: Usuario, data: Mapping[str, object]) -> ServiceOrder:
        self._ensure_technician(user)
        attendance_service = ServiceOrderAttendanceService()
        service_order, attendances = attendance_service.lock_order(service_order.id)
        actor = self._ensure_technician(user)

        self._reject_system_fields(data)
        behavior = service_order.required_behavior
        allowed = {'diagnosis', 'performed_service', 'notes', 'csrf_token'}
        if behavior == ServiceBehavior.OBSERVABLE:
            allowed.add('evidence_selections')
        attendance_service.fields(data, allowed)
        if service_order.technician_id is None or service_order.problem_type_id is None or service_order.maintenance_type is None or service_order.classification_rules is None:
            raise ValueError('Classify and assign the service order before completion.')
        if behavior != ServiceBehavior.RECORD and not attendances:
            raise ValueError('Registre pelo menos um atendimento antes de concluir.')
        if order_targets_asset(service_order):
            # A direct OS for a case or monitor concludes only with an attendance
            # of that very asset. Laboratory and workstation (infrastructure)
            # orders need no attendance and never invent an attended equipment.
            field = attendance_service.repository.TARGETS[service_order.target_type.value][1]
            own = getattr(service_order, field)
            if not any(row.target_type == service_order.target_type and getattr(row, field) == own
                       for row in attendances):
                raise ValueError('Registre um atendimento para o próprio ativo da OS antes de concluir.')
        self._validate_attendances(service_order, service_order.classification_rules)
        attendance_service.validate_completion(service_order, attendances)
        diagnosis = self._normalize_required_text(data.get("diagnosis", ""), "Diagnosis is required.")
        performed_service = self._normalize_required_text(
            data.get("performed_service", ""),
            "Performed service is required.",
        )
        notes = self._normalize_optional_text(data.get("notes", service_order.notes or ""))

        evidence = {}
        source_change = None
        if behavior == ServiceBehavior.OBSERVABLE:
            choices = data.get('evidence_selections')
            if not isinstance(choices, Mapping):
                raise ValueError('Escolha explicitamente uma evidência por atendimento.')
            for attendance_id, evidence_id in choices.items():
                attendance_service.positive(attendance_id)
                attendance_service.positive(evidence_id)
            if set(choices) != {row.id for row in attendances} or len(set(choices.values())) != len(choices):
                raise ValueError('Escolha exatamente um vínculo distinto para cada atendimento da OS.')
            links = {link.id: link for link in CollectionProcessingRepository().evidences(attendance_ids=list(choices))}
            for row in attendances:
                attendance_service.executed_observable_components(row)
                link = links.get(choices[row.id])
                if link is None:
                    raise ValueError('A evidência escolhida precisa estar vinculada ao atendimento.')
                evidence[row.id] = attendance_service.selected_evidence(service_order, row, link)
        elif behavior == ServiceBehavior.POWER_SUPPLY:
            if len(attendances) != 1:
                raise ValueError('A troca de fonte exige um único atendimento no gabinete-alvo.')
            source_change = attendance_service.power_supply_change(attendances[0])

        # All validations have passed. Stage the selected facts with the order
        # closing in the same admitted transaction and its single commit.
        if source_change is not None:
            case, proposed = source_change
            attendance = attendances[0]
            attendance.previous_power_supply = {'modelo': case.power_supply_model,
                'potencia_watts': case.power_supply_watts, 'bivolt': case.power_supply_bivolt}
            attendance.resulting_power_supply = proposed
            case.power_supply_model = proposed['modelo']
            case.power_supply_watts = proposed['potencia_watts']
            case.power_supply_bivolt = proposed['bivolt']
        service_order.diagnosis = diagnosis
        service_order.performed_service = performed_service
        service_order.notes = notes
        service_order.status = ServiceOrderStatus.FINALIZADA
        service_order.closed_at = datetime.now(timezone.utc)
        service_order.closed_by_id = actor.id
        # Draft execution/result never completes an attendance independently.
        # All targets receive the same server completion instant in this commit.
        for attendance in attendances:
            if attendance.id in evidence:
                collection = evidence[attendance.id]
                attendance.completion_collection_id = collection.id
                attendance.completion_decision_at = collection.review_decided_at
            attendance.completed_at = service_order.closed_at
        return self.service_order_repository.commit(service_order)

    @atomic_service_operation
    def cancel_service_order(self, service_order: ServiceOrder, user: Usuario, reason: object) -> ServiceOrder:
        self._ensure_technician(user)
        service_order, _ = ServiceOrderAttendanceService().lock_order(service_order.id, require_eligible_assets=False)
        actor = self._ensure_technician(user)
        if service_order.status in (ServiceOrderStatus.FINALIZADA, ServiceOrderStatus.CANCELADA):
            raise ValueError("Service order already has a final status.")

        reason_text = self._normalize_required_text(reason, 'Reason is required.')
        notes = self._append_note(service_order.notes, reason_text)
        service_order.cancellation_reason = reason_text
        service_order.status = ServiceOrderStatus.CANCELADA
        service_order.closed_at = datetime.now(timezone.utc)
        service_order.closed_by_id = actor.id
        service_order.notes = notes
        return self.service_order_repository.commit(service_order)

    def _lock_for_edit(self, order, user):
        # Explicit attendances can make a broad order relevant to disposal.
        # Re-read that set and terminal state with the same order lock.
        order, _ = ServiceOrderAttendanceService().lock_order(order.id)
        self._ensure_technician(user)
        return order

    @staticmethod
    def _reject_system_fields(data):
        if set(data) & {'origin', 'required_behavior', 'classification_rules', 'technician_id', 'closed_by_id', 'cancellation_reason'}:
            raise ValueError('Origin, obligation, snapshot and authorship are controlled by the service.')

    def _validate_attendances(self, order, rules):
        if rules.get('escopo') != order.target_type.value or rules.get('comportamento') != order.required_behavior.value:
            raise ValueError('Classification must preserve the original scope and obligation.')
        allowed = pair_set(validate_rules(rules['escopo'], rules['comportamento'], rules['acoes_permitidas']))
        for attendance in self.service_order_repository.list_attendances(order.id):
            validate_obligations(attendance.context, rules)
            if attendance.required_behavior != order.required_behavior:
                raise ValueError('Classification cannot discard an existing attendance obligation.')
            if attendance.target_type.value != rules['escopo']:
                if not (attendance.target_type == ServiceOrderTargetType.COMPUTER_CASE and ('GABINETE', 'INSPECIONAR') in allowed):
                    raise ValueError('Service is incompatible with an existing attendance target.')
            if not isinstance(attendance.actions, list):
                raise ValueError('Existing attendance actions are invalid.')
            for action in attendance.actions:
                if (not isinstance(action, dict) or not isinstance(action.get('componente'), str)
                    or not isinstance(action.get('acao'), str)
                    or (action['componente'], action['acao']) not in allowed):
                    raise ValueError('Classification cannot discard existing actions.')

    @atomic_service_operation
    def classify(self, order, user, data):
        actor = self._ensure_technician(user)
        self._reject_system_fields(data)
        reason = self._normalize_required_text(data.get('reason'), 'Reason is required.')
        order, _ = ServiceOrderAttendanceService().lock_order(order.id)
        if order is None or order.status in (ServiceOrderStatus.FINALIZADA, ServiceOrderStatus.CANCELADA):
            raise ValueError('Terminal or missing service orders cannot be classified.')
        service = self._get_active_problem_type(data.get('problem_type_id'))
        self._ensure_problem_type_matches_target(service.scope, order.target_type)
        if service.behavior != order.required_behavior:
            raise ValueError('Classification cannot change the original behavior obligation.')
        rules = snapshot_rules(service)
        self._validate_attendances(order, rules)
        category = data.get('maintenance_type', order.maintenance_type)
        category = self._normalize_maintenance_type(category) if category else None
        if order.origin == ServiceOrderOrigin.MANUAL and category is None:
            raise ValueError('Manual service orders require a maintenance type.')
        before = deepcopy(order.classification_rules)
        if rules == before and category == order.maintenance_type:
            raise ValueError('Service order already has this classification.')
        event = ServiceOrderClassificationChange(service_order_id=order.id,
            previous_service_type_id=order.problem_type_id, new_service_type_id=service.id,
            changed_by_id=actor.id, changed_at=datetime.now(timezone.utc), reason=reason,
            previous_rules=before, new_rules=deepcopy(rules),
            adjustment_context={'previous_maintenance_type': order.maintenance_type.value if order.maintenance_type else None,
                                'new_maintenance_type': category.value if category else None})
        order.problem_type_id = service.id
        order.classification_rules = deepcopy(rules)
        order.maintenance_type = category
        self.service_order_repository.add_classification(event)
        return self.service_order_repository.commit(order)

    def list_classifications(self, order):
        return self.service_order_repository.list_classifications(order.id)

    @atomic_service_operation
    def assume_service_order(self, identity, user):
        actor = self._ensure_technician(user)
        ServiceOrderAttendanceService.positive(identity)
        order, _ = ServiceOrderAttendanceService().lock_order(identity)
        actor = self._ensure_technician(user)
        if order.origin != ServiceOrderOrigin.COLLECTION:
            raise ValueError('Only automatic collection orders can be assumed through this operation.')
        if order.technician_id not in (None, actor.id):
            raise ValueError('Another technician already owns this order; refresh the current assignment.')
        if order.technician_id is None:
            order.technician_id = actor.id
        return self.service_order_repository.commit(order)

    def get_service_order(self, service_order_id: int) -> ServiceOrder:
        service_order = self.service_order_repository.find_by_id(service_order_id)
        if service_order is None:
            raise LookupError("Service order not found.")

        return service_order

    def list_service_orders(self, filters: Mapping[str, object] | None = None) -> list[ServiceOrder]:
        filters = filters or {}
        normalized_filters: dict[str, object] = {}

        status = str(filters.get("status", "")).strip()
        if status:
            normalized_filters["status"] = self._normalize_status(status)

        return self.service_order_repository.list_all(normalized_filters)

    def list_by_ticket(self, ticket: Ticket) -> list[ServiceOrder]:
        return self.service_order_repository.list_by_ticket(ticket.id)

    def standalone_target_choices(self, kind: ServiceOrderTargetType, user: Usuario):
        self._ensure_technician(user)
        return ServiceOrderAttendanceRepository().target_choices(kind.value)

    def _build_service_order(
        self,
        technician: Usuario,
        data: Mapping[str, object],
        ticket: Ticket | None,
    ) -> ServiceOrder:
        self._reject_system_fields(data)
        target_type = self._normalize_target_type(data.get("target_type", ""))
        problem_type = self._get_active_problem_type(data.get("problem_type_id"))
        self._ensure_problem_type_matches_target(problem_type.scope, target_type)
        target = self._resolve_target(target_type, data)

        return ServiceOrder(
            ticket=ticket,
            technician=technician,
            problem_type=problem_type,
            target_type=target_type,
            maintenance_type=self._normalize_maintenance_type(data.get("maintenance_type", "")),
            status=ServiceOrderStatus.ABERTA,
            origin=ServiceOrderOrigin.MANUAL,
            required_behavior=problem_type.behavior,
            classification_rules=snapshot_rules(problem_type),
            diagnosis=self._normalize_optional_text(data.get("diagnosis", "")),
            performed_service=self._normalize_optional_text(data.get("performed_service", "")),
            notes=self._normalize_optional_text(data.get("notes", "")),
            laboratory=target["laboratory"],
            workstation=target["workstation"],
            computer_case=target["computer_case"],
            monitor=target["monitor"],
        )

    def _target_from_ticket(self, ticket: Ticket) -> tuple[ServiceOrderTargetType, dict[str, int]]:
        if ticket.scope == TicketScope.MONITOR and ticket.monitor_id:
            return ServiceOrderTargetType.MONITOR, {"monitor_id": ticket.monitor_id}
        if ticket.scope == TicketScope.COMPUTER_CASE and ticket.computer_case_id:
            return ServiceOrderTargetType.COMPUTER_CASE, {"computer_case_id": ticket.computer_case_id}
        if ticket.scope == TicketScope.WORKSTATION and ticket.workstation_id:
            return ServiceOrderTargetType.WORKSTATION, {"workstation_id": ticket.workstation_id}
        if ticket.laboratory_id:
            return ServiceOrderTargetType.LABORATORY, {"laboratory_id": ticket.laboratory_id}

        raise ValueError("Ticket has no valid target for a service order.")

    def _resolve_target(self, target_type: ServiceOrderTargetType, data: Mapping[str, object]) -> dict[str, object]:
        target = {"laboratory": None, "workstation": None, "computer_case": None, "monitor": None}
        if target_type == ServiceOrderTargetType.LABORATORY:
            target["laboratory"] = self._get_laboratory(data.get("laboratory_id"))
        elif target_type == ServiceOrderTargetType.WORKSTATION:
            target["workstation"] = self._get_workstation(data.get("workstation_id"))
            target["laboratory"] = target["workstation"].laboratory
        elif target_type == ServiceOrderTargetType.COMPUTER_CASE:
            target["computer_case"] = self._get_computer_case(data.get("computer_case_id"))
        elif target_type == ServiceOrderTargetType.MONITOR:
            target["monitor"] = self._get_monitor(data.get("monitor_id"))

        return target

    def _add_ticket_history(
        self,
        ticket: Ticket,
        description: str,
        user: Usuario,
        previous_status: TicketStatus | None,
        new_status: TicketStatus,
    ) -> None:
        db.session.add(
            TicketHistory(
                ticket=ticket,
                event_type=TicketHistoryEvent.STATUS_CHANGED,
                previous_status=previous_status,
                new_status=new_status,
                description=description,
                created_by_user=user,
            )
        )

    def _get_active_problem_type(self, value: object):
        problem_type = self.problem_type_repository.find_current_by_id(self._required_int(value, "Problem type is required."))
        if problem_type is None:
            raise ValueError("Problem type not found.")
        if not problem_type.active:
            raise ValueError("Inactive problem types cannot be used in service orders.")

        validate_rules(problem_type.scope, problem_type.behavior, problem_type.allowed_actions)
        return problem_type

    def _ensure_problem_type_matches_target(
        self,
        problem_scope: ProblemScope,
        target_type: ServiceOrderTargetType,
    ) -> None:
        expected_scope = self.PROBLEM_SCOPE_BY_TARGET[target_type]
        if problem_scope != expected_scope:
            raise ValueError("Problem type scope is incompatible with the service order target.")

    def _get_laboratory(self, value: object):
        laboratory = self.laboratory_repository.find_by_id(self._required_int(value, "Laboratory is required."))
        if laboratory is None:
            raise ValueError("Laboratory not found.")

        return laboratory

    def _get_workstation(self, value: object):
        workstation = self.workstation_repository.find_by_id(self._required_int(value, "Workstation is required."))
        if workstation is None:
            raise ValueError("Workstation not found.")

        return workstation

    def _get_computer_case(self, value: object):
        computer_case = self.computer_case_repository.find_by_id(
            self._required_int(value, "Computer case is required.")
        )
        if computer_case is None:
            raise ValueError("Computer case not found.")

        return AssetDisposalService().lock_eligible('COMPUTER_CASE', computer_case.id)

    def _get_monitor(self, value: object):
        monitor = self.monitor_repository.find_by_id(self._required_int(value, "Monitor is required."))
        if monitor is None:
            raise ValueError("Monitor not found.")

        return AssetDisposalService().lock_eligible('MONITOR', monitor.id)

    @staticmethod
    def _ensure_technician(user: Usuario) -> Usuario:
        try:
            return require_actor(user, (PerfilUsuario.TECNICO,))
        except PermissionError:
            raise PermissionError('Only active technicians can manage service orders.') from None

    @staticmethod
    def _normalize_target_type(value: object) -> ServiceOrderTargetType:
        try:
            return value if isinstance(value, ServiceOrderTargetType) else ServiceOrderTargetType(str(value).strip().upper())
        except ValueError as exc:
            raise ValueError("Invalid service order target type.") from exc

    @staticmethod
    def _normalize_status(value: object) -> ServiceOrderStatus:
        try:
            return value if isinstance(value, ServiceOrderStatus) else ServiceOrderStatus(str(value).strip().upper())
        except ValueError as exc:
            raise ValueError("Invalid service order status.") from exc

    @staticmethod
    def _normalize_maintenance_type(value: object) -> MaintenanceType:
        try:
            return value if isinstance(value, MaintenanceType) else MaintenanceType(str(value).strip().upper())
        except ValueError as exc:
            raise ValueError("Invalid maintenance type.") from exc

    @staticmethod
    def _normalize_required_text(value: object, message: str) -> str:
        normalized = str(value).strip() if value is not None else ""
        if not normalized:
            raise ValueError(message)

        return normalized

    @staticmethod
    def _normalize_optional_text(value: object) -> str | None:
        normalized = str(value or "").strip()
        return normalized or None

    @staticmethod
    def _required_int(value: object, message: str) -> int:
        normalized = str(value or "").strip()
        if not normalized:
            raise ValueError(message)

        try:
            return int(normalized)
        except ValueError as exc:
            raise ValueError("Invalid identifier.") from exc

    @staticmethod
    def _append_note(current_note: str | None, new_note: str) -> str:
        if not current_note:
            return new_note

        return f"{current_note}\n{new_note}"
