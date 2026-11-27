from sqlalchemy import text

from app.domain.field_limits import EMAIL_MAX, USER_NAME_MAX
from app.extensions import db


class AccessRequest(db.Model):
    """A standalone request; only approval creates a login account."""

    __tablename__ = "access_request"
    __table_args__ = (
        db.Index("uq_access_request_pending_email", "email", unique=True,
                 postgresql_where=text("status = 'PENDING'"), sqlite_where=text("status = 'PENDING'")),
        db.CheckConstraint("requested_role IN ('PROFESSOR', 'TECNICO')", name="ck_access_request_role"),
        db.CheckConstraint(
            "(status = 'PENDING' AND password_hash IS NOT NULL AND verification_digest IS NOT NULL "
            "AND decided_by_id IS NULL "
            "AND decided_at IS NULL AND approved_user_id IS NULL) OR "
            "(status IN ('APPROVED', 'REFUSED') AND password_hash IS NULL AND verification_digest IS NULL "
            "AND decided_by_id IS NOT NULL "
            "AND decided_at IS NOT NULL AND ((status = 'APPROVED' AND approved_user_id IS NOT NULL) OR "
            "(status = 'REFUSED' AND approved_user_id IS NULL)))",
            name="ck_access_request_decision",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(USER_NAME_MAX), nullable=False)
    email = db.Column(db.String(EMAIL_MAX), nullable=False)
    requested_role = db.Column(db.String(20), nullable=False)
    password_hash = db.Column(db.String(255))
    verification_digest = db.Column(db.String(64))
    status = db.Column(db.String(10), nullable=False)
    requested_at = db.Column(db.DateTime(timezone=True), nullable=False)
    decided_at = db.Column(db.DateTime(timezone=True))
    decided_by_id = db.Column(db.Integer, db.ForeignKey("usuario.id"))
    approved_user_id = db.Column(db.Integer, db.ForeignKey("usuario.id"))
    decided_by = db.relationship("Usuario", foreign_keys=[decided_by_id])
