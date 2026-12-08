"""Receipt persistence only; the receiver owns its single confirmation/rollback."""
from sqlalchemy import Text, bindparam, cast, select
from sqlalchemy.dialects.postgresql import insert, JSONB
from app.domain.models import Collection, CollectionAttempt
from app.extensions import db


# ACESSO AO BANCO: coletas recebidas e tentativas de envio.
class CollectionRepository:
    # Grava a coleta só se o id dela ainda não existe (o banco decide quem chegou primeiro); devolve None se já existia.
    def reserve_first(self, values, report_json=None):
        # PostgreSQL UNIQUE arbitrates simultaneous receipts. ON CONFLICT waits
        # for the other transaction; it never overwrites its report/projections.
        values = dict(values)
        values['report'] = cast(bindparam('accepted_report_json', report_json, type_=Text), JSONB) if report_json is not None else None
        statement = insert(Collection).values({getattr(Collection, key): value for key, value in values.items()})
        return db.session.execute(statement.on_conflict_do_nothing(constraint='uq_coleta_external_id')
            .returning(Collection.id)).scalar_one_or_none()

    # Busca a coleta pelo id gerado pelo coletor.
    def find_by_external_id(self, identity):
        return db.session.scalar(select(Collection).where(Collection.external_collection_id == identity)
            .execution_options(populate_existing=True))

    def find_by_id(self, identity):
        return db.session.get(Collection, identity, populate_existing=True)

    # Registra uma tentativa de envio.
    def add_attempt(self, attempt):
        db.session.add(attempt)

    def flush(self):
        db.session.flush()

    # Texto do JSON original da coleta.
    def report_text(self, identity):
        # Keep exact decimal digits for readers; do not rewrite JSONB through
        # the driver's default float decoder when returning an accepted report.
        return db.session.scalar(select(cast(Collection.report, Text)).where(Collection.id == identity))

    def list_receipts(self):
        return list(db.session.scalars(select(Collection).order_by(Collection.received_at.desc(), Collection.id.desc())
            .limit(100).execution_options(populate_existing=True)))

    def list_attempts(self, collection_id=None):
        statement = select(CollectionAttempt)
        if collection_id is not None: statement = statement.where(CollectionAttempt.collection_id == collection_id)
        return list(db.session.scalars(statement.order_by(CollectionAttempt.received_at.desc(), CollectionAttempt.id.desc()).limit(100)))
