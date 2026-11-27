from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user

from app.controllers.internal_work import work_message

from app.controllers.form_flags import read_explicit_flag
from app.security.decorators import permissao_requerida
from app.security.permissions import (
    can_manage_workstations,
    can_view_asset_allocations,
    can_view_workstations,
)
from app.services.allocation_errors import WorkstationOccupiedError
from app.services.inventory_service import InventoryService

workstations_bp = Blueprint("workstations", __name__)


@workstations_bp.get("/laboratories/<int:laboratory_id>/workstations")
@permissao_requerida(can_view_workstations)
def list_workstations(laboratory_id: int):
    """Internal workstation list scoped to a laboratory."""
    inventory_service = InventoryService()
    laboratory = _get_laboratory_or_404(inventory_service, laboratory_id)
    return _render_workstation_list(inventory_service, laboratory)


@workstations_bp.get("/laboratories/<int:laboratory_id>/workstations/new")
@permissao_requerida(can_manage_workstations)
def new_workstation(laboratory_id: int):
    """Shows the workstation creation form for a laboratory."""
    inventory_service = InventoryService()
    laboratory = _get_laboratory_or_404(inventory_service, laboratory_id)
    return render_template("workstations/new.html", laboratory=laboratory)


@workstations_bp.post("/laboratories/<int:laboratory_id>/workstations/new")
@permissao_requerida(can_manage_workstations)
def create_workstation(laboratory_id: int):
    """Creates a fixed workstation position inside a laboratory."""
    inventory_service = InventoryService()
    laboratory = _get_laboratory_or_404(inventory_service, laboratory_id)
    try:
        workstation = inventory_service.create_workstation(laboratory, request.form, current_user)
    except PermissionError:
        abort(403)
    except ValueError as exc:
        flash(work_message(exc), "error")
        return render_template("workstations/new.html", laboratory=laboratory), 400

    flash(f"Estação criada: {workstation.code}", "success")
    return redirect(url_for("workstations.list_workstations", laboratory_id=laboratory.id))


@workstations_bp.get("/workstations/<int:workstation_id>/edit")
@permissao_requerida(can_manage_workstations)
def edit_workstation(workstation_id: int):
    """Shows the edition form for a workstation."""
    inventory_service = InventoryService()
    workstation = _get_workstation_or_404(inventory_service, workstation_id)
    return render_template("workstations/edit.html", workstation=workstation)


@workstations_bp.post("/workstations/<int:workstation_id>/edit")
@permissao_requerida(can_manage_workstations)
def update_workstation(workstation_id: int):
    """Updates workstation code and map position without touching future assets."""
    inventory_service = InventoryService()
    workstation = _get_workstation_or_404(inventory_service, workstation_id)
    try:
        inventory_service.update_workstation(workstation, request.form, current_user)
    except PermissionError:
        abort(403)
    except ValueError as exc:
        flash(work_message(exc), "error")
        return render_template("workstations/edit.html", workstation=workstation), 400

    flash("Estação atualizada.", "success")
    return redirect(url_for("workstations.list_workstations", laboratory_id=workstation.laboratory_id))


@workstations_bp.post("/workstations/<int:workstation_id>/status")
@permissao_requerida(can_manage_workstations)
def update_workstation_status(workstation_id: int):
    """Archives or reactivates a workstation; the record is always kept."""
    inventory_service = InventoryService()
    workstation = _get_workstation_or_404(inventory_service, workstation_id)
    try:
        active = read_explicit_flag(request.form, "active", InventoryService.INVALID_ACTIVITY_MESSAGE)
        inventory_service.set_workstation_status(workstation, active, current_user)
    except PermissionError:
        abort(403)
    except WorkstationOccupiedError as exc:
        # Well-formed request refused by the current state: nothing was written.
        flash(work_message(exc), "error")
        return _render_workstation_list(inventory_service, workstation.laboratory), 409
    except ValueError as exc:
        flash(work_message(exc), "error")
        return _render_workstation_list(inventory_service, workstation.laboratory), 400
    flash("Situação da estação atualizada.", "success")
    return redirect(url_for("workstations.list_workstations", laboratory_id=workstation.laboratory_id))


def _render_workstation_list(inventory_service: InventoryService, laboratory):
    return render_template(
        "workstations/list.html",
        laboratory=laboratory,
        workstations=inventory_service.list_workstations_by_laboratory(
            laboratory, include_bindings=can_view_asset_allocations(current_user),
        ),
        columns=inventory_service.WORKSTATION_MAP_COLUMNS,
        can_manage_workstations=can_manage_workstations(current_user),
    )


def _get_laboratory_or_404(inventory_service: InventoryService, laboratory_id: int):
    try:
        return inventory_service.get_laboratory(laboratory_id)
    except LookupError:
        abort(404)


def _get_workstation_or_404(inventory_service: InventoryService, workstation_id: int):
    try:
        return inventory_service.get_workstation(workstation_id)
    except LookupError:
        abort(404)
