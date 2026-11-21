from datetime import datetime, timezone

from app.domain.enums import OperationalStatus, PerfilUsuario
from app.domain.models import AssetDisposal
from app.repositories.asset_disposal_repository import ASSET_TARGETS, AssetDisposalRepository
from app.services.service_authorization import require_actor
from app.transactions import atomic_service_operation


class DisposedAssetError(ValueError):
    def __init__(self):
        super().__init__('Ativo descartado. O histórico continua disponível para consulta.')


class AssetDisposalService:
    def __init__(self):
        self.repository = AssetDisposalRepository()

    @staticmethod
    def validate_target(kind, identity):
        if not isinstance(kind, str) or kind not in ASSET_TARGETS or type(identity) is not int or identity <= 0:
            raise ValueError('Informe um gabinete ou monitor válido.')

    def require_eligible(self, kind, identity):
        """Call under the asset row lock, after any wait, before new effects."""
        if self.repository.find(kind, identity) is not None:
            raise DisposedAssetError()

    def lock_eligible(self, kind, identity):
        self.validate_target(kind, identity)
        asset = self.repository.lock_asset(kind, identity)
        if asset is None:
            raise ValueError('Ativo não encontrado.')
        self.require_eligible(kind, identity)
        return asset

    @atomic_service_operation
    def dispose(self, kind, identity, user, reason):
        require_actor(user, (PerfilUsuario.TECNICO,))
        self.validate_target(kind, identity)
        if not isinstance(reason, str) or not reason.strip() or '\x00' in reason or any(0xd800 <= ord(char) <= 0xdfff for char in reason):
            raise ValueError('Informe um motivo de descarte válido.')
        reason = reason.strip()
        asset = self.repository.lock_asset(kind, identity)
        if asset is None:
            raise LookupError('Ativo não encontrado.')
        actor = require_actor(user, (PerfilUsuario.TECNICO,))
        existing = self.repository.find(kind, identity)
        if existing is not None:
            self.repository.commit()
            return existing

        # Disposal never locks or edits allocation/OS rows. Their writers
        # coordinate on this asset before making effects visible.
        slots, movements = self.repository.allocation_links(kind, identity)
        if len(slots) > 1 or len(movements) > 1 or slots != set(movements):
            raise ValueError('O vínculo atual e o histórico de alocação divergem.')
        if slots:
            raise ValueError('Desaloque o ativo antes de registrar o descarte.')
        if asset.operational_status == OperationalStatus.EM_FUNCIONAMENTO:
            raise ValueError('Ativo em funcionamento sem vínculo de alocação. Verifique a inconsistência antes do descarte.')
        if self.repository.has_open_service(kind, identity):
            raise ValueError('Conclua ou cancele a OS aberta vinculada a este ativo antes do descarte.')

        _, field, _, _ = ASSET_TARGETS[kind]
        fact = AssetDisposal(target_type=kind, **{field: identity}, technician_id=actor.id,
            disposed_at=datetime.now(timezone.utc), reason=reason)
        self.repository.add(fact)
        asset.operational_status = OperationalStatus.DESATIVADO
        self.repository.commit()
        return fact
