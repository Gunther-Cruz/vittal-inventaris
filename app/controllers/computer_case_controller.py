from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user

from app.controllers.collection_controller import can_access_receipts
from app.controllers.internal_work import work_message

from app.domain.enums import OperationalStatus
from app.security.decorators import permissao_requerida
from app.security.permissions import can_manage_computer_cases, can_view_computer_cases
from app.services.inventory_service import InventoryService
from app.services.computer_case_history_service import ComputerCaseHistoryService
from app.repositories.asset_disposal_repository import AssetDisposalRepository
from app.services.asset_disposal_service import AssetDisposalService, DisposedAssetError

computer_cases_bp = Blueprint("computer_cases", __name__, url_prefix="/computer-cases")


@computer_cases_bp.get("")
@permissao_requerida(can_view_computer_cases)
def list_computer_cases():
    """Lists computer cases for authenticated inventory users."""
    inventory_service = InventoryService()
    asset_tag = request.args.get("asset_tag")
    disposal_repository = AssetDisposalRepository()
    if asset_tag is None:
        computer_cases = inventory_service.list_computer_cases()
        disposed_ids = disposal_repository.disposed_ids("COMPUTER_CASE")
    else:
        asset = inventory_service.find_computer_case_by_asset_tag(asset_tag) if asset_tag.strip() else None
        computer_cases = [asset] if asset else []
        disposed_ids = {asset.id} if asset and disposal_repository.find("COMPUTER_CASE", asset.id) else set()

    locations, confirmed_summaries = inventory_service.get_computer_case_list_details(computer_cases)
    return render_template(
        "computer_cases/list.html",
        locations=locations,
        confirmed_summaries=confirmed_summaries,
        computer_cases=computer_cases,
        disposed_ids=disposed_ids,
        asset_tag=asset_tag,
    )


@computer_cases_bp.get("/new")
@permissao_requerida(can_manage_computer_cases)
def new_computer_case():
    """Explain collection-based registration; there is no direct creation form."""
    return render_template(
        "computer_cases/new.html",
        statuses=OperationalStatus,
    )


@computer_cases_bp.post("/new")
@permissao_requerida(can_manage_computer_cases)
def create_computer_case():
    """Reject legacy direct creation through the guarded inventory service."""
    inventory_service = InventoryService()
    try:
        computer_case = inventory_service.create_computer_case(request.form)
    except ValueError as exc:
        flash(work_message(exc), "error")
        return (
            render_template(
                "computer_cases/new.html",
                statuses=OperationalStatus,
                form_data=request.form,
            ),
            400,
        )

    flash(f"Gabinete criado: {computer_case.asset_tag}", "success")
    return redirect(url_for("computer_cases.list_computer_cases"))


@computer_cases_bp.get("/<int:computer_case_id>")
@permissao_requerida(can_view_computer_cases)
def show_computer_case(computer_case_id: int):
    """Shows the complete technical record of a computer case."""
    inventory_service = InventoryService()
    computer_case = _get_computer_case_or_404(inventory_service, computer_case_id)
    return render_template(
        "computer_cases/detail.html",
        computer_case=computer_case,
        allocation_history=inventory_service.list_computer_case_allocations(computer_case),
        configuration_details=inventory_service.get_computer_case_configuration_details(computer_case),
        has_pending_review=(
            can_access_receipts(current_user) and inventory_service.has_pending_computer_case_review(computer_case)
        ),
        disposal=AssetDisposalRepository().find('COMPUTER_CASE', computer_case.id),
        disposal_url=url_for('computer_cases.dispose_computer_case', computer_case_id=computer_case.id),
        can_dispose=can_manage_computer_cases(current_user) and current_user.ativo,
    )


@computer_cases_bp.get("/<int:computer_case_id>/history")
@permissao_requerida(can_view_computer_cases)
def case_history(computer_case_id: int):
    try:
        history = ComputerCaseHistoryService().history(computer_case_id, current_user, request.args)
    except PermissionError:
        abort(403)
    except LookupError:
        abort(404)
    return render_template("computer_cases/history.html", history=history), 400 if history.error else 200


@computer_cases_bp.post('/<int:computer_case_id>/dispose')
@permissao_requerida(can_manage_computer_cases)
def dispose_computer_case(computer_case_id):
    if set(request.form) - {'csrf_token', 'reason'} or len(request.form.getlist('reason')) != 1:
        abort(400)
    try:
        AssetDisposalService().dispose('COMPUTER_CASE', computer_case_id, current_user, request.form['reason'])
    except PermissionError:
        abort(403)
    except LookupError:
        abort(404)
    except ValueError as error:
        flash(work_message(error), 'error')
    else:
        flash('Baixa patrimonial registrada. Consulte o histórico do gabinete.', 'success')
    return redirect(url_for('computer_cases.show_computer_case', computer_case_id=computer_case_id))


@computer_cases_bp.get("/<int:computer_case_id>/edit")
@permissao_requerida(can_manage_computer_cases)
def edit_computer_case(computer_case_id: int):
    """Show only the administrative fields retained after the registration cut."""
    inventory_service = InventoryService()
    computer_case = _get_computer_case_or_404(inventory_service, computer_case_id)
    if AssetDisposalRepository().find('COMPUTER_CASE', computer_case.id) is not None:
        return redirect(url_for('computer_cases.show_computer_case', computer_case_id=computer_case.id))
    return render_template(
        "computer_cases/edit.html",
        computer_case=computer_case,
        administrative_only=True,
        asset_assigned=computer_case.id in inventory_service.list_assigned_computer_case_ids(),
        statuses=OperationalStatus,
    )


@computer_cases_bp.post("/<int:computer_case_id>/edit")
@permissao_requerida(can_manage_computer_cases)
def update_computer_case(computer_case_id: int):
    """Updates inventory data while future technical changes remain reserved for service orders."""
    inventory_service = InventoryService()
    computer_case = _get_computer_case_or_404(inventory_service, computer_case_id)
    try:
        inventory_service.update_computer_case(computer_case, request.form, current_user)
    except PermissionError:
        abort(403)
    except DisposedAssetError as error:
        flash(work_message(error), 'error')
        return redirect(url_for('computer_cases.show_computer_case', computer_case_id=computer_case_id))
    except ValueError as exc:
        flash(work_message(exc), "error")
        return (
            render_template(
                "computer_cases/edit.html",
                computer_case=computer_case,
                administrative_only=True,
                asset_assigned=computer_case.id in inventory_service.list_assigned_computer_case_ids(),
                statuses=OperationalStatus,
                form_data=request.form,
            ),
            400,
        )

    flash("Gabinete atualizado.", "success")
    return redirect(url_for("computer_cases.show_computer_case", computer_case_id=computer_case.id))


@computer_cases_bp.post("/<int:computer_case_id>/status")
@permissao_requerida(can_manage_computer_cases)
def update_computer_case_status(computer_case_id: int):
    """Changes the operational status without moving the asset between workstations."""
    inventory_service = InventoryService()
    computer_case = _get_computer_case_or_404(inventory_service, computer_case_id)
    try:
        inventory_service.set_computer_case_status(
            computer_case,
            request.form.get("operational_status", ""),
        )
    except ValueError as exc:
        flash(work_message(exc), "error")
        return redirect(url_for("computer_cases.list_computer_cases"))

    flash("Situação do gabinete atualizada.", "success")
    return redirect(url_for("computer_cases.list_computer_cases"))


def _get_computer_case_or_404(
    inventory_service: InventoryService,
    computer_case_id: int,
):
    try:
        return inventory_service.get_computer_case(computer_case_id)
    except LookupError:
        abort(404)
