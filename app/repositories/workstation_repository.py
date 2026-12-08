from sqlalchemy import select, update
from sqlalchemy.orm import joinedload

from app.domain.models import ComputerCaseAllocation, MonitorAllocation, Workstation
from app.extensions import db


# ACESSO AO BANCO: estações de trabalho.
class WorkstationRepository:
    """Database access for fixed workstation positions."""

    def find_by_id(self, workstation_id: int) -> Workstation | None:
        return db.session.get(Workstation, workstation_id)

    # Trava a estação para alocar, retirar ou arquivar.
    def lock_for_allocation(self, workstation_id: int) -> Workstation | None:
        return db.session.scalar(select(Workstation).where(Workstation.id == workstation_id)
            .with_for_update().execution_options(populate_existing=True))

    # Trava compartilhada: chamados juntos, mas o arquivamento espera.
    def lock_for_share(self, workstation_id: int) -> Workstation | None:
        """Let tickets coexist while an archiving waits for them to finish."""
        return db.session.scalar(select(Workstation).where(Workstation.id == workstation_id)
            .with_for_update(read=True).execution_options(populate_existing=True))

    # Busca pelo código dentro do laboratório.
    def find_by_code_in_laboratory(self, laboratory_id: int, code: str) -> Workstation | None:
        return Workstation.query.filter_by(
            laboratory_id=laboratory_id,
            code=code.strip().upper(),
        ).first()

    def list_by_laboratory(
        self, laboratory_id: int, *, include_bindings: bool = False,
    ) -> list[Workstation]:
        query = Workstation.query.filter_by(laboratory_id=laboratory_id)
        if include_bindings:
            query = query.options(joinedload(Workstation.current_computer_case), joinedload(Workstation.current_monitor))
        return list(query.order_by(Workstation.code.asc()).all())

    # Estações ativas do laboratório.
    def list_active_by_laboratory(self, laboratory_id: int) -> list[Workstation]:
        return list(
            Workstation.query.filter_by(laboratory_id=laboratory_id, active=True)
            .order_by(Workstation.code.asc())
            .all()
        )

    def save(self, workstation: Workstation) -> Workstation:
        db.session.add(workstation)
        return self.commit(workstation)

    # Esvazia o gabinete da estação só se ele ainda estiver lá e a alocação já foi fechada.
    def clear_computer_case_if_current(self, workstation_id: int, computer_case_id: int,
                                      allocation_id: int) -> bool:
        """Clear the expected slot only after this transaction claimed its history."""
        closed_allocation = select(ComputerCaseAllocation.id).where(
            ComputerCaseAllocation.id == allocation_id,
            ComputerCaseAllocation.workstation_id == workstation_id,
            ComputerCaseAllocation.computer_case_id == computer_case_id,
            ComputerCaseAllocation.end_at.is_not(None),
        ).exists()
        result = db.session.execute(
            update(Workstation).where(
                Workstation.id == workstation_id,
                Workstation.current_computer_case_id == computer_case_id,
                closed_allocation,
            ).values(current_computer_case_id=None).execution_options(synchronize_session=False)
        )
        return result.rowcount == 1

    # Esvazia o monitor da estação só se ele ainda estiver lá e a alocação já foi fechada.
    def clear_monitor_if_current(self, workstation_id: int, monitor_id: int, allocation_id: int) -> bool:
        """Use the same conditional protocol for the independent monitor slot."""
        closed_allocation = select(MonitorAllocation.id).where(
            MonitorAllocation.id == allocation_id,
            MonitorAllocation.workstation_id == workstation_id,
            MonitorAllocation.monitor_id == monitor_id,
            MonitorAllocation.end_at.is_not(None),
        ).exists()
        result = db.session.execute(
            update(Workstation).where(
                Workstation.id == workstation_id,
                Workstation.current_monitor_id == monitor_id,
                closed_allocation,
            ).values(current_monitor_id=None).execution_options(synchronize_session=False)
        )
        return result.rowcount == 1

    def commit(self, workstation: Workstation | None = None):
        try:
            db.session.commit()
        except Exception:
            db.session.rollback()
            raise

        return workstation
