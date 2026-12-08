from sqlalchemy import select, update

from app.domain.enums import OperationalStatus
from app.domain.models import ComputerCase, ComputerCaseAllocation, Workstation
from app.extensions import db
from app.transactions import rollback_preserving_error


# ACESSO AO BANCO: gabinetes.
class ComputerCaseRepository:
    """Database access for physical computer cases."""

    def find_by_id(self, computer_case_id: int) -> ComputerCase | None:
        return db.session.get(ComputerCase, computer_case_id)

    # Trava o gabinete para edição.
    def lock_for_update(self, computer_case_id: int) -> ComputerCase | None:
        """Lock the case before deciding which inventory fields may be written.

        The service admits only clean/read-only caller state. Refresh that
        snapshot under the case-first protocol; keep the lock until its normal
        repository commit or the atomic guard's rollback.
        """
        statement = select(ComputerCase).where(
            ComputerCase.id == computer_case_id,
        ).with_for_update().execution_options(populate_existing=True)
        with db.session.no_autoflush:
            return db.session.execute(statement).scalar_one_or_none()

    # Busca pelo número de patrimônio.
    def find_by_asset_tag(self, asset_tag: str) -> ComputerCase | None:
        return ComputerCase.query.filter_by(asset_tag=asset_tag.strip().upper()).first()

    # Busca pelo número de série.
    def find_by_serial_number(self, serial_number: str | None) -> ComputerCase | None:
        normalized = str(serial_number or "").strip().upper()
        if not normalized:
            return None

        return ComputerCase.query.filter_by(serial_number=normalized).first()

    def list_all(self) -> list[ComputerCase]:
        return list(ComputerCase.query.order_by(ComputerCase.asset_tag.asc()).all())

    def save(self, computer_case: ComputerCase) -> ComputerCase:
        db.session.add(computer_case)
        return self.commit(computer_case)

    # Muda o status só se o gabinete estava "em funcionamento" e já não tem estação nem alocação aberta; devolve False se não bateu.
    def set_unassigned_status_if_operating(self, computer_case_id: int, status: OperationalStatus) -> bool:
        """Change status only after the case has no current or open allocation."""
        has_open_history = select(ComputerCaseAllocation.id).where(
            ComputerCaseAllocation.computer_case_id == computer_case_id,
            ComputerCaseAllocation.end_at.is_(None),
        ).exists()
        has_binding = select(Workstation.id).where(Workstation.current_computer_case_id == computer_case_id).exists()
        result = db.session.execute(
            update(ComputerCase).where(
                ComputerCase.id == computer_case_id,
                ComputerCase.operational_status == OperationalStatus.EM_FUNCIONAMENTO,
                ~has_open_history, ~has_binding,
            ).values(operational_status=status).execution_options(synchronize_session=False)
        )
        return result.rowcount == 1

    def commit(self, computer_case: ComputerCase | None = None):
        try:
            db.session.commit()
        except Exception as error:
            rollback_preserving_error(db.session(), error)
            raise

        return computer_case
