from sqlalchemy import and_, or_, select

from app.domain.enums import ServiceOrderStatus, ServiceOrderTargetType
from app.domain.models import (
    AssetDisposal, Collection, ComputerCase, ComputerCaseAllocation, Monitor,
    MonitorAllocation, ServiceOrder, ServiceOrderAttendance, Workstation,
)
from app.extensions import db


ASSET_TARGETS = {
    'COMPUTER_CASE': (ComputerCase, 'computer_case_id', ComputerCaseAllocation, Workstation.current_computer_case_id),
    'MONITOR': (Monitor, 'monitor_id', MonitorAllocation, Workstation.current_monitor_id),
}


# ACESSO AO BANCO: descartes (baixa patrimonial) de gabinetes e monitores.
class AssetDisposalRepository:
    # Trava a linha do ativo (FOR UPDATE) até o fim da transação.
    def lock_asset(self, kind, identity):
        model, _, _, _ = ASSET_TARGETS[kind]
        return db.session.scalar(select(model).where(model.id == identity)
            .with_for_update().execution_options(populate_existing=True))

    # Busca o descarte do ativo, se existir.
    def find(self, kind, identity):
        _, field, _, _ = ASSET_TARGETS[kind]
        return db.session.scalar(select(AssetDisposal).where(getattr(AssetDisposal, field) == identity))

    def ticket_target_disposed(self, ticket):
        kind = ticket.scope.value
        if kind not in ASSET_TARGETS:
            return False
        _, field, _, _ = ASSET_TARGETS[kind]
        identity = getattr(ticket, field)
        return identity is not None and self.find(kind, identity) is not None

    # Ids dos ativos já descartados.
    def disposed_ids(self, kind):
        _, field, _, _ = ASSET_TARGETS[kind]
        column = getattr(AssetDisposal, field)
        return set(db.session.scalars(select(column).where(column.is_not(None))))

    @staticmethod
    def collection_target_disposed():
        """Include unlinked receipts whose tag is already registered to an asset."""
        return select(AssetDisposal.id).join(ComputerCase, ComputerCase.id == AssetDisposal.computer_case_id).where(
            or_(ComputerCase.id == Collection.computer_case_id,
                and_(Collection.computer_case_id.is_(None), ComputerCase.asset_tag == Collection.asset_tag))
        ).correlate(Collection).exists()

    def collection_disposed(self, identity):
        return bool(db.session.scalar(select(self.collection_target_disposed())
            .select_from(Collection).where(Collection.id == identity)))

    def disposed_collection_ids(self, identities):
        if not identities:
            return set()
        return set(db.session.scalars(select(Collection.id).where(
            Collection.id.in_(identities), self.collection_target_disposed())))

    # Onde o ativo está: estação atual e alocações abertas (as duas precisam bater).
    def allocation_links(self, kind, identity):
        _, field, allocation, slot = ASSET_TARGETS[kind]
        current_slots = set(db.session.scalars(select(Workstation.id).where(slot == identity)))
        open_movements = list(db.session.scalars(select(allocation.workstation_id).where(
            getattr(allocation, field) == identity, allocation.end_at.is_(None))))
        return current_slots, open_movements

    # Diz se o ativo tem OS aberta (nele ou em um atendimento dele).
    def has_open_service(self, kind, identity):
        _, field, _, _ = ASSET_TARGETS[kind]
        open_attendance = select(ServiceOrderAttendance.id).where(
            ServiceOrderAttendance.service_order_id == ServiceOrder.id,
            ServiceOrderAttendance.target_type == ServiceOrderTargetType(kind),
            getattr(ServiceOrderAttendance, field) == identity,
            ServiceOrderAttendance.completed_at.is_(None),
        ).exists()
        return bool(db.session.scalar(select(select(ServiceOrder.id).where(
            ServiceOrder.status.not_in((ServiceOrderStatus.FINALIZADA, ServiceOrderStatus.CANCELADA)),
            or_(and_(ServiceOrder.target_type == ServiceOrderTargetType(kind), getattr(ServiceOrder, field) == identity), open_attendance),
        ).exists())))

    @staticmethod
    def add(fact):
        db.session.add(fact)

    @staticmethod
    def commit():
        db.session.commit()
