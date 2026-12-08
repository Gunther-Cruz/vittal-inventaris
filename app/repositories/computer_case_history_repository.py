"""Bounded projections of persisted cabinet history."""

from collections import defaultdict

from sqlalchemy import and_, case, func, literal, select, tuple_, union_all
from sqlalchemy.orm import aliased

from app.domain.enums import CollectionReviewStatus, ServiceOrderTargetType
from app.domain.models import (
    AssetDisposal, CaseConfiguration, Collection, ComputerCase, ComputerCaseAllocation,
    Laboratory, RegistrationRequest, ServiceOrder, ServiceOrderAttendance, Usuario, Workstation,
)
from app.extensions import db


# ACESSO AO BANCO: linha do tempo do gabinete (movimentações, atendimentos, versões, coletas, revisões e descarte).
class ComputerCaseHistoryRepository:
    # Resumo do gabinete para o topo da linha do tempo.
    def case_summary(self, case_id):
        disposal_recorded = select(AssetDisposal.id).where(
            AssetDisposal.computer_case_id == ComputerCase.id,
        ).exists()
        statement = select(
            ComputerCase.id, ComputerCase.asset_tag, ComputerCase.operational_status,
            disposal_recorded.label("disposed"),
        ).where(ComputerCase.id == case_id)
        with db.session.no_autoflush:
            return db.session.execute(statement).mappings().one_or_none()

    # Eventos da linha do tempo, filtrados por tema e período, em páginas.
    def events(self, case_id, topics, start, stop, cursor, limit):
        statements = self._event_sources(case_id, topics)
        index = union_all(*statements).subquery()
        key = index.c.occurred_at, index.c.kind, index.c.event_id
        page = select(index)
        if start is not None:
            page = page.where(index.c.occurred_at >= start)
        if stop is not None:
            page = page.where(index.c.occurred_at < stop)
        if cursor is not None:
            page = page.where(tuple_(*key) < tuple_(*cursor))
        page = page.order_by(*(part.desc() for part in key)).limit(limit + 1)

        with db.session.no_autoflush:
            refs = list(db.session.execute(page).mappings())
            current_refs = refs[:limit]
            identities = defaultdict(set)
            for row in current_refs:
                source = "allocation" if row.kind in ("allocated", "removed") else row.kind
                identities[source].add(row.event_id)
            details = self._read_details(identities)
        events = []
        for row in current_refs:
            source = "allocation" if row.kind in ("allocated", "removed") else row.kind
            events.append((row, details[source][row.event_id]))
        return events, len(refs) > limit

    @classmethod
    def _event_sources(cls, case_id, topics):
        statements = []

        def event(kind, identity, instant, filter_by):
            return select(
                identity.label("event_id"), instant.label("occurred_at"), literal(kind).label("kind"),
            ).where(filter_by, instant.is_not(None))

        allocation = ComputerCaseAllocation
        if "movimentacao" in topics:
            for kind, instant in (("allocated", allocation.start_at), ("removed", allocation.end_at)):
                statements.append(event(kind, allocation.id, instant, allocation.computer_case_id == case_id))
        if "manutencao" in topics:
            attendance = ServiceOrderAttendance
            instant = func.coalesce(attendance.completed_at, attendance.registered_at)
            statements.append(event("attendance", attendance.id, instant, and_(
                attendance.computer_case_id == case_id,
                attendance.target_type == ServiceOrderTargetType.COMPUTER_CASE,
            )))
        if "descarte" in topics:
            disposal = AssetDisposal
            statements.append(event("disposal", disposal.id, disposal.disposed_at, disposal.computer_case_id == case_id))
        if "coletas" in topics:
            captured = func.coalesce(Collection.collected_at, Collection.received_at)
            statements.append(event("collection", Collection.id, captured, Collection.computer_case_id == case_id))
        if "configuracao" in topics:
            version = CaseConfiguration
            approved_in_review = select(Collection.id).where(cls._version_from_decision()).correlate(version).exists()
            statements.append(event("configuration", version.id, version.confirmed_at, and_(
                version.computer_case_id == case_id, ~approved_in_review,
            )))
        if "decisoes" in topics or "configuracao" in topics:
            instant = func.coalesce(Collection.review_decided_at, Collection.review_superseded_at, Collection.review_created_at)
            criteria = [Collection.computer_case_id == case_id, Collection.review_status.is_not(None)]
            if "decisoes" not in topics:
                criteria.append(select(CaseConfiguration.id).where(
                    cls._version_from_decision(),
                ).correlate(Collection).exists())
            statements.append(event("review", Collection.id, instant, and_(*criteria)))
        return statements

    @staticmethod
    def _version_from_decision():
        return and_(
            CaseConfiguration.source_collection_id == Collection.id,
            CaseConfiguration.computer_case_id == Collection.computer_case_id,
            CaseConfiguration.id == Collection.resulting_configuration_id,
            CaseConfiguration.confirmed_at == Collection.review_decided_at,
            Collection.review_status == CollectionReviewStatus.APPROVED,
        )

    def _read_details(self, identities):
        projections = {
            "allocation": self._allocations,
            "attendance": self._attendances,
            "disposal": self._disposals,
            "configuration": self._configurations,
            "collection": self._collections,
            "review": self._reviews,
        }
        return {
            source: {row.id: row for row in db.session.execute(projections[source](ids)).mappings()}
            for source, ids in identities.items()
        }

    @staticmethod
    def _allocations(ids):
        row = ComputerCaseAllocation
        withdrawer = aliased(Usuario)
        return (select(
            row.id, row.workstation_id, row.start_at, row.end_at, row.movement_reason, row.notes,
            row.withdrawal_reason, row.withdrawal_notes, row.legacy_closure,
            row.legacy_closure_reason, row.legacy_closure_notes,
            Usuario.nome.label("technician"), withdrawer.nome.label("withdrawal_technician"),
            Workstation.code.label("station_code"), Laboratory.code.label("laboratory_code"),
        ).select_from(row)
            .join(Workstation, Workstation.id == row.workstation_id)
            .join(Laboratory, Laboratory.id == Workstation.laboratory_id)
            .outerjoin(Usuario, Usuario.id == row.technician_id)
            .outerjoin(withdrawer, withdrawer.id == row.withdrawal_technician_id)
            .where(row.id.in_(ids)))

    @staticmethod
    def _attendances(ids):
        row = ServiceOrderAttendance
        responsible = aliased(Usuario)
        closer = aliased(Usuario)
        return (select(
            row.id, row.service_order_id, row.registered_at, row.serviced_at, row.completed_at, row.result_code,
            row.context["laboratorio_nome"].as_string().label("historical_lab"),
            row.context["estacao_codigo"].as_string().label("historical_station"),
            row.previous_power_supply, row.resulting_power_supply,
            ServiceOrder.status.label("order_status"), responsible.nome.label("responsible"), closer.nome.label("closer"),
        ).select_from(row)
            .join(ServiceOrder, ServiceOrder.id == row.service_order_id)
            .outerjoin(responsible, responsible.id == row.responsible_technician_id)
            .outerjoin(closer, closer.id == ServiceOrder.closed_by_id)
            .where(row.id.in_(ids)))

    @staticmethod
    def _disposals(ids):
        row = AssetDisposal
        return (select(row.id, row.reason, Usuario.nome.label("technician"))
            .select_from(row).outerjoin(Usuario, Usuario.id == row.technician_id).where(row.id.in_(ids)))

    @staticmethod
    def _configurations(ids):
        row = CaseConfiguration
        return (select(
            row.id, row.version_number, row.source_collection_id, Usuario.nome.label("technician"),
            RegistrationRequest.id.label("registration_id"),
        ).select_from(row)
            .outerjoin(Usuario, Usuario.id == row.confirmed_by_id)
            .outerjoin(RegistrationRequest, and_(
                RegistrationRequest.created_computer_case_id == row.computer_case_id,
                RegistrationRequest.base_collection_id == row.source_collection_id,
                RegistrationRequest.decided_at == row.confirmed_at,
            )).where(row.id.in_(ids)))

    @staticmethod
    def _collections(ids):
        config = Collection.report["dados"]["configuracao"]
        return select(
            Collection.id, Collection.collected_at, Collection.origin, Collection.processing_status,
            Collection.reference_configuration_id,
            config["video"].label("video"), config["audio"].label("audio"), config["usb"].label("usb"),
        ).where(Collection.id.in_(ids))

    @classmethod
    def _reviews(cls, ids):
        row = Collection
        return (select(
            row.id, row.review_created_at, row.review_status, row.review_reason, row.reference_configuration_id,
            Usuario.nome.label("technician"), CaseConfiguration.id.label("result_version_id"),
            CaseConfiguration.version_number.label("version_number"),
            case((cls._version_from_decision(), True), else_=False).label("confirms_version"),
        ).select_from(row)
            .outerjoin(Usuario, Usuario.id == row.review_decided_by_id)
            .outerjoin(CaseConfiguration, and_(
                CaseConfiguration.id == row.resulting_configuration_id,
                CaseConfiguration.computer_case_id == row.computer_case_id,
            ))
            .where(row.id.in_(ids)))
