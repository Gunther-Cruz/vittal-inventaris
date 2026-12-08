"""Atomic receipt/validation only; processing and registration are separate cases."""
from dataclasses import dataclass
from datetime import datetime, timezone
from app.domain.collection_json import parse_report
from app.domain.collection_contract import validate_report, observed_projections, received_instant
from app.domain.enums import PerfilUsuario, CollectionAttemptResult, CollectionProcessingStatus, CollectionOrigin, CollectionProfile
from app.domain.models import CollectionAttempt
from app.extensions import db
from app.repositories.collection_repository import CollectionRepository
from app.services.service_authorization import require_actor
from app.transactions import atomic_service_operation


# Resultado do recebimento: tentativa, coleta, desfecho, se é válida e os erros encontrados.
@dataclass(frozen=True)
class ReceiptResult:
    attempt_id: int
    collection_id: int | None
    outcome: CollectionAttemptResult
    is_valid: bool
    errors: list


# RECEBIMENTO DA COLETA: lê o JSON, valida e guarda. O processamento (comparar, decidir) fica em outro serviço.
class CollectionService:
    # Monta o serviço com o repositório de coletas.
    def __init__(self, repository=None):
        self.repository = repository or CollectionRepository()

    # Processa uma coleta já recebida, a pedido de um técnico (delega ao serviço de processamento).
    def process_collection(self, identity, user):
        from app.services.collection_processing_service import CollectionProcessingService
        return CollectionProcessingService().process_collection(identity, user)

    # Processa uma coleta que chegou pelo canal confiável (delega ao serviço de processamento).
    def process_trusted_collection(self, identity):
        from app.services.collection_processing_service import CollectionProcessingService
        return CollectionProcessingService().process_trusted_collection(identity)

    # Recebe a coleta enviada por um técnico logado (envio manual do JSON).
    @atomic_service_operation
    def receive_report(self, raw, user):
        """Manual caller, HTTP or otherwise: persisted active technician required."""
        require_actor(user, (PerfilUsuario.TECNICO,))
        return self._receive(raw)

    # Recebe a coleta pelo canal interno confiável, sem usuário logado.
    @atomic_service_operation
    def receive_trusted_report(self, raw):
        """Explicit internal trusted-channel entry; no HTTP endpoint or fake actor.

        A future integration must establish transport trust before calling this
        function. Passing user=None to the manual API never selects this path.
        """
        return self._receive(raw)

    # Lê e valida o JSON, grava a coleta (sem duplicar) e registra a tentativa de envio.
    def _receive(self, raw):
        now = datetime.now(timezone.utc)
        # Lê o JSON e, se leu bem, valida contra o contrato (campos, tipos, unidades e limites).
        parsed = parse_report(raw)
        errors = list(parsed.errors)
        value = parsed.value
        if not errors: errors = validate_report(value, now)
        # O id_coleta identifica a execução do coletor; sem ele não dá para guardar a coleta.
        identity = value.get('id_coleta') if isinstance(value,dict) else None
        if not (isinstance(identity,str) and identity.strip() and len(identity) <= 512): identity = None
        receipt = None
        outcome = CollectionAttemptResult.INVALID
        # Com id válido, monta o registro; se o JSON é válido, extrai patrimônio, data, origem, perfil e os resumos para comparação.
        if identity is not None and parsed.digest is not None:
            valid = not errors
            candidate = dict(external_collection_id=identity, content_hash=parsed.digest, received_at=now,
                is_valid=valid, processing_status=CollectionProcessingStatus.RECEIVED,
                validation_errors=errors if errors else None)
            if valid:
                candidate.update(asset_tag=value['patrimonio'], format_version=value['versao_formato'],
                    collected_at=received_instant(value['coletado_em'],now), origin=CollectionOrigin(value['origem']),
                    profile=CollectionProfile(value['perfil']), **observed_projections(value))
            # Invalid identified receipts deliberately retain only ID/hash/errors;
            # no bad enum/integer, excluded raw data or partial projections leak in.
            # Grava a coleta só na primeira vez que esse id chega.
            inserted = self.repository.reserve_first(candidate, parsed.canonical_text if valid else None)
            receipt = self.repository.find_by_external_id(identity)
            # Primeira vez: a coleta fica como RECEBIDA (válida) ou INVÁLIDA.
            if inserted is not None:
                outcome = CollectionAttemptResult.RECEIVED if valid else CollectionAttemptResult.INVALID
            # Mesmo id e mesmo conteúdo: é um reenvio (REPLAY) e nada muda.
            elif receipt.content_hash == parsed.digest:
                outcome = CollectionAttemptResult.REPLAY
                errors = list(receipt.validation_errors or [])
            # Mesmo id com conteúdo diferente: CONFLITO; a primeira versão recebida é mantida.
            else:
                outcome = CollectionAttemptResult.CONFLICT
                errors = [{'campo':'$.id_coleta','codigo':'ID_CONTENT_CONFLICT',
                    'mensagem':'This execution ID already has different content; the first receipt was preserved.'}]
        # Toda tentativa de envio fica registrada, mesmo inválida ou repetida.
        attempt = CollectionAttempt(received_at=now, result=outcome, collection_id=receipt.id if receipt else None,
            reported_collection_id=identity, received_hash=parsed.digest,
            errors=errors if errors else None)
        self.repository.add_attempt(attempt)
        self.repository.flush()
        result = ReceiptResult(attempt.id, receipt.id if receipt else None, outcome,
            bool(receipt and receipt.is_valid) if outcome != CollectionAttemptResult.CONFLICT else False, errors)
        # Receipt, accepted report, all observed projections and attempt confirm
        # together. Unexpected errors propagate to the admission guard's rollback;
        # this receipt does not invent a separate future processing-failure event.
        db.session.commit()
        return result

    # Lista as coletas recebidas e as tentativas de envio (só técnico).
    @atomic_service_operation
    def list_receipts(self, user):
        require_actor(user, (PerfilUsuario.TECNICO,))
        return self.repository.list_receipts(), self.repository.list_attempts()

    # Mostra uma coleta recebida, as tentativas dela e o JSON original.
    @atomic_service_operation
    def get_receipt(self, identity, user):
        require_actor(user, (PerfilUsuario.TECNICO,))
        if type(identity) is not int or identity <= 0: raise LookupError('Receipt not found.')
        receipt = self.repository.find_by_id(identity)
        if receipt is None: raise LookupError('Receipt not found.')
        return receipt, self.repository.list_attempts(identity), self.repository.report_text(identity)
