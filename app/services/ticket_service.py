from __future__ import annotations

import secrets
import string
from collections.abc import Mapping
from datetime import datetime, timezone
from flask import current_app
from sqlalchemy import inspect

from app.domain.field_limits import REQUESTER_NAME_MAX
from app.domain.institutional_email import normalize_email
from app.domain.enums import PerfilUsuario, TicketHistoryEvent, TicketScope, TicketStatus
from app.domain.models import ComputerCase, Laboratory, Monitor, Ticket, TicketHistory, Usuario, Workstation
from app.extensions import db
from app.repositories.computer_case_repository import ComputerCaseRepository
from app.repositories.laboratory_repository import LaboratoryRepository
from app.repositories.monitor_repository import MonitorRepository
from app.repositories.ticket_history_repository import TicketHistoryRepository
from app.repositories.ticket_repository import TicketRepository
from app.repositories.workstation_repository import WorkstationRepository
from app.repositories.usuario_repository import UsuarioRepository
from app.services.asset_disposal_service import AssetDisposalService
from app.services.service_authorization import require_actor
from app.transactions import atomic_service_operation

PROTOCOL_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


# Casos de uso do chamado: abrir, consultar, atribuir, resolver e mudar status.
class TicketService:
    """Use cases for help requests, preserving simple public opening and audit history."""

    FUTURE_STATUS_NOTE = (
        "Future OS flow must become the normal path for technical ticket status evolution."
    )

    # Monta o serviço com os repositórios (os testes podem trocar por versões falsas).
    def __init__(
        self,
        ticket_repository: TicketRepository | None = None,
        history_repository: TicketHistoryRepository | None = None,
        laboratory_repository: LaboratoryRepository | None = None,
        workstation_repository: WorkstationRepository | None = None,
        computer_case_repository: ComputerCaseRepository | None = None,
        monitor_repository: MonitorRepository | None = None,
    ) -> None:
        self.ticket_repository = ticket_repository or TicketRepository()
        self.history_repository = history_repository or TicketHistoryRepository()
        self.laboratory_repository = laboratory_repository or LaboratoryRepository()
        self.workstation_repository = workstation_repository or WorkstationRepository()
        self.computer_case_repository = computer_case_repository or ComputerCaseRepository()
        self.monitor_repository = monitor_repository or MonitorRepository()

    # -------------------------------------------------------------------------
    # Opening and lookup
    # -------------------------------------------------------------------------

    # Abre um chamado pelo mapa público, sem usuário logado.
    def open_public_ticket(self, data: Mapping[str, object]) -> Ticket:
        """Opens a ticket from the public flow without requiring a persisted user."""
        return self._open_ticket(data, created_by_user=None)

    # Abre um chamado de usuário logado, preenchendo nome e e-mail com os dados dele.
    def open_authenticated_ticket(self, data: Mapping[str, object], user: Usuario) -> Ticket:
        """Opens a ticket while keeping a snapshot of the authenticated requester's data."""
        enriched_data = dict(data)
        enriched_data.setdefault("requester_name", user.nome)
        enriched_data.setdefault("requester_email", user.email)
        return self._open_ticket(enriched_data, created_by_user=user)

    # Busca o chamado pelo protocolo (ex.: VIT-26-AB2CD); dá erro se não existir.
    def get_ticket_by_protocol(self, protocol: str) -> Ticket:
        ticket = self.ticket_repository.find_by_protocol(protocol)
        if ticket is None:
            raise LookupError("Ticket not found.")

        return ticket

    # Busca o chamado pelo id; dá erro se não existir.
    def get_ticket(self, ticket_id: int) -> Ticket:
        ticket = self.ticket_repository.find_by_id(ticket_id)
        if ticket is None:
            raise LookupError("Ticket not found.")

        return ticket

    # Lista os chamados, filtrando por status e escopo quando informados.
    def list_tickets(self, filters: Mapping[str, object] | None = None) -> list[Ticket]:
        normalized_filters: dict[str, object] = {}
        filters = filters or {}

        status = str(filters.get("status", "")).strip()
        if status:
            normalized_filters["status"] = self._normalize_status(status)

        scope = str(filters.get("scope", "")).strip()
        if scope:
            normalized_filters["scope"] = self._normalize_scope(scope)

        return self.ticket_repository.list_all(normalized_filters)

    # Lista os eventos do histórico do chamado.
    def list_ticket_history(self, ticket: Ticket) -> list[TicketHistory]:
        return self.history_repository.list_by_ticket(ticket.id)

    # -------------------------------------------------------------------------
    # Internal lifecycle
    # -------------------------------------------------------------------------

    # Resolve o chamado: só técnico ativo, exige a solução e grava o evento no histórico.
    @atomic_service_operation
    def resolve_ticket(self, ticket: Ticket, technician: Usuario, solution: object) -> Ticket:
        """Resolve the reported problem independently of related service orders.

        P1 B admission runs before refresh/locking. Ticket and event share the
        existing repository commit; an admitted failure rolls both back.
        """
        # Confere, relendo do banco, que quem está resolvendo é um técnico ativo.
        actor_state = inspect(technician, raiseerr=False)
        if not isinstance(technician, Usuario) or actor_state is None or actor_state.identity is None:
            raise PermissionError("Only active persisted technicians can resolve tickets.")
        actor = UsuarioRepository().find_current_by_id(actor_state.identity[0])
        if actor is None or not actor.ativo or actor.perfil != PerfilUsuario.TECNICO:
            raise PermissionError("Only active persisted technicians can resolve tickets.")
        # A solução é obrigatória (texto não vazio).
        if solution is None or not isinstance(solution, str) or not solution.strip():
            raise ValueError("Solution is required.")
        solution_text = solution.strip()
        # Trava a linha do chamado para que duas operações não mexam nele ao mesmo tempo.
        ticket = self.ticket_repository.lock_for_resolution(ticket.id)
        if ticket is None:
            raise ValueError("Ticket no longer exists.")
        # Chamado já resolvido ou cancelado não pode ser resolvido de novo.
        if ticket.status in self._final_statuses():
            raise ValueError("Closed or canceled tickets cannot be resolved.")
        # Marca como resolvido, guarda a data de encerramento e registra no histórico.
        previous_status = ticket.status
        resolved_at = datetime.now(timezone.utc)
        ticket.status = TicketStatus.RESOLVIDO
        ticket.closed_at = resolved_at
        self._add_history(ticket, TicketHistoryEvent.RESOLVED, solution_text, created_by_user=actor,
                          previous_status=previous_status, new_status=TicketStatus.RESOLVIDO, created_at=resolved_at)
        return self.ticket_repository.commit(ticket)

    # Atribui o chamado a um técnico e muda o status para "em atendimento".
    @atomic_service_operation
    def assign_ticket(self, ticket: Ticket, technician: Usuario) -> Ticket:
        """Assigns a ticket to a technician; full technical evolution will be handled by OS later."""
        technician = require_actor(technician, (PerfilUsuario.TECNICO,))
        # Cooperate with explicit resolution and replace stale identity-map
        # state before checking terminal status or adding an assignment event.
        ticket = self.ticket_repository.lock_for_resolution(ticket.id)
        if ticket is None:
            raise ValueError("Ticket no longer exists.")
        # Chamado encerrado (resolvido ou cancelado) não pode ser atribuído.
        if ticket.status in (TicketStatus.RESOLVIDO, TicketStatus.CANCELADO):
            raise ValueError("Closed or canceled tickets cannot be assigned.")

        previous_status = ticket.status
        ticket.assigned_to_user = technician
        ticket.status = TicketStatus.EM_ATENDIMENTO
        self._add_history(
            ticket,
            TicketHistoryEvent.ASSIGNED,
            "Ticket assigned to technician.",
            created_by_user=technician,
            previous_status=previous_status,
            new_status=ticket.status,
        )
        return self.ticket_repository.commit(ticket)

    # O coordenador muda o status do chamado manualmente; o motivo é obrigatório.
    @atomic_service_operation
    def change_status_by_coordinator(
        self,
        ticket: Ticket,
        status: object,
        coordinator: Usuario,
        reason: object,
    ) -> Ticket:
        """Allows exceptional administrative status changes until the OS flow exists.

        Shares the ticket row lock with assume/resolve, so a coordinator change
        and a technician operation are serialized and each one evaluates the
        status committed by the other, never a stale snapshot.
        """
        coordinator = require_actor(coordinator, (PerfilUsuario.COORDENADOR,))
        new_status = self._normalize_status(status)
        reason_text = self._normalize_required_text(reason, "Reason is required.")
        ticket = self.ticket_repository.lock_for_resolution(ticket.id)
        if ticket is None:
            raise ValueError("Ticket no longer exists.")
        # Não aceita "mudar" para o status que o chamado já tem.
        if new_status == ticket.status:
            raise ValueError("Ticket already has this status.")

        previous_status = ticket.status
        ticket.status = new_status
        # Status final (resolvido/cancelado) grava a data de encerramento; outro status limpa a data.
        ticket.closed_at = datetime.now(timezone.utc) if new_status in self._final_statuses() else None
        self._add_history(
            ticket,
            self._event_for_status(new_status),
            reason_text,
            created_by_user=coordinator,
            previous_status=previous_status,
            new_status=new_status,
        )
        return self.ticket_repository.commit(ticket)

    # Atalho: o coordenador encerra o chamado como resolvido.
    def close_ticket_by_coordinator(self, ticket: Ticket, coordinator: Usuario, reason: object) -> Ticket:
        return self.change_status_by_coordinator(ticket, TicketStatus.RESOLVIDO, coordinator, reason)

    # Atalho: o coordenador cancela o chamado.
    def cancel_ticket_by_coordinator(self, ticket: Ticket, coordinator: Usuario, reason: object) -> Ticket:
        return self.change_status_by_coordinator(ticket, TicketStatus.CANCELADO, coordinator, reason)

    # -------------------------------------------------------------------------
    # Builders and validation
    # -------------------------------------------------------------------------

    # Cria o chamado: valida escopo, local, nome, e-mail e descrição, gera o protocolo e grava o evento "aberto".
    @atomic_service_operation
    def _open_ticket(self, data: Mapping[str, object], created_by_user: Usuario | None) -> Ticket:
        scope = self._normalize_scope(data.get("scope", ""))
        context = self._resolve_context(scope, data)
        ticket = Ticket(
            protocol=self._generate_unique_protocol(),
            scope=scope,
            status=TicketStatus.ABERTO,
            requester_name=self._normalize_required_text(
                data.get("requester_name", ""),
                "Requester name is required.",
                limit=REQUESTER_NAME_MAX,
                limit_message="Requester name is too long.",
            ),
            requester_email=self._normalize_institutional_email(data.get("requester_email", "")),
            description=self._normalize_required_text(
                data.get("description", ""), "Description is required.",
                invalid_message="Description has invalid characters.",
            ),
            laboratory=context["laboratory"],
            workstation=context["workstation"],
            computer_case=context["computer_case"],
            monitor=context["monitor"],
            created_by_user=created_by_user,
        )
        self._add_history(
            ticket,
            TicketHistoryEvent.OPENED,
            "Ticket opened.",
            created_by_user=created_by_user,
            previous_status=None,
            new_status=TicketStatus.ABERTO,
        )
        db.session.add(ticket)
        return self.ticket_repository.commit(ticket)

    # Descobre laboratório, estação e ativo do chamado conforme o escopo e confere se eles combinam.
    def _resolve_context(self, scope: TicketScope, data: Mapping[str, object]) -> dict[str, object]:
        # Resolve only the selected scope. A workstation supplies its own
        # laboratory, and irrelevant asset inputs must not create references.
        laboratory = None
        workstation = None
        computer_case = None
        monitor = None
        if scope != TicketScope.LABORATORY:
            workstation = self._find_workstation(data.get("workstation_id"))
            # The map fixes laboratory and workstation together; a laboratory
            # that disagrees with the workstation's own is a stale or forged
            # context and must not silently pick one of them.
            submitted_laboratory = self._optional_int(data.get("laboratory_id"))
            if (workstation is not None and submitted_laboratory is not None
                    and submitted_laboratory != workstation.laboratory_id):
                raise ValueError("Workstation does not belong to the selected laboratory.")

        # Escopo laboratório: basta o laboratório existir.
        if scope == TicketScope.LABORATORY:
            laboratory = self._find_laboratory(data.get("laboratory_id"))
            if laboratory is None:
                raise ValueError("Laboratory is required for laboratory tickets.")
        # Escopo estação: a estação é obrigatória e o laboratório vem dela.
        elif scope == TicketScope.WORKSTATION:
            if workstation is None:
                raise ValueError("Workstation is required for workstation tickets.")
            # Shared row lock: a confirmed archiving happens-before this read
            # (we then see it); an archiving that starts later waits for us.
            workstation = self.workstation_repository.lock_for_share(workstation.id)
            if workstation is None:
                raise ValueError("Workstation is required for workstation tickets.")
            laboratory = workstation.laboratory
        # Escopo gabinete: o gabinete precisa estar instalado agora nessa estação e não pode estar baixado.
        elif scope == TicketScope.COMPUTER_CASE:
            computer_case = self._find_computer_case(data.get("computer_case_id"))
            if workstation is None or computer_case is None:
                raise ValueError("Workstation and computer case are required for computer case tickets.")
            computer_case = AssetDisposalService().lock_eligible('COMPUTER_CASE', computer_case.id)
            workstation = self.workstation_repository.lock_for_allocation(workstation.id)
            if workstation is None or workstation.current_computer_case_id != computer_case.id:
                raise ValueError("Computer case is not currently assigned to this workstation.")
            laboratory = workstation.laboratory
        # Escopo monitor: a mesma regra, o monitor precisa estar nessa estação agora.
        elif scope == TicketScope.MONITOR:
            monitor = self._find_monitor(data.get("monitor_id"))
            if workstation is None or monitor is None:
                raise ValueError("Workstation and monitor are required for monitor tickets.")
            monitor = AssetDisposalService().lock_eligible('MONITOR', monitor.id)
            workstation = self.workstation_repository.lock_for_allocation(workstation.id)
            if workstation is None or workstation.current_monitor_id != monitor.id:
                raise ValueError("Monitor is not currently assigned to this workstation.")
            laboratory = workstation.laboratory

        # Lock order is asset -> workstation -> laboratory, like allocation.
        # The shared lock refreshes the row, so a deactivation that was already
        # confirmed is seen here and one that starts later waits for this commit.
        if laboratory is not None:
            laboratory = self.laboratory_repository.lock_for_share(laboratory.id)
            if laboratory is None:
                raise ValueError("Laboratory is required for laboratory tickets.")
        # Laboratório ou estação desativados não recebem chamados.
        if laboratory is not None and not laboratory.active:
            raise ValueError("Inactive laboratories cannot receive public tickets.")
        if workstation is not None and not workstation.active:
            raise ValueError("Inactive workstations cannot receive public tickets.")

        return {
            "laboratory": laboratory,
            "workstation": workstation,
            "computer_case": computer_case,
            "monitor": monitor,
        }

    # Grava um evento no histórico do chamado, na mesma transação do chamado.
    def _add_history(
        self,
        ticket: Ticket,
        event_type: TicketHistoryEvent,
        description: str,
        created_by_user: Usuario | None = None,
        previous_status: TicketStatus | None = None,
        new_status: TicketStatus | None = None,
        created_at: datetime | None = None,
    ) -> None:
        # History is added to the same session so ticket and audit event commit atomically.
        history = TicketHistory(
                ticket=ticket,
                event_type=event_type,
                previous_status=previous_status,
                new_status=new_status,
                description=description,
                created_by_user=created_by_user,
            )
        if created_at is not None:
            history.created_at = created_at
        db.session.add(history)

    # Gera um protocolo único no formato VIT-AA-XXXXX (tenta até 20 vezes).
    def _generate_unique_protocol(self) -> str:
        year = datetime.now(timezone.utc).strftime("%y")
        for _ in range(20):
            suffix = "".join(secrets.choice(PROTOCOL_ALPHABET) for _ in range(5))
            protocol = f"VIT-{year}-{suffix}"
            if self.ticket_repository.find_by_protocol(protocol) is None:
                return protocol

        raise RuntimeError("Unable to generate a unique ticket protocol.")

    # Busca o laboratório pelo id informado (None se vier vazio).
    def _find_laboratory(self, value: object) -> Laboratory | None:
        identifier = self._optional_int(value)
        return self.laboratory_repository.find_by_id(identifier) if identifier is not None else None

    # Busca a estação pelo id informado (None se vier vazio).
    def _find_workstation(self, value: object) -> Workstation | None:
        identifier = self._optional_int(value)
        return self.workstation_repository.find_by_id(identifier) if identifier is not None else None

    # Busca o gabinete pelo id informado (None se vier vazio).
    def _find_computer_case(self, value: object) -> ComputerCase | None:
        identifier = self._optional_int(value)
        return self.computer_case_repository.find_by_id(identifier) if identifier is not None else None

    # Busca o monitor pelo id informado (None se vier vazio).
    def _find_monitor(self, value: object) -> Monitor | None:
        identifier = self._optional_int(value)
        return self.monitor_repository.find_by_id(identifier) if identifier is not None else None

    # Limpa o texto e recusa vazio, caracteres que o banco não aceita ou texto acima do limite.
    @staticmethod
    def _normalize_required_text(
        value: object, message: str, *, limit: int | None = None,
        limit_message: str | None = None, invalid_message: str | None = None,
    ) -> str:
        normalized = str(value).strip()
        if not normalized:
            raise ValueError(message)
        # NUL and lone surrogates cannot be stored by PostgreSQL; refuse them here.
        if "\x00" in normalized or any(0xD800 <= ord(char) <= 0xDFFF for char in normalized):
            raise ValueError(invalid_message or message)
        if limit is not None and len(normalized) > limit:
            raise ValueError(limit_message or message)

        return normalized

    # Valida o e-mail institucional (só os domínios permitidos na configuração).
    @staticmethod
    def _normalize_institutional_email(value: object) -> str:
        return normalize_email(value, current_app.config["PUBLIC_TICKET_EMAIL_DOMAINS"])

    # Converte o texto recebido no escopo do chamado (LABORATORY, WORKSTATION, ...).
    @staticmethod
    def _normalize_scope(value: object) -> TicketScope:
        try:
            return value if isinstance(value, TicketScope) else TicketScope(str(value).strip().upper())
        except ValueError as exc:
            raise ValueError("Invalid ticket scope.") from exc

    # Converte o texto recebido no status do chamado.
    @staticmethod
    def _normalize_status(value: object) -> TicketStatus:
        try:
            return value if isinstance(value, TicketStatus) else TicketStatus(str(value).strip().upper())
        except ValueError as exc:
            raise ValueError("Invalid ticket status.") from exc

    # Converte o id recebido em número; vazio vira None.
    @staticmethod
    def _optional_int(value: object) -> int | None:
        normalized = str(value or "").strip()
        if not normalized:
            return None

        try:
            return int(normalized)
        except ValueError as exc:
            raise ValueError("Invalid identifier.") from exc

    # Confere se o usuário é coordenador ativo.
    @staticmethod
    def _ensure_coordinator(user: Usuario) -> None:
        if not user or not user.ativo or user.perfil != PerfilUsuario.COORDENADOR:
            raise PermissionError("Only coordinators can change ticket status manually.")

    # Status que encerram o chamado: resolvido e cancelado.
    @staticmethod
    def _final_statuses() -> tuple[TicketStatus, TicketStatus]:
        return (TicketStatus.RESOLVIDO, TicketStatus.CANCELADO)

    # Escolhe o tipo de evento do histórico para o novo status.
    @staticmethod
    def _event_for_status(status: TicketStatus) -> TicketHistoryEvent:
        if status == TicketStatus.RESOLVIDO:
            return TicketHistoryEvent.CLOSED
        if status == TicketStatus.CANCELADO:
            return TicketHistoryEvent.CANCELED

        return TicketHistoryEvent.STATUS_CHANGED
