"""Read confirmed configuration versions without persisting caller work."""
from sqlalchemy import Numeric, and_, case, cast, column, func, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.engine import RowMapping

from app.domain.models import (
    CaseConfiguration, Collection, ComputerCase, ServiceOrderAttendance, ServiceOrderEvidence, Usuario,
)
from app.domain.enums import CollectionReviewStatus
from app.domain.collection_processing import CONFIGURATION_FIELDS
from app.domain.ram import project_memory_modules
from app.extensions import db
from app.repositories.asset_disposal_repository import AssetDisposalRepository


# ACESSO AO BANCO: versões da configuração do gabinete e fila de revisões.
class CaseConfigurationRepository:
    """Only confirmed rows are queried; collection proposals are never a source."""

    REVIEW_FIELDS = ('id', 'computer_case_id', 'external_collection_id', 'collected_at', 'received_at',
        'processing_status', 'is_valid', 'reference_configuration_id', 'controlled_proposal', 'different_components',
        'review_status', 'review_created_at', 'reviewed_relevant_collection_id', 'review_checked_by_id',
        'review_checked_at', 'review_decided_by_id', 'review_decided_at', 'review_reason', 'resulting_configuration_id',
        'review_superseded_at', 'observation_adjustments_on_decision', 'association_context', 'automatic_application')
    CONFIGURATION_FIELDS = ('id', 'computer_case_id', 'version_number', 'source_collection_id', 'confirmed_by_id',
        'confirmed_at', 'cpu_anchor_collection_id', 'motherboard_anchor_collection_id',
        *(field for field in CONFIGURATION_FIELDS if field != 'memory_modules'))

    @staticmethod
    def _snapshot(model, fields, identity):
        # Column projections do not reuse dirty identity-map objects; queries
        # suppress autoflush even when an unrelated caller has pending work.
        with db.session.no_autoflush:
            row = db.session.execute(select(*(getattr(model, field).label(field) for field in fields))
                .where(model.id == identity)).mappings().one_or_none()
            return dict(row) if row is not None else None

    def review_snapshot(self, identity):
        return self._snapshot(Collection, self.REVIEW_FIELDS, identity)

    def configuration_snapshot(self, identity):
        with db.session.no_autoflush:
            row = db.session.execute(self._configuration_snapshot_statement().where(
                CaseConfiguration.id == identity)).mappings().one_or_none()
            return self._with_memory_modules(row) if row is not None else None

    @classmethod
    def _configuration_snapshot_statement(cls):
        return select(
            *(getattr(CaseConfiguration, field).label(field) for field in cls.CONFIGURATION_FIELDS),
            CaseConfiguration.reported_memory_modules.label("reported_memory_modules"),
        )

    @staticmethod
    def _with_memory_modules(row):
        snapshot = dict(row)
        snapshot["memory_modules"] = project_memory_modules(snapshot.pop("reported_memory_modules"))
        return snapshot

    def case_snapshot(self, identity):
        return self._snapshot(ComputerCase, ('id', 'asset_tag', 'latest_eligible_collection_id',
            'latest_relevant_collection_id', 'cpu_details_collection_id', 'motherboard_details_collection_id'), identity)

    def observation_snapshot(self, identity):
        return self._snapshot(Collection, ('id', 'computer_case_id', 'collected_at', 'cpu_cores', 'cpu_threads',
            'cpu_architecture', 'motherboard_total_memory_slots'), identity)

    def actor_snapshot(self, identity):
        return self._snapshot(Usuario, ('id', 'perfil', 'ativo'), identity)

    def configuration(self, identity):
        return db.session.get(CaseConfiguration, identity, populate_existing=True)

    # Versões da configuração do gabinete.
    def versions(self, case_id):
        return list(db.session.scalars(select(CaseConfiguration).where(CaseConfiguration.computer_case_id == case_id)
            .order_by(CaseConfiguration.version_number).execution_options(populate_existing=True)))

    def version_snapshots(self, case_id):
        with db.session.no_autoflush:
            return [self._with_memory_modules(row) for row in db.session.execute(
                self._configuration_snapshot_statement().where(CaseConfiguration.computer_case_id == case_id)
                .order_by(CaseConfiguration.version_number.desc())).mappings()]

    # Fila de revisões, com filtro de estado e gabinete.
    def review_queue(self, page, state=None, case_id=None):
        status = CollectionReviewStatus(state) if state else CollectionReviewStatus.PENDING
        statement = select(Collection.id).where(Collection.review_status == status)
        if status == CollectionReviewStatus.PENDING:
            statement = statement.where(~AssetDisposalRepository.collection_target_disposed())
        if case_id is not None:
            statement = statement.where(Collection.computer_case_id == case_id)
        with db.session.no_autoflush:
            identities = list(db.session.scalars(statement.order_by(Collection.review_created_at, Collection.id)
                .offset((page - 1) * 30).limit(31)))
            return [self.review_snapshot(identity) for identity in identities]

    def decisions(self, case_id):
        with db.session.no_autoflush:
            identities = list(db.session.scalars(select(Collection.id).where(Collection.computer_case_id == case_id,
                Collection.review_status.is_not(None)).order_by(Collection.review_created_at.desc(), Collection.id.desc())))
            return [self.review_snapshot(identity) for identity in identities]

    def evidence_snapshots(self, identity):
        fields = ('id', 'attendance_id', 'collection_id', 'compared_configuration_id', 'comparison_version',
            'related_components', 'detected_components', 'linked_at')
        statement = (
            select(
                *(getattr(ServiceOrderEvidence, field).label(field) for field in fields),
                ServiceOrderAttendance.service_order_id.label('service_order_id'),
            )
            .select_from(ServiceOrderEvidence)
            .join(ServiceOrderEvidence.attendance)
            .where(ServiceOrderEvidence.collection_id == identity)
        )
        with db.session.no_autoflush:
            return [dict(row) for row in db.session.execute(statement).mappings()]

    @staticmethod
    def add(configuration):
        db.session.add(configuration)

    @staticmethod
    def flush():
        db.session.flush()

    @staticmethod
    def commit():
        db.session.commit()

    # Diz se o gabinete já tem alguma versão confirmada.
    def exists_for_computer_case(self, computer_case_id: int) -> bool:
        statement = select(
            select(CaseConfiguration.id)
            .where(CaseConfiguration.computer_case_id == computer_case_id)
            .exists()
        )
        with db.session.no_autoflush:
            return db.session.execute(statement).scalar_one()

    @staticmethod
    def _confirmation_statement():
        return select(
            CaseConfiguration.id.label("configuration_id"),
            CaseConfiguration.version_number.label("version_number"),
            CaseConfiguration.confirmed_at.label("confirmed_at"),
            Usuario.nome.label("confirmed_by_name"),
            Collection.origin.label("source_origin"),
            Collection.collected_at.label("source_collected_at"),
        ).select_from(CaseConfiguration).join(
            Usuario, Usuario.id == CaseConfiguration.confirmed_by_id,
        ).join(Collection, Collection.id == CaseConfiguration.source_collection_id)

    # VERSÃO ATUAL da configuração do gabinete (a de maior número).
    def find_current_by_computer_case(self, computer_case_id: int) -> dict | None:
        # Projections avoid returning a dirty identity-map object as confirmed
        # state. no_autoflush also prevents a read from flushing pending work.
        statement = self._confirmation_statement().add_columns(
            CaseConfiguration.cpu_manufacturer.label("cpu_manufacturer"),
            CaseConfiguration.cpu_model.label("cpu_model"),
            CaseConfiguration.motherboard_manufacturer.label("motherboard_manufacturer"),
            CaseConfiguration.motherboard_model.label("motherboard_model"),
            CaseConfiguration.bios_manufacturer.label("bios_manufacturer"),
            CaseConfiguration.bios_version.label("bios_version"),
            CaseConfiguration.bios_date.label("bios_date"),
            CaseConfiguration.os_identifier.label("os_identifier"),
            CaseConfiguration.os_version.label("os_version"),
            CaseConfiguration.reported_memory_modules.label("reported_memory_modules"),
            CaseConfiguration.storage_devices.label("storage_devices"),
            ComputerCase.ram_manufacturer.label("ram_manufacturer"),
            ComputerCase.ram_total_capacity_bytes.label("memory_bytes"),
            ComputerCase.ram_frequency_hz.label("ram_frequency_hz"),
        ).join(ComputerCase, ComputerCase.id == CaseConfiguration.computer_case_id).where(
            CaseConfiguration.computer_case_id == computer_case_id,
        ).order_by(
            CaseConfiguration.version_number.desc(), CaseConfiguration.id.desc(),
        ).limit(1)
        with db.session.no_autoflush:
            row = db.session.execute(statement).mappings().one_or_none()
            return self._with_memory_modules(row) if row is not None else None

    def list_current_summaries(self, computer_case_ids: list[int]) -> dict[int, RowMapping]:
        if not computer_case_ids:
            return {}
        latest = (
            select(
                CaseConfiguration.computer_case_id.label("case_id"),
                func.max(CaseConfiguration.version_number).label("version"),
            )
            .where(CaseConfiguration.computer_case_id.in_(computer_case_ids))
            .group_by(CaseConfiguration.computer_case_id)
            .subquery()
        )
        statement = select(
            CaseConfiguration.computer_case_id,
            CaseConfiguration.cpu_manufacturer,
            CaseConfiguration.cpu_model,
            ComputerCase.ram_total_capacity_bytes.label("memory_bytes"),
            CaseConfiguration.storage_devices,
        ).select_from(CaseConfiguration).join(latest, and_(
            CaseConfiguration.computer_case_id == latest.c.case_id,
            CaseConfiguration.version_number == latest.c.version,
        )).join(ComputerCase, ComputerCase.id == CaseConfiguration.computer_case_id)
        with db.session.no_autoflush:
            return {row.computer_case_id: row for row in db.session.execute(statement).mappings()}

    # Diz se há coleta do gabinete esperando revisão.
    def has_pending_review(self, computer_case_id: int) -> bool:
        pending = select(Collection.id).where(
            Collection.computer_case_id == computer_case_id,
            Collection.review_status == CollectionReviewStatus.PENDING,
            ~AssetDisposalRepository.collection_target_disposed(),
        ).exists()
        with db.session.no_autoflush:
            return db.session.execute(select(pending)).scalar_one()

    # Histórico de versões do gabinete.
    def list_by_computer_case(self, computer_case_id: int) -> list[RowMapping]:
        # History needs provenance only, not every previous JSON composition.
        statement = self._confirmation_statement().where(
            CaseConfiguration.computer_case_id == computer_case_id,
        ).order_by(CaseConfiguration.version_number.desc(), CaseConfiguration.id.desc())
        with db.session.no_autoflush:
            return list(db.session.execute(statement).mappings())

    @staticmethod
    def _capacity_sum(json_column, alias: str):
        items = func.jsonb_array_elements(json_column).table_valued(
            column("value", JSONB),
        ).alias(alias)
        capacity = items.c.value["capacidade_bytes"]
        text = capacity.astext
        valid = and_(func.jsonb_typeof(capacity) == "number", text.op("~")("^[1-9][0-9]*$"))
        # Incomplete structural fixtures must not produce a misleading partial
        # total. Do not cast invalid elements or substitute legacy summaries.
        valid_count = func.count(case((valid, 1)))
        total = func.sum(case((valid, cast(text, Numeric))))
        return select(case(
            (and_(func.count() > 0, func.count() == valid_count), total),
            else_=None,
        )).select_from(items).correlate(CaseConfiguration).scalar_subquery()

    # Soma da capacidade dos discos da versão.
    def storage_capacity(self, configuration_id: int):
        statement = select(
            self._capacity_sum(CaseConfiguration.storage_devices, "storage_item").label("storage_bytes"),
        ).select_from(CaseConfiguration).where(CaseConfiguration.id == configuration_id)
        with db.session.no_autoflush:
            return db.session.execute(statement).scalar_one_or_none()
