"""Technical file-upload and receipt queries; the shared service owns validation."""
from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for
from sqlalchemy.exc import SQLAlchemyError
from flask_login import current_user
from werkzeug.exceptions import RequestEntityTooLarge
from app.domain.collection_json import MAX_UPLOAD_BYTES
from app.domain.enums import PerfilUsuario, CollectionAttemptResult, CollectionProcessingStatus, CollectionReviewStatus
from app.controllers.internal_work import work_message
from app.security.decorators import permissao_requerida
from app.services.collection_service import CollectionService
from app.services.registration_service import RegistrationService
from app.repositories.asset_disposal_repository import AssetDisposalRepository
from app.services.asset_disposal_service import DisposedAssetError
from app.services.collection_processing_service import CollectionProcessingService
from app.services.configuration_service import ConfigurationService

# ROTAS DA COLETA (endereços /collections): importar o JSON, ver recibos, processar e revisar a configuração.
collections_bp = Blueprint('collections', __name__, url_prefix='/collections')


# Só técnico ativo mexe com coletas.
def can_access_receipts(user):
    return bool(user and user.is_authenticated and user.ativo and user.perfil == PerfilUsuario.TECNICO)


# Limita o tamanho do envio antes de ler o arquivo.
@collections_bp.url_value_preprocessor
def bound_receipt_request(endpoint, values):
    # Flask runs URL preprocessors before the app-level CSRF hook parses a
    # multipart form. A later view/decorator limit would leave that parsing open.
    if endpoint == 'collections.import_report':
        request.max_content_length = MAX_UPLOAD_BYTES + 64 * 1024


# Arquivo maior que o limite: mostra o erro na tela de importação.
@collections_bp.errorhandler(RequestEntityTooLarge)
def upload_too_large(error):
    if not can_access_receipts(current_user):
        return 'O arquivo excede o limite de envio.', 413
    return render_template('collections/import.html', upload_error='O arquivo excede o limite de 2 MiB.'), 413


# Tela: recibos e tentativas de envio. Chama CollectionService.list_receipts.
@collections_bp.get('')
@permissao_requerida(can_access_receipts)
def list_receipts():
    receipts, attempts = CollectionService().list_receipts(current_user)
    disposed_ids = AssetDisposalRepository().disposed_collection_ids([receipt.id for receipt in receipts])
    return render_template('collections/list.html', receipts=receipts, attempts=attempts,
                           disposed_collection_ids=disposed_ids)


# Tela: formulário de importação do JSON.
@collections_bp.get('/import')
@permissao_requerida(can_access_receipts)
def import_form():
    return render_template('collections/import.html')


# IMPORTA O JSON DA COLETA. Chama CollectionService.receive_report e mostra o resultado (recebida, reenvio, conflito ou rejeitada).
@collections_bp.post('/import')
@permissao_requerida(can_access_receipts)
def import_report():
    if set(request.form) - {'csrf_token'} or set(request.files) - {'report'}:
        abort(400)
    upload = request.files.get('report')
    if upload is None or not upload.filename:
        return render_template('collections/import.html', upload_error='Selecione um arquivo JSON em UTF-8.'), 400
    service = CollectionService()
    try:
        result = service.receive_report(upload.stream.read(MAX_UPLOAD_BYTES + 1), current_user)
    except PermissionError:
        abort(403)
    except ValueError as error:
        return render_template('collections/import.html', upload_error=work_message(error)), 400
    messages = {
        CollectionAttemptResult.RECEIVED: 'Coleta recebida.',
        CollectionAttemptResult.REPLAY: 'Execução reenviada. O recibo e o resultado de validação anteriores foram preservados.',
        CollectionAttemptResult.CONFLICT: 'Conteúdo diferente para uma execução já recebida. O primeiro recibo foi preservado.',
        CollectionAttemptResult.INVALID: 'JSON rejeitado. Corrija os campos indicados na origem.',
    }
    flash(messages[result.outcome], 'success' if result.is_valid else 'error')
    if result.collection_id is not None:
        if result.outcome == CollectionAttemptResult.CONFLICT:
            receipt, attempts, report = CollectionService().get_receipt(result.collection_id, current_user)
            return render_template('collections/detail.html', receipt=receipt, attempts=attempts, report_text=report,
                asset_disposed=AssetDisposalRepository().collection_disposed(receipt.id)), 409
        if result.is_valid:
            # Coleta válida: encaminha (gabinete novo vai para cadastro inicial). Chama RegistrationService.route_collection.
            # Receipt has already committed. Routing owns a separate admitted
            # transaction; failure must never delete the accepted receipt or
            # require the producer to send a different execution ID.
            try:
                registration_id = RegistrationService().route_collection(result.collection_id, current_user)
            except DisposedAssetError as error:
                flash(work_message(error), 'error')
            except (ValueError, SQLAlchemyError, PermissionError) as error:
                current_app.logger.error('Receipt stored but registration routing failed (%s).', type(error).__name__)
                flash('Coleta salva. Use a nova tentativa no recibo para encaminhá-la.', 'error')
            else:
                if result.outcome == CollectionAttemptResult.RECEIVED:
                    return _next_after_receipt(service, result.collection_id, registration_id)
        return redirect(url_for('collections.show_receipt', collection_id=result.collection_id))
    return render_template('collections/import.html', errors=result.errors), 400


# Depois de receber: vai para o cadastro, ou processa e compara, ou abre a revisão se houver mudança.
def _next_after_receipt(service, collection_id, registration_id):
    try:
        receipt, _, _ = service.get_receipt(collection_id, current_user)
        if registration_id and receipt.processing_status == CollectionProcessingStatus.REGISTRATION_BASE:
            return redirect(url_for('registrations.show_request', request_id=registration_id))
        if receipt.computer_case_id and receipt.processing_status == CollectionProcessingStatus.RECEIVED:
            receipt = service.process_collection(collection_id, current_user)
        if receipt.review_status == CollectionReviewStatus.PENDING:
            return redirect(url_for('collections.show_review', collection_id=collection_id))
    except (ValueError, SQLAlchemyError, PermissionError) as error:
        current_app.logger.error('Receipt stored but comparison failed (%s).', type(error).__name__)
        flash('Coleta salva. A comparação não foi concluída. Confira o motivo no recibo.', 'error')
    return redirect(url_for('collections.show_receipt', collection_id=collection_id))


# Tela: recibo de uma coleta, com o processamento e as evidências.
@collections_bp.get('/<int:collection_id>')
@permissao_requerida(can_access_receipts)
def show_receipt(collection_id):
    try:
        receipt, attempts, report = CollectionService().get_receipt(collection_id, current_user)
    except LookupError:
        abort(404)
    try:
        page = int(request.args.get('attempt_page', '1'))
        processing = CollectionProcessingService().processing_details(collection_id, current_user, page)
    except ValueError:
        abort(400)
    return render_template('collections/detail.html', receipt=receipt, attempts=processing['attempts'], report_text=report,
        processing=processing, asset_disposed=AssetDisposalRepository().collection_disposed(collection_id))


# Tela: coletas pendentes de processamento.
@collections_bp.get('/pending')
@permissao_requerida(can_access_receipts)
def pending_collections():
    try:
        if set(request.args) - {'page', 'state', 'diagnostic', 'case_id', 'view'}:
            abort(400)
        page = int(request.args.get('page', '1'))
        case_id = int(request.args['case_id']) if request.args.get('case_id') else None
        view = request.args.get('view', 'pending')
        if view not in ('pending', 'all'):
            abort(400)
        rows, more = CollectionProcessingService().list_pending(current_user, page,
            request.args.get('state') or None, request.args.get('diagnostic') or None, case_id, view == 'pending')
    except PermissionError:
        abort(403)
    except ValueError:
        abort(400)
    return render_template('collections/pending.html', receipts=rows, more=more, page=page,
        disposed_collection_ids=AssetDisposalRepository().disposed_collection_ids([row.id for row in rows]),
        states=CollectionProcessingStatus)


# Executa uma ação da coleta e traduz os erros em mensagens.
def _collection_action_result(collection_id, action, success_message):
    try:
        action()
    except PermissionError:
        abort(403)
    except LookupError:
        abort(404)
    except ValueError as error:
        flash(work_message(error), 'error')
    except SQLAlchemyError as error:
        current_app.logger.error('Collection action failed (%s).', type(error).__name__)
        flash('A operação não foi confirmada. Atualize e consulte o diagnóstico antes de retomar.', 'error')
    else:
        flash(success_message, 'success')
    return redirect(url_for('collections.show_receipt', collection_id=collection_id))


# Processa a coleta de novo. Chama CollectionService.process_collection.
@collections_bp.post('/<int:collection_id>/process')
@permissao_requerida(can_access_receipts)
def process_collection(collection_id):
    if set(request.form) - {'csrf_token'}:
        abort(400)
    return _collection_action_result(collection_id,
        lambda: CollectionService().process_collection(collection_id, current_user),
        'Consulte abaixo o resultado da coleta.')


# Técnico associa a coleta a um atendimento. Chama CollectionProcessingService.define_collection_association.
@collections_bp.post('/<int:collection_id>/associate')
@permissao_requerida(can_access_receipts)
def define_association(collection_id):
    if set(request.form) - {'csrf_token', 'partition', 'components', 'attendance_id', 'reason'}:
        abort(400)
    def action():
        values = request.form.getlist('attendance_id')
        if len(values) > 1 or any(not (item == '' or (item.isascii() and item.isdecimal())) for item in values):
            raise ValueError('Selecione um atendimento da lista.')
        attendance_id = int(values[0]) if values and values[0] else None
        CollectionProcessingService().define_collection_association(collection_id, current_user,
            request.form.get('partition'), request.form.getlist('components'), attendance_id, request.form.get('reason'))
    return _collection_action_result(collection_id, action, 'Associação com a OS registrada.')


# Amplia os componentes cobertos por uma evidência. Chama CollectionProcessingService.extend_evidence_coverage.
@collections_bp.post('/<int:collection_id>/evidence/<int:evidence_id>/extend')
@permissao_requerida(can_access_receipts)
def extend_coverage(collection_id, evidence_id):
    if set(request.form) - {'csrf_token', 'components', 'reason', 'planned_pairs'}:
        abort(400)
    def action():
        service = CollectionProcessingService()
        # Read-only lookup through the service prevents a URL from claiming
        # another receipt's evidence. The write revalidates everything under locks.
        details = service.processing_details(collection_id, current_user)
        if evidence_id not in {row.id for row in details['evidences']}:
            abort(404)
        actions = []
        for token in request.form.getlist('planned_pairs'):
            if token.count(':') != 1:
                raise ValueError('Select explicit planned component/action pairs.')
            component, verb = token.split(':')
            actions.append({'componente': component, 'acao': verb, 'prevista': True})
        service.extend_evidence_coverage(evidence_id, current_user, request.form.getlist('components'),
            request.form.get('reason'), actions or None)
    return _collection_action_result(collection_id, action, 'Cobertura da evidência atualizada.')


# Tela: fila de revisões de configuração. Chama ConfigurationService.list_reviews.
@collections_bp.get('/reviews')
@permissao_requerida(can_access_receipts)
def review_queue():
    try:
        page = int(request.args.get('page', '1'))
        case_id = int(request.args['case_id']) if request.args.get('case_id') else None
        rows, more = ConfigurationService().list_reviews(current_user, page, request.args.get('state') or None, case_id)
    except PermissionError:
        abort(403)
    except ValueError:
        abort(400)
    return render_template('collections/reviews.html', reviews=rows, more=more, page=page)


# Tela: revisão de uma coleta (antes x depois).
@collections_bp.get('/<int:collection_id>/review')
@permissao_requerida(can_access_receipts)
def show_review(collection_id):
    return _render_review(collection_id)


# Monta a tela de revisão. Chama ConfigurationService.get_review.
def _render_review(identity, result=None, status=200):
    try:
        details = ConfigurationService().get_review(identity, current_user)
    except PermissionError:
        abort(403)
    except LookupError:
        abort(404)
    except ValueError:
        abort(400)
    return render_template('collections/review.html', details=details, result=result), status


# The conference numbers travel in hidden fields; an old or edited form can omit or corrupt them.
_INCOMPLETE_REVIEW_FORM = 'Os dados da conferência estão incompletos. Reabra a revisão e confira de novo.'


# PASSO 1 DA REVISÃO: técnico confere as diferenças. Chama ConfigurationService.check_collection_review.
@collections_bp.post('/<int:collection_id>/review/check')
@permissao_requerida(can_access_receipts)
def check_review(collection_id):
    if set(request.form) - {'csrf_token', 'base_seen', 'relevant_seen'}:
        abort(400)
    try:
        base_seen = int(request.form.get('base_seen', ''))
        relevant_seen = int(request.form.get('relevant_seen', ''))
    except (ValueError, TypeError):
        flash(_INCOMPLETE_REVIEW_FORM, 'error')
        return _render_review(collection_id, status=400)
    try:
        result = ConfigurationService().check_collection_review(collection_id, current_user, base_seen, relevant_seen)
    except PermissionError:
        abort(403)
    except LookupError:
        abort(404)
    except ValueError as error:
        flash(work_message(error), 'error')
        return _render_review(collection_id, status=400)
    return _render_review(collection_id, result, 200 if result.status == 'checked' else 409)


# PASSO 2 DA REVISÃO: aprova ou recusa. Chama ConfigurationService.decide_collection.
@collections_bp.post('/<int:collection_id>/review/decide')
@permissao_requerida(can_access_receipts)
def decide_review(collection_id):
    if set(request.form) - {'csrf_token', 'action', 'reason', 'base_id', 'relevant_id', 'checked_by_id', 'checked_at'}:
        abort(400)
    try:
        token = {field: int(request.form.get(field, '')) for field in ('base_id', 'relevant_id', 'checked_by_id')}
    except (ValueError, TypeError):
        flash(_INCOMPLETE_REVIEW_FORM, 'error')
        return _render_review(collection_id, status=400)
    try:
        token['checked_at'] = request.form.get('checked_at')
        result = ConfigurationService().decide_collection(collection_id, current_user, request.form.get('action'), token,
            request.form.get('reason') or None)
    except PermissionError:
        abort(403)
    except LookupError:
        abort(404)
    except ValueError as error:
        flash(work_message(error), 'error')
        return _render_review(collection_id, status=400)
    return _render_review(collection_id, result, 200 if result.status in ('approved', 'rejected', 'already_decided') else 409)


# Conferir e decidir em um envio só (passo 1 + passo 2).
@collections_bp.post('/<int:collection_id>/review/confirm')
@permissao_requerida(can_access_receipts)
def confirm_review(collection_id):
    if set(request.form) - {'csrf_token', 'action', 'reason', 'base_seen', 'relevant_seen'}:
        abort(400)
    action = request.form.get('action')
    reason = request.form.get('reason', '').strip()
    if action not in ('APPROVE', 'REJECT'):
        abort(400)
    if action == 'REJECT' and not reason:
        flash('Informe o motivo da recusa.', 'error')
        return _render_review(collection_id, status=400)
    try:
        base_seen = int(request.form.get('base_seen', ''))
        relevant_seen = int(request.form.get('relevant_seen', ''))
    except (TypeError, ValueError):
        flash(_INCOMPLETE_REVIEW_FORM, 'error')
        return _render_review(collection_id, status=400)

    service = ConfigurationService()
    try:
        conference = service.check_collection_review(collection_id, current_user, base_seen, relevant_seen)
        if conference.status != 'checked':
            return _render_review(collection_id, conference, 409)
        # The decision revalidates the token under the existing service locks
        # in case the visible configuration changed after this conference.
        result = service.decide_collection(collection_id, current_user, action, conference.token,
            reason if action == 'REJECT' else None)
    except PermissionError:
        abort(403)
    except LookupError:
        abort(404)
    except ValueError as error:
        flash(work_message(error), 'error')
        return _render_review(collection_id, status=400)
    if result.status in ('approved', 'rejected', 'already_decided'):
        return redirect(url_for('collections.show_review', collection_id=collection_id), code=303)
    return _render_review(collection_id, result, 409)


# Tela: histórico de versões da configuração do gabinete. Chama ConfigurationService.history.
@collections_bp.get('/configurations/case/<int:case_id>')
@permissao_requerida(can_access_receipts)
def configuration_history(case_id):
    try:
        history = ConfigurationService().history(case_id, current_user)
    except PermissionError:
        abort(403)
    except LookupError:
        abort(404)
    return render_template('collections/configuration_history.html', history=history)
