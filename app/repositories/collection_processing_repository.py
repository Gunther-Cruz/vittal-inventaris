"""Processing persistence and shared R3 lock protocol; never commits implicitly."""
from sqlalchemy import select, or_, cast, Text
from app.extensions import db
from app.domain.enums import CollectionProcessingStatus, CollectionAssociationStatus, CollectionAttemptResult, ServiceOrderStatus
from app.domain.models import (Collection, CollectionAttempt, ComputerCase, CaseConfiguration, Monitor,
    ServiceOrder, ServiceOrderAttendance, ServiceOrderEvidence)
from app.repositories.asset_disposal_repository import AssetDisposalRepository


# ACESSO AO BANCO: processamento da coleta, OS automáticas e evidências.
class CollectionProcessingRepository:
    # Descobre os gabinetes, coletas, OS e atendimentos ligados entre si.
    def graph(self, case_ids=(), order_ids=()):
        """Include every target of reusable multi-target orders before row locking."""
        cases, orders = set(case_ids), set(order_ids)
        while True:
            previous = (set(cases), set(orders))
            active = ServiceOrder.status.not_in((ServiceOrderStatus.FINALIZADA, ServiceOrderStatus.CANCELADA))
            orders.update(db.session.scalars(select(ServiceOrder.id).where(ServiceOrder.computer_case_id.in_(cases), active)))
            orders.update(db.session.scalars(select(ServiceOrderAttendance.service_order_id)
                .join(ServiceOrder, ServiceOrder.id == ServiceOrderAttendance.service_order_id)
                .where(ServiceOrderAttendance.computer_case_id.in_(cases), active)))
            cases.update(db.session.scalars(select(ServiceOrder.computer_case_id).where(ServiceOrder.id.in_(orders))))
            cases.update(db.session.scalars(select(ServiceOrderAttendance.computer_case_id)
                .where(ServiceOrderAttendance.service_order_id.in_(orders))))
            cases.discard(None)
            if previous == (cases, orders):
                break
        collections = set(db.session.scalars(select(Collection.id).where(Collection.computer_case_id.in_(cases))))
        attendances = set(db.session.scalars(select(ServiceOrderAttendance.id)
            .where(ServiceOrderAttendance.service_order_id.in_(orders))))
        return cases, collections, orders, attendances

    @staticmethod
    def _lock(model, identities):
        return list(db.session.scalars(select(model).where(model.id.in_(identities)).order_by(model.id)
            .with_for_update().execution_options(populate_existing=True)))

    # TRAVA TUDO O QUE ESTÁ LIGADO (gabinetes, monitores, coletas, OS e atendimentos), sempre na mesma ordem, para evitar travamento mútuo; se o conjunto mudou no meio, recusa.
    def lock_graph(self, case_ids=(), order_ids=()):
        seed_cases, seed_orders = set(case_ids), set(order_ids)
        before = self.graph(seed_cases, seed_orders)
        # Acquire each whole level in ascending ID order; never discover-and-lock
        # another case after an OS lock. All writers changing correspondence use
        # this helper. New receipt rows require an explicit fresh invocation.
        cases, collections, orders, attendances = before
        monitors = self.monitor_ids(orders, attendances)
        locked_cases = self._lock(ComputerCase, cases)
        # All asset rows precede collections and service orders. Monitor
        # targets are discovered together with the order/attendance set.
        self._lock(Monitor, monitors)
        rows = (locked_cases, self._lock(Collection, collections), self._lock(ServiceOrder, orders),
            self._lock(ServiceOrderAttendance, attendances))
        if self.graph(seed_cases, seed_orders) != before:
            raise ValueError('The correspondence lock set changed; refresh and retry explicitly.')
        if self.monitor_ids(orders, attendances) != monitors:
            raise ValueError('The monitor lock set changed; refresh and retry explicitly.')
        return rows

    @staticmethod
    def monitor_ids(order_ids, attendance_ids):
        if not order_ids and not attendance_ids:
            return set()
        direct = set(db.session.scalars(select(ServiceOrder.monitor_id).where(ServiceOrder.id.in_(order_ids))))
        explicit = set(db.session.scalars(select(ServiceOrderAttendance.monitor_id)
            .where(ServiceOrderAttendance.id.in_(attendance_ids))))
        return (direct | explicit) - {None}

    # Versão atual da configuração do gabinete.
    def current_configuration(self, case_id):
        return db.session.scalar(select(CaseConfiguration).where(CaseConfiguration.computer_case_id == case_id)
            .order_by(CaseConfiguration.version_number.desc()).limit(1).execution_options(populate_existing=True))

    def configuration(self, identity):
        return db.session.get(CaseConfiguration, identity, populate_existing=True)

    # Evidências de uma coleta ou de atendimentos.
    def evidences(self, collection_id=None, attendance_ids=None):
        query = select(ServiceOrderEvidence)
        if collection_id is not None:
            query = query.where(ServiceOrderEvidence.collection_id == collection_id)
        if attendance_ids is not None:
            query = query.where(ServiceOrderEvidence.attendance_id.in_(attendance_ids))
        return list(db.session.scalars(query.order_by(ServiceOrderEvidence.id).execution_options(populate_existing=True)))

    def evidence(self, identity):
        return db.session.get(ServiceOrderEvidence, identity, populate_existing=True)

    def attempt_page(self, collection_id, page):
        return list(db.session.scalars(select(CollectionAttempt).where(CollectionAttempt.collection_id == collection_id)
            .order_by(CollectionAttempt.received_at.desc(), CollectionAttempt.id.desc()).offset((page - 1) * 30).limit(31)))

    # Fila de coletas pendentes de processamento.
    def queue(self, page, state=None, diagnostic=None, case_id=None, pending=True):
        query = select(Collection)
        if pending:
            query = query.where(or_(Collection.processing_status.in_((CollectionProcessingStatus.RECEIVED,
                CollectionProcessingStatus.WAITING_REGISTRATION)),
                Collection.association_status == CollectionAssociationStatus.TECHNICAL_DEFINITION),
                ~AssetDisposalRepository.collection_target_disposed())
        if state:
            query = query.where(Collection.processing_status == CollectionProcessingStatus(state))
        if diagnostic:
            # A correlated EXISTS avoids duplicate receipts and keeps old
            # diagnostics searchable independently from current processing state.
            query = query.where(select(CollectionAttempt.id).where(CollectionAttempt.collection_id == Collection.id,
                CollectionAttempt.result == CollectionAttemptResult.PROCESSING_FAILURE,
                cast(CollectionAttempt.errors, Text).contains(diagnostic, autoescape=True)).exists())
        if case_id is not None:
            query = query.where(Collection.computer_case_id == case_id)
        return list(db.session.scalars(query.order_by(Collection.collected_at.asc().nulls_last(), Collection.id)
            .offset((page - 1) * 30).limit(31).execution_options(populate_existing=True)))

    @staticmethod
    def add(value):
        db.session.add(value)

    @staticmethod
    def flush():
        db.session.flush()

    @staticmethod
    def commit():
        db.session.commit()
