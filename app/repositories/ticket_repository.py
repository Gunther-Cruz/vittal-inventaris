from app.domain.enums import TicketScope, TicketStatus
from app.domain.models import Ticket, Workstation
from app.extensions import db
from sqlalchemy import or_, select
from sqlalchemy.orm import selectinload


# ACESSO AO BANCO: chamados.
class TicketRepository:
    """Database access for help requests without business decisions."""

    def find_by_id(self, ticket_id: int) -> Ticket | None:
        return db.session.get(Ticket, ticket_id)

    # Trava o chamado para que duas pessoas não mudem o status ao mesmo tempo.
    def lock_for_resolution(self, ticket_id: int) -> Ticket | None:
        # Cooperating ticket writers share this row lock through their commit
        # or rollback. populate_existing replaces stale identity-map state
        # before any writer validates status; P1 B admission precedes this call.
        statement = select(Ticket).where(Ticket.id == ticket_id).with_for_update().execution_options(populate_existing=True)
        return db.session.execute(statement).scalar_one_or_none()

    # Busca pelo protocolo.
    def find_by_protocol(self, protocol: str) -> Ticket | None:
        return Ticket.query.filter_by(protocol=protocol.strip().upper()).first()

    # Lista com filtros.
    def list_all(self, filters: dict | None = None) -> list[Ticket]:
        # Bulk-load what the list shows per row instead of one query per row and relation.
        query = Ticket.query.options(
            selectinload(Ticket.assigned_to_user), selectinload(Ticket.laboratory),
            selectinload(Ticket.workstation), selectinload(Ticket.computer_case), selectinload(Ticket.monitor),
        ).order_by(Ticket.created_at.desc())
        filters = filters or {}

        status = filters.get("status")
        if isinstance(status, TicketStatus):
            query = query.filter_by(status=status)

        scope = filters.get("scope")
        if isinstance(scope, TicketScope):
            query = query.filter_by(scope=scope)

        assigned_to_user_id = filters.get("assigned_to_user_id")
        if assigned_to_user_id:
            query = query.filter_by(assigned_to_user_id=assigned_to_user_id)

        return list(query.all())

    # Ids das estações com chamado aberto.
    def list_workstation_ids_with_open_problems(self, laboratory_id: int) -> set[int]:
        open_tickets = select(Ticket.id).where(
            Ticket.status.in_((TicketStatus.ABERTO, TicketStatus.EM_ATENDIMENTO)),
        )
        station_report = open_tickets.where(
            Ticket.scope == TicketScope.WORKSTATION,
            Ticket.workstation_id == Workstation.id,
        ).exists()
        # The cabinet's current binding determines where its report appears.
        case_report = open_tickets.where(
            Ticket.scope == TicketScope.COMPUTER_CASE,
            Ticket.computer_case_id == Workstation.current_computer_case_id,
        ).exists()
        statement = select(Workstation.id).where(
            Workstation.laboratory_id == laboratory_id,
            or_(station_report, case_report),
        )
        with db.session.no_autoflush:
            return set(db.session.scalars(statement))

    def save(self, ticket: Ticket) -> Ticket:
        db.session.add(ticket)
        return self.commit(ticket)

    def commit(self, ticket: Ticket | None = None):
        try:
            db.session.commit()
        except Exception:
            db.session.rollback()
            raise

        return ticket
