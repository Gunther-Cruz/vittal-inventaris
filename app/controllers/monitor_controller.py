from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user

from app.controllers.internal_work import work_message

from app.domain.enums import DisplayConnection, OperationalStatus
from app.security.decorators import permissao_requerida
from app.security.permissions import can_manage_monitors, can_view_monitors
from app.services.asset_field_errors import AssetFieldError
from app.services.inventory_service import InventoryService
from app.repositories.asset_disposal_repository import AssetDisposalRepository
from app.services.asset_disposal_service import AssetDisposalService, DisposedAssetError

monitors_bp = Blueprint("monitors", __name__, url_prefix="/monitors")


@monitors_bp.get("")
@permissao_requerida(can_view_monitors)
def list_monitors():
    """Lists monitors for authenticated inventory users."""
    inventory_service = InventoryService()
    return render_template(
        "monitors/list.html",
        monitors=inventory_service.list_monitors(),
        assigned_monitor_ids=inventory_service.list_assigned_monitor_ids(),
        disposed_ids=AssetDisposalRepository().disposed_ids('MONITOR'),
        statuses=OperationalStatus,
    )


@monitors_bp.get("/new")
@permissao_requerida(can_manage_monitors)
def new_monitor():
    """Shows the monitor creation form."""
    return render_template(
        "monitors/new.html",
        statuses=OperationalStatus,
        display_connections=DisplayConnection,
    )


@monitors_bp.post("/new")
@permissao_requerida(can_manage_monitors)
def create_monitor():
    """Registers a new monitor as an independent inventory asset."""
    inventory_service = InventoryService()
    try:
        monitor = inventory_service.create_monitor(request.form, current_user)
    except PermissionError:
        abort(403)
    except ValueError as exc:
        flash(work_message(exc), "error")
        return (
            render_template(
                "monitors/new.html",
                statuses=OperationalStatus,
                display_connections=DisplayConnection,
                form_data=request.form,
                field_errors=_field_errors(exc),
            ),
            400,
        )

    flash(f"Monitor criado: {monitor.asset_tag}", "success")
    return redirect(url_for("monitors.list_monitors"))


@monitors_bp.get("/<int:monitor_id>")
@permissao_requerida(can_view_monitors)
def show_monitor(monitor_id: int):
    """Shows the complete technical record of a monitor."""
    inventory_service = InventoryService()
    monitor = _get_monitor_or_404(inventory_service, monitor_id)
    return render_template(
        "monitors/detail.html",
        monitor=monitor,
        allocation_history=inventory_service.list_monitor_allocations(monitor),
        disposal=AssetDisposalRepository().find('MONITOR', monitor.id),
        disposal_url=url_for('monitors.dispose_monitor', monitor_id=monitor.id),
        can_dispose=can_manage_monitors(current_user) and current_user.ativo,
    )


@monitors_bp.post('/<int:monitor_id>/dispose')
@permissao_requerida(can_manage_monitors)
def dispose_monitor(monitor_id):
    if set(request.form) - {'csrf_token', 'reason'} or len(request.form.getlist('reason')) != 1:
        abort(400)
    try:
        AssetDisposalService().dispose('MONITOR', monitor_id, current_user, request.form['reason'])
    except PermissionError:
        abort(403)
    except LookupError:
        abort(404)
    except ValueError as error:
        flash(work_message(error), 'error')
    else:
        flash('Baixa patrimonial registrada. Consulte o histórico do monitor.', 'success')
    return redirect(url_for('monitors.show_monitor', monitor_id=monitor_id))


@monitors_bp.get("/<int:monitor_id>/edit")
@permissao_requerida(can_manage_monitors)
def edit_monitor(monitor_id: int):
    """Shows the edit form for monitor inventory corrections."""
    inventory_service = InventoryService()
    monitor = _get_monitor_or_404(inventory_service, monitor_id)
    if AssetDisposalRepository().find('MONITOR', monitor.id) is not None:
        return redirect(url_for('monitors.show_monitor', monitor_id=monitor.id))
    return render_template(
        "monitors/edit.html",
        monitor=monitor,
        asset_assigned=monitor.id in inventory_service.list_assigned_monitor_ids(),
        statuses=OperationalStatus,
        display_connections=DisplayConnection,
    )


@monitors_bp.post("/<int:monitor_id>/edit")
@permissao_requerida(can_manage_monitors)
def update_monitor(monitor_id: int):
    """Updates monitor inventory data without binding it to a workstation."""
    inventory_service = InventoryService()
    monitor = _get_monitor_or_404(inventory_service, monitor_id)
    try:
        inventory_service.update_monitor(monitor, request.form, current_user)
    except PermissionError:
        abort(403)
    except DisposedAssetError as error:
        flash(work_message(error), 'error')
        return redirect(url_for('monitors.show_monitor', monitor_id=monitor_id))
    except ValueError as exc:
        flash(work_message(exc), "error")
        return (
            render_template(
                "monitors/edit.html",
                monitor=monitor,
                asset_assigned=monitor.id in inventory_service.list_assigned_monitor_ids(),
                statuses=OperationalStatus,
                display_connections=DisplayConnection,
                form_data=request.form,
                field_errors=_field_errors(exc),
            ),
            400,
        )

    flash("Modelo do monitor atualizado.", "success")
    return redirect(url_for("monitors.show_monitor", monitor_id=monitor.id))


@monitors_bp.post("/<int:monitor_id>/status")
@permissao_requerida(can_manage_monitors)
def update_monitor_status(monitor_id: int):
    """Changes monitor operational status without moving the asset."""
    inventory_service = InventoryService()
    monitor = _get_monitor_or_404(inventory_service, monitor_id)
    try:
        inventory_service.set_monitor_status(
            monitor,
            request.form.get("operational_status", ""),
        )
    except ValueError as exc:
        flash(work_message(exc), "error")
        return redirect(url_for("monitors.list_monitors"))

    flash("Situação do monitor atualizada.", "success")
    return redirect(url_for("monitors.list_monitors"))


def _field_errors(error: ValueError) -> dict[str, str]:
    """Message to show beside the offending field, when the error names one."""
    if isinstance(error, AssetFieldError):
        return {error.field: str(error)}
    return {}


def _get_monitor_or_404(inventory_service: InventoryService, monitor_id: int):
    try:
        return inventory_service.get_monitor(monitor_id)
    except LookupError:
        abort(404)
