from sqlalchemy import select

from app.domain.models import Laboratory
from app.extensions import db
from app.transactions import rollback_preserving_error


# ACESSO AO BANCO: laboratórios.
class LaboratoryRepository:
    """Database access for institutional laboratories."""

    def find_by_id(self, laboratory_id: int) -> Laboratory | None:
        return db.session.get(Laboratory, laboratory_id)

    # Trava o laboratório para mudar o status (espera as alocações em andamento).
    def lock_for_update(self, laboratory_id: int) -> Laboratory | None:
        """Serialize status changes against allocations, refreshing the identity."""
        return db.session.scalar(select(Laboratory).where(Laboratory.id == laboratory_id)
            .with_for_update().execution_options(populate_existing=True))

    # Trava compartilhada: várias alocações juntas, mas a desativação espera.
    def lock_for_share(self, laboratory_id: int) -> Laboratory | None:
        """Let allocations coexist while a deactivation waits for them to finish."""
        return db.session.scalar(select(Laboratory).where(Laboratory.id == laboratory_id)
            .with_for_update(read=True).execution_options(populate_existing=True))

    # Busca pelo código.
    def find_by_code(self, code: str) -> Laboratory | None:
        return Laboratory.query.filter_by(code=code.strip().upper()).first()

    def list_all(self) -> list[Laboratory]:
        return list(Laboratory.query.order_by(Laboratory.code.asc()).all())

    # Laboratórios ativos.
    def list_active(self) -> list[Laboratory]:
        return list(
            Laboratory.query.filter_by(active=True)
            .order_by(Laboratory.code.asc())
            .all()
        )

    def save(self, laboratory: Laboratory) -> Laboratory:
        db.session.add(laboratory)
        return self.commit(laboratory)

    def commit(self, laboratory: Laboratory | None = None):
        try:
            db.session.commit()
        except Exception as error:
            rollback_preserving_error(db.session(), error)
            raise

        return laboratory
