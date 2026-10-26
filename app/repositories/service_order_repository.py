from app.domain.enums import ServiceOrderStatus
from app.domain.models import ServiceOrder
from app.extensions import db
from app.transactions import rollback_preserving_error


class ServiceOrderRepository:
    """Database access for service orders."""

    def find_by_id(self, service_order_id: int) -> ServiceOrder | None:
        return db.session.get(ServiceOrder, service_order_id)

    def list_all(self, filters: dict | None = None) -> list[ServiceOrder]:
        query = ServiceOrder.query.order_by(ServiceOrder.opened_at.desc(), ServiceOrder.id.desc())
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

    def list_by_ticket(self, ticket_id: int) -> list[ServiceOrder]:
        return self.list_all({"ticket_id": ticket_id})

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
