from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user

from app.controllers.internal_work import work_message

from app.controllers.form_flags import read_explicit_flag
from app.security.decorators import permissao_requerida
from app.security.permissions import (
    can_manage_laboratories,
    can_view_asset_allocations,
    can_view_laboratories,
)
from app.services.inventory_service import InventoryService

laboratories_bp = Blueprint("laboratories", __name__, url_prefix="/laboratories")


@laboratories_bp.get("")
@permissao_requerida(can_view_laboratories)
def list_laboratories():
    """Internal laboratory list for authenticated users."""
    return _render_laboratory_list(InventoryService())


@laboratories_bp.get("/new")
@permissao_requerida(can_manage_laboratories)
def new_laboratory():
    """Shows the internal laboratory creation form."""
    return render_template("laboratories/new.html")


@laboratories_bp.post("/new")
@permissao_requerida(can_manage_laboratories)
def create_laboratory():
    """Creates an institutional laboratory through the inventory service."""
    inventory_service = InventoryService()
    try:
        laboratory = inventory_service.create_laboratory(request.form, current_user)
    except PermissionError:
        abort(403)
    except ValueError as exc:
        flash(work_message(exc), "error")
        return render_template("laboratories/new.html"), 400

    flash(f"Laboratório criado: {laboratory.code}", "success")
    return redirect(url_for("laboratories.list_laboratories"))


@laboratories_bp.get("/<int:laboratory_id>/edit")
@permissao_requerida(can_manage_laboratories)
def edit_laboratory(laboratory_id: int):
    """Shows the internal laboratory edition form."""
    inventory_service = InventoryService()
    laboratory = _get_laboratory_or_404(inventory_service, laboratory_id)
    return render_template("laboratories/edit.html", laboratory=laboratory)


@laboratories_bp.post("/<int:laboratory_id>/edit")
@permissao_requerida(can_manage_laboratories)
def update_laboratory(laboratory_id: int):
    """Updates laboratory data without touching future workstation relations."""
    inventory_service = InventoryService()
    laboratory = _get_laboratory_or_404(inventory_service, laboratory_id)
    try:
        inventory_service.update_laboratory(laboratory, request.form, current_user)
    except PermissionError:
        abort(403)
    except ValueError as exc:
        flash(work_message(exc), "error")
        return render_template("laboratories/edit.html", laboratory=laboratory), 400

    flash("Laboratório atualizado.", "success")
    return redirect(url_for("laboratories.list_laboratories"))


@laboratories_bp.post("/<int:laboratory_id>/status")
@permissao_requerida(can_manage_laboratories)
def update_laboratory_status(laboratory_id: int):
    """Deactivates or reactivates a laboratory; the record is always kept."""
    inventory_service = InventoryService()
    laboratory = _get_laboratory_or_404(inventory_service, laboratory_id)
    try:
        active = read_explicit_flag(request.form, "active", InventoryService.INVALID_ACTIVITY_MESSAGE)
        inventory_service.set_laboratory_status(laboratory, active, current_user)
    except PermissionError:
        abort(403)
    except ValueError as exc:
        flash(work_message(exc), "error")
        return _render_laboratory_list(inventory_service), 400
    flash("Situação do laboratório atualizada.", "success")
    return redirect(url_for("laboratories.list_laboratories"))


@laboratories_bp.get("/<int:laboratory_id>/map")
@permissao_requerida(can_view_laboratories)
def internal_laboratory_map(laboratory_id: int):
    """Show workstation positions and actions within the viewer’s permissions."""
    inventory_service = InventoryService()
    laboratory = _get_laboratory_or_404(inventory_service, laboratory_id)
    return render_template(
        "laboratories/map.html",
        laboratory=laboratory,
        workstations=inventory_service.list_workstations_by_laboratory(
            laboratory, include_bindings=can_view_asset_allocations(current_user),
        ),
        columns=inventory_service.WORKSTATION_MAP_COLUMNS,
        reported_station_ids=inventory_service.list_workstation_ids_with_open_problems(laboratory),
        can_manage_laboratories=can_manage_laboratories(current_user),
    )


def _render_laboratory_list(inventory_service: InventoryService):
    return render_template(
        "laboratories/list.html",
        laboratories=inventory_service.list_laboratories(),
        can_manage_laboratories=can_manage_laboratories(current_user),
    )


def _get_laboratory_or_404(inventory_service: InventoryService, laboratory_id: int):
    try:
        return inventory_service.get_laboratory(laboratory_id)
    except LookupError:
        abort(404)
