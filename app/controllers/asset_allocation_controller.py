from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user

from app.controllers.internal_work import work_message

from app.domain.enums import OperationalStatus
from app.security.decorators import permissao_requerida
from app.security.permissions import can_manage_asset_allocations, can_view_asset_allocations
from app.services.allocation_errors import AllocationConflictError
from app.services.inventory_service import InventoryService

# ROTAS DA MOVIMENTAÇÃO: alocar e retirar gabinete e monitor de uma estação. Cada rota chama o InventoryService.
asset_allocations_bp = Blueprint("asset_allocations", __name__, url_prefix="/workstations")

# Status permitidos na retirada.
UNASSIGNMENT_STATUSES = (
    OperationalStatus.FUNCIONAL_DESALOCADO,
    OperationalStatus.EM_MANUTENCAO,
    OperationalStatus.DESATIVADO,
)
UNASSIGNMENT_ACTIONS = {"case-unassign", "monitor-unassign"}
INVALID_ALLOCATION_ID = "A valid expected allocation ID is required."


# Tela: ativos da estação, disponíveis para alocar e histórico de movimentações.
@asset_allocations_bp.get("/<int:workstation_id>/assets")
@permissao_requerida(can_view_asset_allocations)
def show_workstation_assets(workstation_id: int):
    """Shows current workstation assets and allocation history."""
    inventory_service = InventoryService()
    workstation = _get_workstation_or_404(inventory_service, workstation_id)
    return _render_assets_page(inventory_service, workstation)


# ALOCA O GABINETE. Chama InventoryService.assign_computer_case_to_workstation.
@asset_allocations_bp.post("/<int:workstation_id>/computer-case")
@permissao_requerida(can_manage_asset_allocations)
def assign_computer_case(workstation_id: int):
    """Assigns an available computer case to an empty workstation slot."""
    inventory_service = InventoryService()
    workstation = _get_workstation_or_404(inventory_service, workstation_id)
    computer_case = _get_computer_case_or_404(inventory_service, request.form.get("computer_case_id"))
    try:
        inventory_service.assign_computer_case_to_workstation(
            computer_case,
            workstation,
            current_user,
            request.form,
        )
    except PermissionError:
        abort(403)
    except ValueError as exc:
        return _render_allocation_error(inventory_service, workstation, "case-assign", exc)

    flash("Gabinete vinculado à estação.", "success")
    return redirect(url_for("asset_allocations.show_workstation_assets", workstation_id=workstation.id))


# RETIRA O GABINETE. Chama InventoryService.unassign_computer_case_from_workstation.
@asset_allocations_bp.post("/<int:workstation_id>/computer-case/unassign")
@permissao_requerida(can_manage_asset_allocations)
def unassign_computer_case(workstation_id: int):
    """Unassigns the current computer case and closes its active allocation."""
    inventory_service = InventoryService()
    workstation = _get_workstation_or_404(inventory_service, workstation_id)
    expected_allocation_id = None
    try:
        expected_allocation_id = _get_expected_allocation_id()
        inventory_service.unassign_computer_case_from_workstation(
            workstation,
            current_user,
            request.form,
            expected_allocation_id=expected_allocation_id,
        )
    except PermissionError:
        abort(403)
    except ValueError as exc:
        return _render_allocation_error(
            inventory_service, workstation, "case-unassign", exc,
            expected_allocation_id=expected_allocation_id,
        )

    flash("Gabinete desvinculado da estação.", "success")
    return redirect(url_for("asset_allocations.show_workstation_assets", workstation_id=workstation.id))


# ALOCA O MONITOR. Chama InventoryService.assign_monitor_to_workstation.
@asset_allocations_bp.post("/<int:workstation_id>/monitor")
@permissao_requerida(can_manage_asset_allocations)
def assign_monitor(workstation_id: int):
    """Assigns an available monitor to an empty workstation slot."""
    inventory_service = InventoryService()
    workstation = _get_workstation_or_404(inventory_service, workstation_id)
    monitor = _get_monitor_or_404(inventory_service, request.form.get("monitor_id"))
    try:
        inventory_service.assign_monitor_to_workstation(
            monitor,
            workstation,
            current_user,
            request.form,
        )
    except PermissionError:
        abort(403)
    except ValueError as exc:
        return _render_allocation_error(inventory_service, workstation, "monitor-assign", exc)

    flash("Monitor vinculado à estação.", "success")
    return redirect(url_for("asset_allocations.show_workstation_assets", workstation_id=workstation.id))


# RETIRA O MONITOR. Chama InventoryService.unassign_monitor_from_workstation.
@asset_allocations_bp.post("/<int:workstation_id>/monitor/unassign")
@permissao_requerida(can_manage_asset_allocations)
def unassign_monitor(workstation_id: int):
    """Unassigns the current monitor and closes its active allocation."""
    inventory_service = InventoryService()
    workstation = _get_workstation_or_404(inventory_service, workstation_id)
    expected_allocation_id = None
    try:
        expected_allocation_id = _get_expected_allocation_id()
        inventory_service.unassign_monitor_from_workstation(
            workstation,
            current_user,
            request.form,
            expected_allocation_id=expected_allocation_id,
        )
    except PermissionError:
        abort(403)
    except ValueError as exc:
        return _render_allocation_error(
            inventory_service, workstation, "monitor-unassign", exc,
            expected_allocation_id=expected_allocation_id,
        )

    flash("Monitor desvinculado da estação.", "success")
    return redirect(url_for("asset_allocations.show_workstation_assets", workstation_id=workstation.id))


# Lê o id da alocação que estava na tela (para detectar mudança feita por outra pessoa).
def _get_expected_allocation_id() -> int:
    values = request.form.getlist("expected_allocation_id")
    if len(values) != 1 or not values[0].isascii() or not values[0].isdecimal():
        raise ValueError(INVALID_ALLOCATION_ID)
    try:
        allocation_id = int(values[0])
    except ValueError:
        raise ValueError(INVALID_ALLOCATION_ID) from None
    if allocation_id <= 0:
        raise ValueError(INVALID_ALLOCATION_ID)
    return allocation_id


# Se a alocação mudou no meio, recarrega a tela com aviso.
def _redirect_unassignment_conflict(workstation_id: int):
    flash("O vínculo mudou. Confira os equipamentos na página recarregada antes de tentar novamente.", "error")
    return redirect(url_for("asset_allocations.show_workstation_assets", workstation_id=workstation_id), code=303)


# Mostra a tela de ativos com o erro da operação.
def _render_allocation_error(inventory_service, workstation, action, error, *, expected_allocation_id=None):
    if isinstance(error, AllocationConflictError):
        if action in UNASSIGNMENT_ACTIONS:
            return _redirect_unassignment_conflict(workstation.id)
        flash("O vínculo mudou durante a operação. Confira os equipamentos e tente novamente.", "error")
        return _render_assets_page(inventory_service, workstation), 400

    descriptions = {
        "Movement reason is required.": "Informe o motivo da movimentação.",
        "Movement reason must have at most 255 characters.": "O motivo da movimentação deve ter no máximo 255 caracteres.",
        "Inactive workstations cannot receive assets.": "Estações arquivadas ou inativas não podem receber equipamentos.",
        "Inactive laboratories cannot receive assets.": "Laboratórios inativos não podem receber equipamentos.",
        "Workstation already has a computer case.": "A estação já tem um gabinete vinculado.",
        "Workstation already has a monitor.": "A estação já tem um monitor vinculado.",
        "Workstation has no computer case.": "A estação está sem gabinete vinculado.",
        "Workstation has no monitor.": "A estação está sem monitor vinculado.",
        "Computer case already has an active allocation.": "O gabinete já tem um vínculo ativo.",
        "Monitor already has an active allocation.": "O monitor já tem um vínculo ativo.",
        "Active computer case allocation not found.": "Não foi encontrado um vínculo ativo para o gabinete.",
        "Active monitor allocation not found.": "Não foi encontrado um vínculo ativo para o monitor.",
        "Invalid operational status.": "Selecione uma situação válida.",
        "Invalid unassignment status.": "Selecione uma situação válida após a retirada.",
        INVALID_ALLOCATION_ID: "Recarregue a página e confira o vínculo antes de confirmar a retirada.",
        "Only unassigned functional computer cases can be assigned.": "Selecione um gabinete funcional e desalocado.",
        "Only unassigned functional monitors can be assigned.": "Selecione um monitor funcional e desalocado.",
    }
    keep_form = action not in UNASSIGNMENT_ACTIONS or expected_allocation_id is not None
    return _render_assets_page(
        inventory_service, workstation, failed_action=action if keep_form else None,
        form_data=request.form if keep_form else None,
        error_message=descriptions.get(str(error)) or work_message(error),
        expected_allocation_id=expected_allocation_id,
    )


# Monta a tela de ativos da estação.
def _render_assets_page(
    inventory_service: InventoryService, workstation, *, failed_action=None, form_data=None,
    error_message=None, expected_allocation_id=None,
):
    can_edit = can_manage_asset_allocations(current_user)
    # New allocations are blocked in an archived station and in any station of
    # an inactive laboratory; withdrawal and history remain available.
    accepts_assets = workstation.active and workstation.laboratory.active
    computer_case_history = inventory_service.list_workstation_computer_case_allocations(workstation)
    monitor_history = inventory_service.list_workstation_monitor_allocations(workstation)
    case_active_allocation_id = next((
        record.id for record in computer_case_history
        if record.end_at is None and record.computer_case_id == workstation.current_computer_case_id
    ), None)
    monitor_active_allocation_id = next((
        record.id for record in monitor_history
        if record.end_at is None and record.monitor_id == workstation.current_monitor_id
    ), None)
    if expected_allocation_id is not None:
        current_id = case_active_allocation_id if failed_action == "case-unassign" else monitor_active_allocation_id
        # A different movement may have become visible after a validation error.
        # Never put its identity in a retry form carrying the older reason.
        if current_id != expected_allocation_id:
            return _redirect_unassignment_conflict(workstation.id)
    if error_message is not None:
        flash(error_message, "error")

    page = render_template(
        "asset_allocations/detail.html",
        workstation=workstation,
        available_computer_cases=inventory_service.list_available_computer_cases()
        if can_edit and accepts_assets and workstation.current_computer_case_id is None else [],
        available_monitors=inventory_service.list_available_monitors()
        if can_edit and accepts_assets and workstation.current_monitor_id is None else [],
        computer_case_history=computer_case_history,
        monitor_history=monitor_history,
        case_active_allocation_id=case_active_allocation_id,
        monitor_active_allocation_id=monitor_active_allocation_id,
        unassignment_statuses=UNASSIGNMENT_STATUSES,
        failed_action=failed_action,
        form_data=form_data,
    )
    return (page, 400) if error_message is not None else page


# Busca a estação ou responde 404.
def _get_workstation_or_404(inventory_service: InventoryService, workstation_id: int):
    try:
        return inventory_service.get_workstation(workstation_id)
    except LookupError:
        abort(404)


# Busca o gabinete ou responde 404.
def _get_computer_case_or_404(inventory_service: InventoryService, computer_case_id):
    try:
        return inventory_service.get_computer_case(int(computer_case_id))
    except (LookupError, TypeError, ValueError):
        abort(404)


# Busca o monitor ou responde 404.
def _get_monitor_or_404(inventory_service: InventoryService, monitor_id):
    try:
        return inventory_service.get_monitor(int(monitor_id))
    except (LookupError, TypeError, ValueError):
        abort(404)
