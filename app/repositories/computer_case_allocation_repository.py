from sqlalchemy import select, update
from sqlalchemy.engine import RowMapping

from app.domain.models import ComputerCaseAllocation, Laboratory, Workstation
from app.extensions import db
from app.transactions import rollback_preserving_error


# ACESSO AO BANCO: histórico de alocações do gabinete nas estações.
class ComputerCaseAllocationRepository:
    """Database access for computer case allocation history."""

    # Alocação aberta do gabinete, se houver.
    def find_active_by_computer_case(self, computer_case_id: int) -> ComputerCaseAllocation | None:
        return ComputerCaseAllocation.query.filter_by(
            computer_case_id=computer_case_id,
            end_at=None,
        ).first()

    # Alocação aberta da estação, se houver.
    def find_active_by_workstation(self, workstation_id: int) -> ComputerCaseAllocation | None:
        return ComputerCaseAllocation.query.filter_by(
            workstation_id=workstation_id,
            end_at=None,
        ).first()

    # Estação e laboratório atuais de cada gabinete.
    def list_active_locations(self, computer_case_ids: list[int]) -> dict[int, RowMapping]:
        if not computer_case_ids:
            return {}
        statement = (
            select(
                ComputerCaseAllocation.computer_case_id,
                Laboratory.name.label("laboratory_name"),
                Workstation.code.label("workstation_code"),
            )
            .select_from(ComputerCaseAllocation)
            .join(Workstation, Workstation.id == ComputerCaseAllocation.workstation_id)
            .join(Laboratory, Laboratory.id == Workstation.laboratory_id)
            .where(
                ComputerCaseAllocation.computer_case_id.in_(computer_case_ids),
                ComputerCaseAllocation.end_at.is_(None),
            )
        )
        return {row.computer_case_id: row for row in db.session.execute(statement).mappings()}

    # Ids dos gabinetes com alocação aberta.
    def list_active_computer_case_ids(self) -> set[int]:
        rows = (
            db.session.query(ComputerCaseAllocation.computer_case_id)
            .filter(ComputerCaseAllocation.end_at.is_(None))
            .all()
        )
        return {computer_case_id for (computer_case_id,) in rows}

    # Histórico de estações por onde o gabinete passou.
    def list_by_computer_case(self, computer_case_id: int) -> list[ComputerCaseAllocation]:
        return list(
            ComputerCaseAllocation.query.filter_by(computer_case_id=computer_case_id)
            .order_by(ComputerCaseAllocation.start_at.desc())
            .all()
        )

    # Histórico de gabinetes que passaram pela estação.
    def list_by_workstation(self, workstation_id: int) -> list[ComputerCaseAllocation]:
        return list(
            ComputerCaseAllocation.query.filter_by(workstation_id=workstation_id)
            .order_by(ComputerCaseAllocation.start_at.desc())
            .all()
        )

    def save(self, allocation: ComputerCaseAllocation) -> ComputerCaseAllocation:
        db.session.add(allocation)
        return self.commit(allocation)

    # FECHA A ALOCAÇÃO só se ela ainda estiver aberta e for a mesma lida na tela; devolve False se outra operação mudou antes.
    def close_if_open(self, allocation_id: int, computer_case_id: int, workstation_id: int,
                      *, end_at, withdrawal_technician_id: int, withdrawal_reason: str,
                      withdrawal_notes: str | None) -> bool:
        """Claim this exact open allocation, never a later allocation of the asset.

        The database rechecks the predicate after a concurrent UPDATE finishes.
        No commit here: a failed binding/status condition must undo this close.
        """
        result = db.session.execute(
            update(ComputerCaseAllocation).where(
                ComputerCaseAllocation.id == allocation_id,
                ComputerCaseAllocation.computer_case_id == computer_case_id,
                ComputerCaseAllocation.workstation_id == workstation_id,
                ComputerCaseAllocation.end_at.is_(None),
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
    def commit_unassignment(self, allocation: ComputerCaseAllocation) -> ComputerCaseAllocation:
        # The admitted service uses only conditional SQL, with a clean identity
        # map. Expire its read snapshots explicitly, even if expire_on_commit is
        # disabled, so stale relationships cannot be reused after this commit.
        db.session.expire_all()
        return self.commit(allocation)

    def commit(self, allocation: ComputerCaseAllocation | None = None):
        try:
            db.session.commit()
        except Exception as error:
            rollback_preserving_error(db.session(), error)
            raise

        return allocation
