from sqlalchemy import update

from app.domain.models import MonitorAllocation
from app.extensions import db
from app.transactions import rollback_preserving_error


# ACESSO AO BANCO: histórico de alocações do monitor nas estações.
class MonitorAllocationRepository:
    """Database access for monitor allocation history."""

    # Alocação aberta do monitor, se houver.
    def find_active_by_monitor(self, monitor_id: int) -> MonitorAllocation | None:
        return MonitorAllocation.query.filter_by(
            monitor_id=monitor_id,
            end_at=None,
        ).first()

    # Alocação aberta da estação, se houver.
    def find_active_by_workstation(self, workstation_id: int) -> MonitorAllocation | None:
        return MonitorAllocation.query.filter_by(
            workstation_id=workstation_id,
            end_at=None,
        ).first()

    # Ids dos monitores com alocação aberta.
    def list_active_monitor_ids(self) -> set[int]:
        rows = (
            db.session.query(MonitorAllocation.monitor_id)
            .filter(MonitorAllocation.end_at.is_(None))
            .all()
        )
        return {monitor_id for (monitor_id,) in rows}

    # Histórico de estações por onde o monitor passou.
    def list_by_monitor(self, monitor_id: int) -> list[MonitorAllocation]:
        return list(
            MonitorAllocation.query.filter_by(monitor_id=monitor_id)
            .order_by(MonitorAllocation.start_at.desc())
            .all()
        )

    # Histórico de monitores que passaram pela estação.
    def list_by_workstation(self, workstation_id: int) -> list[MonitorAllocation]:
        return list(
            MonitorAllocation.query.filter_by(workstation_id=workstation_id)
            .order_by(MonitorAllocation.start_at.desc())
            .all()
        )

    def save(self, allocation: MonitorAllocation) -> MonitorAllocation:
        db.session.add(allocation)
        return self.commit(allocation)

    # FECHA A ALOCAÇÃO só se ela ainda estiver aberta e for a mesma lida na tela.
    def close_if_open(self, allocation_id: int, monitor_id: int, workstation_id: int,
                      *, end_at, withdrawal_technician_id: int, withdrawal_reason: str,
                      withdrawal_notes: str | None) -> bool:
        """Close only the expected allocation if its identity is still open."""
        result = db.session.execute(
            update(MonitorAllocation).where(
                MonitorAllocation.id == allocation_id,
                MonitorAllocation.monitor_id == monitor_id,
                MonitorAllocation.workstation_id == workstation_id,
                MonitorAllocation.end_at.is_(None),
            ).values(
                end_at=end_at,
                withdrawal_technician_id=withdrawal_technician_id,
                withdrawal_reason=withdrawal_reason,
                withdrawal_notes=withdrawal_notes,
            )
            .execution_options(synchronize_session=False)
        )
        return result.rowcount == 1

    # Confirma a retirada no banco.
    def commit_unassignment(self, allocation: MonitorAllocation) -> MonitorAllocation:
        # These conditional statements deliberately do not synchronize stale
        # ORM snapshots. Admission excluded pending caller mutations; expire the
        # clean snapshots before commit, including their loaded relationships.
        db.session.expire_all()
        return self.commit(allocation)

    def commit(self, allocation: MonitorAllocation | None = None):
        try:
            db.session.commit()
        except Exception as error:
            rollback_preserving_error(db.session(), error)
            raise

        return allocation
