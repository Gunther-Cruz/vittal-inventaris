from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from app.controllers.list_filters import INVALID_FILTER_STATUS, FilterError, accepted_values, read_filters
from app.domain.enums import ProblemScope, ServiceBehavior
from app.domain.service_rules import SERVICE_CATALOG
from flask_login import current_user

from app.controllers.internal_work import work_message
from app.security.decorators import permissao_requerida
from app.security.permissions import can_manage_problem_types, can_view_problem_types
from app.services.problem_type_service import ProblemTypeService

problem_types_bp = Blueprint("problem_types", __name__, url_prefix="/problem-types")


@problem_types_bp.get("")
@permissao_requerida(can_view_problem_types)
def list_problem_types():
    """Lists the internal technical problem taxonomy used by future maintenance flows."""
    problem_type_service = ProblemTypeService()
    status_code, filter_error, problem_types, filters = 200, None, [], {}
    try:
        filters = read_filters(request.args, {
            "scope": ("Escopo", accepted_values(item.value for item in ProblemScope)),
            "active": ("Situação", accepted_values(("true", "false"))),
        })
    except FilterError as error:
        status_code, filter_error = INVALID_FILTER_STATUS, str(error)
    else:
        problem_types = problem_type_service.list_problem_types(filters)
    return render_template(
        "problem_types/list.html",
        problem_types=problem_types,
        filter_error=filter_error,
        scopes=ProblemScope, **_form_options(),
        selected_scope=filters.get("scope", ""),
        selected_active=filters.get("active", ""),
    ), status_code


@problem_types_bp.get("/new")
@permissao_requerida(can_manage_problem_types)
def new_problem_type():
    """Shows the creation form for a stable maintenance classification."""
    return render_template("problem_types/new.html", scopes=ProblemScope, **_form_options())


@problem_types_bp.post("/new")
@permissao_requerida(can_manage_problem_types)
def create_problem_type():
    """Creates a problem type while validating code range and scope consistency."""
    problem_type_service = ProblemTypeService()
    try:
        problem_type = problem_type_service.create_problem_type(request.form, current_user)
    except (PermissionError, ValueError) as exc:
        if isinstance(exc, PermissionError):
            abort(403)
        flash(work_message(exc), "error")
        return (
            render_template(
                "problem_types/new.html",
                scopes=ProblemScope, **_form_options(),
                form_data=request.form,
            ),
            400,
        )

    flash(f"Tipo de problema criado: {problem_type.code}", "success")
    return redirect(url_for("problem_types.list_problem_types"))


@problem_types_bp.get("/<int:problem_type_id>/edit")
@permissao_requerida(can_manage_problem_types)
def edit_problem_type(problem_type_id: int):
    """Shows the edit form. Code and scope stay read-only to preserve statistics."""
    problem_type_service = ProblemTypeService()
    problem_type = _get_problem_type_or_404(problem_type_service, problem_type_id)
    return render_template("problem_types/edit.html", problem_type=problem_type, **_form_options())


@problem_types_bp.post("/<int:problem_type_id>/edit")
@permissao_requerida(can_manage_problem_types)
def update_problem_type(problem_type_id: int):
    """Updates only name and description; code and scope are immutable by design."""
    problem_type_service = ProblemTypeService()
    problem_type = _get_problem_type_or_404(problem_type_service, problem_type_id)
    try:
        problem_type_service.update_problem_type(problem_type, request.form, current_user)
    except (PermissionError, ValueError) as exc:
        if isinstance(exc, PermissionError):
            abort(403)
        flash(work_message(exc), "error")
        return (
            render_template(
                "problem_types/edit.html",
                problem_type=problem_type,
                form_data=request.form,
                **_form_options(),
            ),
            400,
        )

    flash("Tipo de problema atualizado.", "success")
    return redirect(url_for("problem_types.list_problem_types"))


@problem_types_bp.post("/<int:problem_type_id>/status")
@permissao_requerida(can_manage_problem_types)
def update_problem_type_status(problem_type_id: int):
    """Soft-disables or reactivates a classification without deleting historical meaning."""
    problem_type_service = ProblemTypeService()
    problem_type = _get_problem_type_or_404(problem_type_service, problem_type_id)
    if request.form.get('active') not in ('true', 'false'):
        abort(400)
    try:
        problem_type_service.set_problem_type_status(problem_type, request.form.get('active') == 'true', current_user)
    except PermissionError:
        abort(403)
    except ValueError as exc:
        flash(work_message(exc), "error")
        return redirect(url_for("problem_types.list_problem_types"))
    flash("Situação do tipo de problema atualizada.", "success")
    return redirect(url_for("problem_types.list_problem_types"))


def _get_problem_type_or_404(problem_type_service: ProblemTypeService, problem_type_id: int):
    try:
        return problem_type_service.get_problem_type(problem_type_id)
    except LookupError:
        abort(404)


def _form_options():
    pairs = {(p['componente'], p['acao']) for row in SERVICE_CATALOG for p in row[4]}
    return {'behaviors': ServiceBehavior, 'pair_options': sorted(pairs)}
