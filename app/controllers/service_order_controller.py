from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user

from app.domain.enums import MaintenanceType, ServiceOrderStatus, ServiceOrderTargetType
from app.security.decorators import permissao_requerida
from app.security.permissions import can_manage_service_orders, can_view_service_orders
from app.services.service_order_service import ServiceOrderService
from app.services.ticket_service import TicketService

service_orders_bp = Blueprint("service_orders", __name__, url_prefix="/service-orders")


@service_orders_bp.get("")
@permissao_requerida(can_view_service_orders)
def list_service_orders():
    """Internal queue of technical service orders."""
    service = ServiceOrderService()
    return render_template(
        "service_orders/list.html",
        service_orders=service.list_service_orders(request.args),
        statuses=ServiceOrderStatus,
    )


@service_orders_bp.get("/new")
@permissao_requerida(can_manage_service_orders)
def new_service_order():
    """Standalone OS form for planned or preventive technical work."""
    return _render_form()


@service_orders_bp.post("/new")
@permissao_requerida(can_manage_service_orders)
def create_service_order():
    """Creates a standalone OS without a ticket."""
    service = ServiceOrderService()
    try:
        service_order = service.create_standalone(current_user, request.form)
    except (PermissionError, ValueError) as exc:
        flash(str(exc), "error")
        return _render_form(form_data=request.form), 400

    flash("Service order created successfully.", "success")
    return redirect(url_for("service_orders.show_service_order", service_order_id=service_order.id))


@service_orders_bp.get("/tickets/<int:ticket_id>/new")
@permissao_requerida(can_manage_service_orders)
def new_service_order_for_ticket(ticket_id: int):
    """OS form preloaded from a ticket context."""
    ticket_service = TicketService()
    ticket = _get_ticket_or_404(ticket_service, ticket_id)
    return _render_form(ticket=ticket)


@service_orders_bp.post("/tickets/<int:ticket_id>/new")
@permissao_requerida(can_manage_service_orders)
def create_service_order_for_ticket(ticket_id: int):
    """Creates an OS linked to a ticket and updates ticket handling state."""
    ticket_service = TicketService()
    service_order_service = ServiceOrderService()
    ticket = _get_ticket_or_404(ticket_service, ticket_id)
    try:
        service_order = service_order_service.create_for_ticket(ticket, current_user, request.form)
    except (PermissionError, ValueError) as exc:
        flash(str(exc), "error")
        return _render_form(ticket=ticket, form_data=request.form), 400

    flash("Service order created for ticket.", "success")
    return redirect(url_for("service_orders.show_service_order", service_order_id=service_order.id))


@service_orders_bp.get("/<int:service_order_id>")
@permissao_requerida(can_view_service_orders)
def show_service_order(service_order_id: int):
    """Internal details of a service order and its current lifecycle actions."""
    service = ServiceOrderService()
    service_order = _get_service_order_or_404(service, service_order_id)
    return render_template(
        "service_orders/detail.html",
        service_order=service_order,
        statuses=ServiceOrderStatus,
        can_manage=can_manage_service_orders(current_user),
    )


@service_orders_bp.get("/<int:service_order_id>/edit")
@permissao_requerida(can_manage_service_orders)
def edit_service_order(service_order_id: int):
    """Form for updating diagnosis, performed service, and notes before closing."""
    service = ServiceOrderService()
    service_order = _get_service_order_or_404(service, service_order_id)
    return render_template("service_orders/edit.html", service_order=service_order)


@service_orders_bp.post("/<int:service_order_id>/edit")
@permissao_requerida(can_manage_service_orders)
def update_service_order(service_order_id: int):
    """Updates non-final technical narrative fields."""
    service = ServiceOrderService()
    service_order = _get_service_order_or_404(service, service_order_id)
    try:
        service.update_service_order(service_order, request.form)
    except ValueError as exc:
        flash(str(exc), "error")
        return render_template("service_orders/edit.html", service_order=service_order), 400

    flash("Service order updated successfully.", "success")
    return redirect(url_for("service_orders.show_service_order", service_order_id=service_order.id))


@service_orders_bp.post("/<int:service_order_id>/status")
@permissao_requerida(can_manage_service_orders)
def change_service_order_status(service_order_id: int):
    """Changes non-final OS status while keeping final actions explicit."""
    service = ServiceOrderService()
    service_order = _get_service_order_or_404(service, service_order_id)
    try:
        service.change_status(
            service_order,
            request.form.get("status", ""),
            current_user,
            request.form.get("reason", ""),
        )
    except (PermissionError, ValueError) as exc:
        flash(str(exc), "error")
        return redirect(url_for("service_orders.show_service_order", service_order_id=service_order.id))

    flash("Service order status updated successfully.", "success")
    return redirect(url_for("service_orders.show_service_order", service_order_id=service_order.id))


@service_orders_bp.post("/<int:service_order_id>/finish")
@permissao_requerida(can_manage_service_orders)
def finish_service_order(service_order_id: int):
    """Finalizes an OS and resolves the ticket when no active OS remains."""
    service = ServiceOrderService()
    service_order = _get_service_order_or_404(service, service_order_id)
    try:
        service.finish_service_order(service_order, current_user, request.form)
    except (PermissionError, ValueError) as exc:
        flash(str(exc), "error")
        return redirect(url_for("service_orders.show_service_order", service_order_id=service_order.id))

    flash("Service order finished successfully.", "success")
    return redirect(url_for("service_orders.show_service_order", service_order_id=service_order.id))


@service_orders_bp.post("/<int:service_order_id>/cancel")
@permissao_requerida(can_manage_service_orders)
def cancel_service_order(service_order_id: int):
    """Cancels an OS and reopens the ticket when it has no active OS left."""
    service = ServiceOrderService()
    service_order = _get_service_order_or_404(service, service_order_id)
    try:
        service.cancel_service_order(service_order, current_user, request.form.get("reason", ""))
    except (PermissionError, ValueError) as exc:
        flash(str(exc), "error")
        return redirect(url_for("service_orders.show_service_order", service_order_id=service_order.id))

    flash("Service order canceled successfully.", "success")
    return redirect(url_for("service_orders.show_service_order", service_order_id=service_order.id))


def _render_form(ticket=None, form_data=None):
    return render_template(
        "service_orders/form.html",
        ticket=ticket,
        form_data=form_data,
        target_types=ServiceOrderTargetType,
        maintenance_types=MaintenanceType,
    )


def _get_ticket_or_404(ticket_service: TicketService, ticket_id: int):
    try:
        return ticket_service.get_ticket(ticket_id)
    except LookupError:
        abort(404)


def _get_service_order_or_404(service: ServiceOrderService, service_order_id: int):
    try:
        return service.get_service_order(service_order_id)
    except LookupError:
        abort(404)
