from sqlalchemy import select, update

from app.domain.enums import OperationalStatus
from app.domain.models import Monitor, MonitorAllocation, Workstation
from app.extensions import db
from app.transactions import rollback_preserving_error


# ACESSO AO BANCO: monitores.
class MonitorRepository:
    """Database access for physical monitors."""

    def find_by_id(self, monitor_id: int) -> Monitor | None:
        return db.session.get(Monitor, monitor_id)

    # Busca pelo número de patrimônio.
    def find_by_asset_tag(self, asset_tag: str) -> Monitor | None:
        return Monitor.query.filter_by(asset_tag=asset_tag.strip().upper()).first()

    # Busca pelo número de série.
    def find_by_serial_number(self, serial_number: str | None) -> Monitor | None:
        normalized = str(serial_number or "").strip().upper()
        if not normalized:
            return None

        return Monitor.query.filter_by(serial_number=normalized).first()

    def list_all(self) -> list[Monitor]:
        return list(Monitor.query.order_by(Monitor.asset_tag.asc()).all())

    def save(self, monitor: Monitor) -> Monitor:
        db.session.add(monitor)
        return self.commit(monitor)

    # Muda o status só se o monitor estava "em funcionamento" e já não tem estação nem alocação aberta.
    def set_unassigned_status_if_operating(self, monitor_id: int, status: OperationalStatus) -> bool:
        """Reject stale status updates when the monitor remains allocated."""
        has_open_history = select(MonitorAllocation.id).where(
            MonitorAllocation.monitor_id == monitor_id,
            MonitorAllocation.end_at.is_(None),
        ).exists()
        has_binding = select(Workstation.id).where(Workstation.current_monitor_id == monitor_id).exists()
        result = db.session.execute(
            update(Monitor).where(
                Monitor.id == monitor_id,
                Monitor.operational_status == OperationalStatus.EM_FUNCIONAMENTO,
                ~has_open_history, ~has_binding,
            ).values(operational_status=status).execution_options(synchronize_session=False)
        )
        return result.rowcount == 1

    def commit(self, monitor: Monitor | None = None):
        try:
            db.session.commit()
        except Exception as error:
            rollback_preserving_error(db.session(), error)
            raise

        return monitor
