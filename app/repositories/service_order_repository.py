from app.domain.enums import ServiceOrderStatus
from app.domain.models import ServiceOrder, ServiceOrderAttendance, ServiceOrderClassificationChange
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from app.extensions import db
from app.transactions import rollback_preserving_error


# ACESSO AO BANCO: ordens de serviço.
class ServiceOrderRepository:
    """Database access for service orders."""

    def find_by_id(self, service_order_id: int) -> ServiceOrder | None:
        return db.session.get(ServiceOrder, service_order_id)

    # Trava a OS para classificar ou mudar.
    def lock_for_classification(self, identity):
        return db.session.execute(select(ServiceOrder).where(ServiceOrder.id == identity).with_for_update()
            .execution_options(populate_existing=True)).scalar_one_or_none()

    # Atendimentos da OS.
    def list_attendances(self, identity):
        # Validation must use persisted actions, not an older identity-map copy.
        return list(db.session.scalars(select(ServiceOrderAttendance).where(ServiceOrderAttendance.service_order_id == identity)
            .execution_options(populate_existing=True)))

    # Grava uma reclassificação no histórico.
    def add_classification(self, event):
        # The enclosing service owns the existing OS repository commit.
        db.session.add(event)

    def list_classifications(self, identity):
        return list(db.session.scalars(select(ServiceOrderClassificationChange)
            .where(ServiceOrderClassificationChange.service_order_id == identity)
            .order_by(ServiceOrderClassificationChange.changed_at, ServiceOrderClassificationChange.id)))

    # Lista com filtros.
    def list_all(self, filters: dict | None = None) -> list[ServiceOrder]:
        # The list screen shows ticket, technician and target per row; loading those
        # relations in bulk replaces one query per row and relation (was N+1).
        query = ServiceOrder.query.options(
            selectinload(ServiceOrder.ticket), selectinload(ServiceOrder.technician),
            selectinload(ServiceOrder.laboratory), selectinload(ServiceOrder.workstation),
            selectinload(ServiceOrder.computer_case), selectinload(ServiceOrder.monitor),
        ).order_by(ServiceOrder.opened_at.desc(), ServiceOrder.id.desc())
        filters = filters or {}

        status = filters.get("status")
        if status is not None:
            query = query.filter_by(status=status)

        ticket_id = filters.get("ticket_id")
        if ticket_id is not None:
            query = query.filter_by(ticket_id=ticket_id)

        technician_id = filters.get("technician_id")
        if technician_id is not None:
            query = query.filter_by(technician_id=technician_id)

        return list(query.all())

    # OS de um chamado.
    def list_by_ticket(self, ticket_id: int) -> list[ServiceOrder]:
        return self.list_all({"ticket_id": ticket_id})

    # OS ainda abertas de um chamado.
    def list_active_by_ticket(self, ticket_id: int) -> list[ServiceOrder]:
        return list(
            ServiceOrder.query.filter(
                ServiceOrder.ticket_id == ticket_id,
                ServiceOrder.status.in_(
                    [
                        ServiceOrderStatus.ABERTA,
                        ServiceOrderStatus.EM_EXECUCAO,
                        ServiceOrderStatus.AGUARDANDO_MANUTENCAO,
                    ]
                ),
            )
            .order_by(ServiceOrder.opened_at.desc(), ServiceOrder.id.desc())
            .all()
        )

    def save(self, service_order: ServiceOrder) -> ServiceOrder:
        db.session.add(service_order)
        return self.commit(service_order)

    def commit(self, service_order: ServiceOrder | None = None):
        try:
            db.session.commit()
        except Exception as error:
            rollback_preserving_error(db.session(), error)
            raise

        return service_order
