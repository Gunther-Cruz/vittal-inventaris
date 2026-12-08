"""Manual initial-registration decisions; no public/trusted transport endpoint."""
from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user
from sqlalchemy.exc import SQLAlchemyError
from app.controllers.internal_work import work_message
from app.security.decorators import permissao_requerida
from app.security.permissions import can_manage_registrations
from app.services.registration_service import RegistrationService, RegistrationConflict, RegistrationValidationError

# ROTAS DO CADASTRO INICIAL DO GABINETE (endereços /registrations). Cada rota chama o RegistrationService.
registrations_bp=Blueprint('registrations',__name__,url_prefix='/registrations')


# Tela: solicitações de cadastro e coletas ainda não encaminhadas.
@registrations_bp.get('')
@permissao_requerida(can_manage_registrations)
def list_requests():
    # Only `pagina` is accepted: the queue of receipts to route is paged, 100 per page.
    if set(request.args)-{'pagina'} or len(request.args.getlist('pagina'))>1: abort(400)
    raw=request.args.get('pagina','1').strip() or '1'
    if not (raw.isascii() and raw.isdecimal()) or len(raw)>6 or int(raw)<1: abort(400)
    page=int(raw)
    try: requests,unrouted,more=RegistrationService().list_requests(current_user,page)
    except PermissionError: abort(403)
    return render_template('registrations/list.html',registrations=requests,unrouted=unrouted,page=page,more_unrouted=more)


# Monta o detalhe da solicitação, com as coletas em espera e o diagnóstico.
def detail(request_id,errors=(),status=200):
    try:
        service=RegistrationService()
        registration,collections=service.get_request(request_id,current_user)
        diagnostics={key:[work_message(item) for item in value] for key,value in service.waiting_diagnostics(request_id,current_user).items()}
    except PermissionError: abort(403)
    except LookupError: abort(404)
    return render_template('registrations/detail.html',registration=registration,collections=collections,
        diagnostics=diagnostics,errors=errors,form_data=request.form if request.method=='POST' else {}),status


# Tela: detalhe da solicitação de cadastro.
@registrations_bp.get('/<int:request_id>')
@permissao_requerida(can_manage_registrations)
def show_request(request_id):
    return detail(request_id)


# Encaminha uma coleta para o cadastro. Chama RegistrationService.route_collection.
@registrations_bp.post('/collections/<int:collection_id>/route')
@permissao_requerida(can_manage_registrations)
def route_collection(collection_id):
    if set(request.form)-{'csrf_token'}: abort(400)
    try:
        identity=RegistrationService().route_collection(collection_id,current_user)
    except PermissionError: abort(403)
    except LookupError: abort(404)
    except ValueError as error:
        flash(work_message(error),'error')
        return redirect(url_for('collections.show_receipt',collection_id=collection_id))
    except SQLAlchemyError as error:
        current_app.logger.error('Registration routing failed (%s); receipt remains stored.',type(error).__name__)
        return 'Recibo preservado; falha no encaminhamento. Retome pela fila de cadastros.',503
    flash('Encaminhamento concluído. Coletas em espera não foram processadas.','success')
    if identity is not None: return redirect(url_for('registrations.show_request',request_id=identity))
    return redirect(url_for('collections.show_receipt',collection_id=collection_id))


# APROVA O CADASTRO (cria o gabinete e a versão 1). Chama RegistrationService.approve.
@registrations_bp.post('/<int:request_id>/approve')
@permissao_requerida(can_manage_registrations)
def approve_request(request_id):
    try: RegistrationService().approve(request_id,current_user,request.form)
    except PermissionError: abort(403)
    except LookupError: abort(404)
    except RegistrationValidationError as error: return detail(request_id,error.errors,400)
    except RegistrationConflict as error: return detail(request_id,[{'campo':'solicitação','mensagem':work_message(error)}],409)
    except ValueError as error: return detail(request_id,[{'campo':'operação','mensagem':work_message(error)}],400)
    except SQLAlchemyError as error:
        current_app.logger.error('Registration approval failed (%s).',type(error).__name__)
        return 'Não foi possível confirmar o cadastro; nenhuma confirmação parcial foi mantida. Atualize a solicitação e retome.',503
    flash('Cadastro confirmado.','success')
    _forward_waits(request_id)
    return redirect(url_for('registrations.show_request',request_id=request_id))


# Tenta de novo as coletas que esperavam o cadastro.
@registrations_bp.post('/<int:request_id>/resume-waits')
@permissao_requerida(can_manage_registrations)
def resume_waits(request_id):
    """Retry the waits that are still pending; the confirmed registration is never touched."""
    if set(request.form)-{'csrf_token'}: abort(400)
    try: waiting=[row for row in RegistrationService().get_request(request_id,current_user)[1]
                  if row.processing_status.value=='AGUARDANDO_CADASTRO']
    except PermissionError: abort(403)
    except LookupError: abort(404)
    if not waiting:
        flash('Não há coletas aguardando nesta solicitação.','success')
        return redirect(url_for('registrations.show_request',request_id=request_id))
    _forward_waits(request_id,resumed=True)
    return redirect(url_for('registrations.show_request',request_id=request_id))


# Processa as coletas em espera depois do cadastro aprovado.
def _forward_waits(request_id,resumed=False):
    """The registration is already committed; waits follow as separate steps."""
    try: outcome=RegistrationService().forward_waiting_collections(request_id,current_user)
    except PermissionError: abort(403)
    except RegistrationConflict as error:
        flash(work_message(error),'error')
        return
    except Exception as error:
        current_app.logger.error('Waiting collection forwarding failed (%s).',type(error).__name__)
        flash('O cadastro foi mantido, mas o encaminhamento das coletas em espera não pôde começar. Use "Retomar esperas" nesta solicitação.','error')
        return
    if outcome['processed']:
        flash('%d coleta(s) em espera processada(s) em ordem de coleta.'%len(outcome['processed']),'success')
    if outcome['pending']:
        flash('O cadastro foi mantido. %d coleta(s) ficaram pendentes com diagnóstico (%s); as demais elegíveis seguiram. Veja o diagnóstico na tabela abaixo e use "Retomar esperas" ou reprocesse pela própria coleta.'
              %(len(outcome['pending']),', '.join(str(item['external_id']) for item in outcome['pending'])),'error')
    if outcome['suspended'] is not None:
        current_app.logger.error('Waiting collection forwarding suspended (%s).',outcome['suspended']['error'])
        flash('O cadastro foi mantido, mas houve uma falha geral ao processar a coleta %s e o encaminhamento foi suspenso (%d coleta(s) não tentada(s)). Use "Retomar esperas" nesta solicitação quando o serviço voltar ou processe cada coleta manualmente.'
              %(outcome['suspended']['external_id'],len(outcome['remaining'])),'error')


# RECUSA O CADASTRO com motivo. Chama RegistrationService.reject.
@registrations_bp.post('/<int:request_id>/reject')
@permissao_requerida(can_manage_registrations)
def reject_request(request_id):
    if set(request.form)-{'csrf_token','reason'}: abort(400)
    try: RegistrationService().reject(request_id,current_user,request.form.get('reason'))
    except PermissionError: abort(403)
    except LookupError: abort(404)
    except RegistrationValidationError as error: return detail(request_id,error.errors,400)
    except RegistrationConflict as error: return detail(request_id,[{'campo':'solicitação','mensagem':work_message(error)}],409)
    except ValueError as error: return detail(request_id,[{'campo':'operação','mensagem':work_message(error)}],400)
    except SQLAlchemyError as error:
        current_app.logger.error('Registration rejection failed (%s).',type(error).__name__)
        return 'Não foi possível concluir a recusa; atualize a solicitação e retome.',503
    flash('Solicitação recusada; base e esperas foram preservadas, sem promoção automática.','success')
    return redirect(url_for('registrations.show_request',request_id=request_id))
