"""Registration persistence; lock ordering and a single service-owned commit."""
from sqlalchemy import func, select
from app.domain.models import Collection, CollectionAttempt, ComputerCase, RegistrationRequest
from app.domain.enums import CollectionAttemptResult, CollectionProcessingStatus, RegistrationStatus
from app.extensions import db


# ACESSO AO BANCO: solicitações de cadastro inicial.
class RegistrationRepository:
    def find_collection(self, identity):
        return db.session.get(Collection,identity)

    def find_request(self, identity):
        return db.session.get(RegistrationRequest,identity)

    # Trava pelo PATRIMÔNIO, mesmo antes de o gabinete existir: dois cadastros do mesmo patrimônio não andam juntos.
    def lock_tag(self, tag):
        # A stable database-side key also serializes creation before a case row
        # exists. Hash collisions only serialize otherwise independent tags.
        db.session.execute(select(func.pg_advisory_xact_lock(func.hashtextextended('vittal:registration:'+tag,0))))

    # Trava o gabinete com o patrimônio.
    def lock_case(self, tag):
        return db.session.scalar(select(ComputerCase).where(ComputerCase.asset_tag==tag)
            .order_by(ComputerCase.id).with_for_update().execution_options(populate_existing=True))

    # Trava as coletas válidas do patrimônio.
    def lock_collections(self, tag):
        return list(db.session.scalars(select(Collection).where(Collection.asset_tag==tag,Collection.is_valid.is_(True))
            .order_by(Collection.id).with_for_update().execution_options(populate_existing=True)))

    # Trava as solicitações do patrimônio.
    def lock_requests(self, tag):
        return list(db.session.scalars(select(RegistrationRequest).where(RegistrationRequest.asset_tag==tag)
            .order_by(RegistrationRequest.id).with_for_update().execution_options(populate_existing=True)))

    def collection_ids(self,tag):
        return list(db.session.scalars(select(Collection.id).where(Collection.asset_tag==tag,Collection.is_valid.is_(True))
            .order_by(Collection.id)))

    # Diz se o número de série já existe.
    def serial_exists(self, serial):
        return serial is not None and db.session.scalar(select(ComputerCase.id).where(ComputerCase.serial_number==serial)) is not None

    def add(self, value):
        db.session.add(value)

    def flush(self):
        db.session.flush()

    # Lista as solicitações.
    def list_requests(self):
        """Every request still awaiting a decision, plus the 100 most recent decided ones.

        A pending request needs action, so it never falls off the list however
        many newer requests exist; decided ones are history and stay limited.
        """
        order=(RegistrationRequest.created_at.desc(),RegistrationRequest.id.desc())
        pending=list(db.session.scalars(select(RegistrationRequest)
            .where(RegistrationRequest.status==RegistrationStatus.PENDING).order_by(*order)))
        decided=list(db.session.scalars(select(RegistrationRequest)
            .where(RegistrationRequest.status!=RegistrationStatus.PENDING).order_by(*order).limit(100)))
        return sorted(pending+decided,key=lambda row:(row.created_at,row.id),reverse=True)

    # Coletas ainda não encaminhadas, em páginas.
    def list_unrouted(self,page=1):
        """Receipts awaiting routing, oldest first, 100 per page; fetches one extra row to flag a next page."""
        rows=list(db.session.scalars(select(Collection).where(Collection.is_valid.is_(True),
            Collection.processing_status==CollectionProcessingStatus.RECEIVED,
            Collection.registration_request_id.is_(None),Collection.computer_case_id.is_(None))
            .order_by(Collection.received_at,Collection.id).offset((page-1)*100).limit(101)))
        return rows[:100],len(rows)>100

    def last_failures(self, collection_ids):
        """Latest stored processing-failure diagnostic per collection, as {id: [messages]}."""
        if not collection_ids: return {}
        rows=db.session.scalars(select(CollectionAttempt).where(
            CollectionAttempt.collection_id.in_(collection_ids),
            CollectionAttempt.result==CollectionAttemptResult.PROCESSING_FAILURE)
            .order_by(CollectionAttempt.received_at.desc(),CollectionAttempt.id.desc()))
        found={}
        for row in rows:
            if row.collection_id in found: continue
            found[row.collection_id]=[item.get('mensagem') or item.get('codigo') or 'Falha sem detalhe.'
                for item in (row.errors or []) if isinstance(item,dict)] or ['Falha sem detalhe.']
        return found

    # Coletas esperando o cadastro desta solicitação.
    def list_waits(self, request_id):
        return list(db.session.scalars(select(Collection).where(Collection.registration_request_id==request_id)
            .order_by(Collection.collected_at,Collection.received_at,Collection.id)))
