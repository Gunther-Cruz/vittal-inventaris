from __future__ import annotations

from collections.abc import Mapping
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
from app.domain.models import ServiceOrder, Ticket, TicketHistory, Usuario
from app.extensions import db
from app.repositories.computer_case_repository import ComputerCaseRepository
from app.repositories.laboratory_repository import LaboratoryRepository
from app.repositories.monitor_repository import MonitorRepository
from app.repositories.problem_type_repository import ProblemTypeRepository
from app.repositories.service_order_repository import ServiceOrderRepository
from app.repositories.ticket_repository import TicketRepository
from app.repositories.workstation_repository import WorkstationRepository
from app.transactions import atomic_service_operation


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

    def create_for_ticket(self, ticket: Ticket, technician: Usuario, data: Mapping[str, object]) -> ServiceOrder:
        """Creates an OS from an existing ticket and moves the ticket into technical handling."""
        self._ensure_technician(technician)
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

    def create_standalone(self, technician: Usuario, data: Mapping[str, object]) -> ServiceOrder:
        """Creates a standalone technical OS, useful for preventive or planned work."""
        self._ensure_technician(technician)
        service_order = self._build_service_order(technician=technician, data=data, ticket=None)
        return self.service_order_repository.save(service_order)

    def update_service_order(self, service_order: ServiceOrder, data: Mapping[str, object]) -> ServiceOrder:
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
        if service_order.status in (ServiceOrderStatus.FINALIZADA, ServiceOrderStatus.CANCELADA):
            raise ValueError("Service order already has a final status.")

        diagnosis = self._normalize_required_text(data.get("diagnosis", ""), "Diagnosis is required.")
        performed_service = self._normalize_required_text(
            data.get("performed_service", ""),
            "Performed service is required.",
        )
        notes = self._normalize_optional_text(data.get("notes", service_order.notes or ""))
        service_order.diagnosis = diagnosis
        service_order.performed_service = performed_service
        service_order.notes = notes
        service_order.status = ServiceOrderStatus.FINALIZADA
        service_order.closed_at = datetime.now(timezone.utc)
        self._resolve_ticket_if_possible(service_order, user)
        return self.service_order_repository.commit(service_order)

    @atomic_service_operation
    def cancel_service_order(self, service_order: ServiceOrder, user: Usuario, reason: object) -> ServiceOrder:
        self._ensure_technician(user)
        if service_order.status in (ServiceOrderStatus.FINALIZADA, ServiceOrderStatus.CANCELADA):
            raise ValueError("Service order already has a final status.")

        notes = self._append_note(
            service_order.notes,
            self._normalize_required_text(reason, "Reason is required."),
        )
        service_order.status = ServiceOrderStatus.CANCELADA
        service_order.closed_at = datetime.now(timezone.utc)
        service_order.notes = notes
        self._reopen_ticket_if_no_active_os(service_order, user)
        return self.service_order_repository.commit(service_order)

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

    def _build_service_order(
        self,
        technician: Usuario,
        data: Mapping[str, object],
        ticket: Ticket | None,
    ) -> ServiceOrder:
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

    def _resolve_ticket_if_possible(self, service_order: ServiceOrder, user: Usuario) -> None:
        ticket = service_order.ticket
        if ticket is None:
            return
        if self.service_order_repository.list_active_by_ticket(ticket.id):
            return

        previous_status = ticket.status
        ticket.status = TicketStatus.RESOLVIDO
        ticket.closed_at = datetime.now(timezone.utc)
        self._add_ticket_history(
            ticket,
            "Ticket resolved after service order completion.",
            user,
            previous_status,
            ticket.status,
        )

    def _reopen_ticket_if_no_active_os(self, service_order: ServiceOrder, user: Usuario) -> None:
        ticket = service_order.ticket
        if ticket is None:
            return
        if self.service_order_repository.list_active_by_ticket(ticket.id):
            return

        previous_status = ticket.status
        ticket.status = TicketStatus.ABERTO
        ticket.closed_at = None
        self._add_ticket_history(
            ticket,
            "Ticket reopened because its service order was canceled.",
            user,
            previous_status,
            ticket.status,
        )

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
        problem_type = self.problem_type_repository.find_by_id(self._required_int(value, "Problem type is required."))
        if problem_type is None:
            raise ValueError("Problem type not found.")
        if not problem_type.active:
            raise ValueError("Inactive problem types cannot be used in service orders.")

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

        return computer_case

    def _get_monitor(self, value: object):
        monitor = self.monitor_repository.find_by_id(self._required_int(value, "Monitor is required."))
        if monitor is None:
            raise ValueError("Monitor not found.")

        return monitor

    @staticmethod
    def _ensure_technician(user: Usuario) -> None:
        if not user or not user.ativo or user.perfil != PerfilUsuario.TECNICO:
            raise PermissionError("Only active technicians can manage service orders.")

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
        normalized = str(value).strip()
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
