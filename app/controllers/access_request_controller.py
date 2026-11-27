from flask import Blueprint, abort, current_app, flash, make_response, redirect, render_template, request, url_for
from flask_login import current_user

from app.security.decorators import permissao_requerida
from app.security.permissions import pode_gerenciar_usuarios
from app.services.access_request_service import AccessRequestService, REQUESTABLE_ROLES


access_requests_bp = Blueprint("access_requests", __name__)
_QUEUE_STATUSES = {"PENDING": "Pendentes", "APPROVED": "Aprovadas", "REFUSED": "Recusadas"}


@access_requests_bp.route("/auth/solicitar-acesso", methods=["GET", "POST"])
def request_access():
    if current_user.is_authenticated:
        return redirect(url_for("auth.perfil"))

    details = {}
    error = None
    if request.method == "POST":
        details = {field: request.form.get(field, "") for field in ("nome", "email", "perfil")}
        try:
            code = AccessRequestService().submit(request.form)
        except ValueError as exc:
            error = str(exc)
        else:
            response = make_response(render_template("auth/request_access.html", code=code), 200)
            response.headers["Cache-Control"] = "no-store"
            return response

    return render_template(
        "auth/request_access.html",
        domains=sorted(current_app.config["ACCESS_REQUEST_EMAIL_DOMAINS"]),
        roles=REQUESTABLE_ROLES, details=details, error=error,
    ), 400 if error else 200


@access_requests_bp.get("/usuarios/solicitacoes")
@permissao_requerida(pode_gerenciar_usuarios)
def queue():
    status = request.args.get("status", "PENDING")
    if status not in _QUEUE_STATUSES:
        abort(400)
    try:
        requests = AccessRequestService().list_requests(current_user, status)
    except PermissionError:
        abort(403)
    return render_template(
        "usuarios/access_requests.html", access_requests=requests,
        status=status, statuses=_QUEUE_STATUSES,
    )


@access_requests_bp.post("/usuarios/solicitacoes/<int:request_id>/decisao")
@permissao_requerida(pode_gerenciar_usuarios)
def decide(request_id: int):
    decisions = request.form.getlist("decision")
    decision = decisions[0] if len(decisions) == 1 else ""
    codes = request.form.getlist("verification_code")
    try:
        AccessRequestService().decide(
            request_id, current_user, decision=decision,
            verified=request.form.getlist("verified") == ["yes"],
            code=codes[0] if len(codes) == 1 else "",
        )
    except PermissionError:
        abort(403)
    except LookupError:
        abort(404)
    except ValueError as exc:
        flash(str(exc), "error")
    else:
        flash("Solicitação aprovada." if decision == "approve" else "Solicitação recusada.", "success")
    return redirect(url_for("access_requests.queue"), code=303)
