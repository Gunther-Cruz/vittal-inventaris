from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError

from app.domain.models.access_request import AccessRequest
from app.extensions import db


def is_email_uniqueness_conflict(error: IntegrityError, table: str, index: str) -> bool:
    """Identify only the expected unique-index conflict without exposing data."""
    original = error.orig
    if getattr(original, "pgcode", None) == "23505":
        return getattr(getattr(original, "diag", None), "constraint_name", None) == index
    return (
        getattr(original, "sqlite_errorname", None) == "SQLITE_CONSTRAINT_UNIQUE"
        and str(original) == f"UNIQUE constraint failed: {table}.email"
    )


# ACESSO AO BANCO: pedidos de acesso de novos usuários.
class AccessRequestRepository:
    def has_pending(self, email: str) -> bool:
        return db.session.execute(select(AccessRequest.id).filter_by(
            email=email, status="PENDING",
        )).scalar_one_or_none() is not None

    def count_pending(self) -> int:
        return db.session.scalar(
            select(func.count()).select_from(AccessRequest).filter_by(status="PENDING"),
        )

    def list_requests(self, status: str | None) -> list[AccessRequest]:
        query = select(AccessRequest).order_by(AccessRequest.requested_at.desc(), AccessRequest.id.desc())
        if status is not None:
            query = query.filter_by(status=status)
        return list(db.session.scalars(query))

    # Trava o pedido para que dois coordenadores não decidam ao mesmo tempo.
    def lock(self, request_id: int) -> AccessRequest | None:
        return db.session.get(AccessRequest, request_id, with_for_update=True, populate_existing=True)

    def save(self, access_request: AccessRequest) -> None:
        db.session.add(access_request)
        db.session.commit()

    # Grava a decisão só se o pedido ainda estiver pendente.
    def record_decision(self, request_id: int, coordinator_id: int, decided_at, user=None) -> bool:
        if user is not None:
            # The existing unique index also covers an administrator creating
            # the same account through the original provision path.
            db.session.add(user)
            db.session.flush()
        result = db.session.execute(update(AccessRequest).where(
            AccessRequest.id == request_id, AccessRequest.status == "PENDING",
        ).values(
            status="APPROVED" if user is not None else "REFUSED",
            decided_by_id=coordinator_id, decided_at=decided_at,
            approved_user_id=user.id if user is not None else None,
            password_hash=None,
        ).execution_options(synchronize_session=False))
        if result.rowcount != 1:
            return False
        db.session.commit()
        return True
