"""Registration persistence; lock ordering and a single service-owned commit."""
from sqlalchemy import func, select
from app.domain.models import Collection, ComputerCase, RegistrationRequest
from app.domain.enums import CollectionProcessingStatus
from app.extensions import db


class RegistrationRepository:
    def find_collection(self, identity):
        return db.session.get(Collection,identity)

    def find_request(self, identity):
        return db.session.get(RegistrationRequest,identity)

    def lock_tag(self, tag):
        # A stable database-side key also serializes creation before a case row
        # exists. Hash collisions only serialize otherwise independent tags.
        db.session.execute(select(func.pg_advisory_xact_lock(func.hashtextextended('vittal:registration:'+tag,0))))

    def lock_case(self, tag):
        return db.session.scalar(select(ComputerCase).where(ComputerCase.asset_tag==tag)
            .order_by(ComputerCase.id).with_for_update().execution_options(populate_existing=True))

    def lock_collections(self, tag):
        return list(db.session.scalars(select(Collection).where(Collection.asset_tag==tag,Collection.is_valid.is_(True))
            .order_by(Collection.id).with_for_update().execution_options(populate_existing=True)))

    def lock_requests(self, tag):
        return list(db.session.scalars(select(RegistrationRequest).where(RegistrationRequest.asset_tag==tag)
            .order_by(RegistrationRequest.id).with_for_update().execution_options(populate_existing=True)))

    def collection_ids(self,tag):
        return list(db.session.scalars(select(Collection.id).where(Collection.asset_tag==tag,Collection.is_valid.is_(True))
            .order_by(Collection.id)))

    def serial_exists(self, serial):
        return serial is not None and db.session.scalar(select(ComputerCase.id).where(ComputerCase.serial_number==serial)) is not None

    def add(self, value):
        db.session.add(value)

    def flush(self):
        db.session.flush()

    def list_requests(self):
        return list(db.session.scalars(select(RegistrationRequest).order_by(
            RegistrationRequest.created_at.desc(),RegistrationRequest.id.desc()).limit(100)))

    def list_unrouted(self):
        return list(db.session.scalars(select(Collection).where(Collection.is_valid.is_(True),
            Collection.processing_status==CollectionProcessingStatus.RECEIVED,
            Collection.registration_request_id.is_(None),Collection.computer_case_id.is_(None))
            .order_by(Collection.received_at,Collection.id).limit(100)))

    def list_waits(self, request_id):
        return list(db.session.scalars(select(Collection).where(Collection.registration_request_id==request_id)
            .order_by(Collection.collected_at,Collection.received_at,Collection.id)))
