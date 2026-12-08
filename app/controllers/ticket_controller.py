from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user

from app.controllers.internal_work import work_message
from app.controllers.list_filters import INVALID_FILTER_STATUS, FilterError, accepted_values, read_filters
from app.domain.enums import TicketScope, TicketStatus
from app.repositories.asset_disposal_repository import AssetDisposalRepository
from app.security.decorators import permissao_requerida
from app.security.permissions import (
    can_assign_tickets,
    can_change_ticket_status_manually,
    can_manage_service_orders,
    can_resolve_tickets,
    can_view_service_orders,
    can_view_tickets,
)
from app.services.service_order_service import ServiceOrderService
from app.services.ticket_service import TicketService

# ROTAS INTERNAS DO CHAMADO (endereços /tickets). Cada rota chama o TicketService.
tickets_bp = Blueprint("tickets", __name__, url_prefix="/tickets")


# Tela: fila de chamados com filtros. Chama TicketService.list_tickets.
@tickets_bp.get("")
@permissao_requerida(can_view_tickets)
def list_tickets():
    """Internal ticket queue for technicians and coordinators."""
    ticket_service = TicketService()
    status_code, filter_error, tickets, filters = 200, None, [], {}
    try:
        filters = read_filters(request.args, {
            "scope": ("Escopo", accepted_values(item.value for item in TicketScope)),
            "status": ("Situação", accepted_values(item.value for item in TicketStatus)),
        })
    except FilterError as error:
        status_code, filter_error = INVALID_FILTER_STATUS, str(error)
    else:
        tickets = ticket_service.list_tickets(filters)
    return render_template(
        "tickets/list.html",
        tickets=tickets,
        filter_error=filter_error,
        selected_scope=filters.get("scope", ""),
        selected_status=filters.get("status", ""),
        statuses=TicketStatus,
        scopes=TicketScope,
        can_assign=can_assign_tickets(current_user),
        can_change_status=can_change_ticket_status_manually(current_user),
    ), status_code


# Tela: detalhe do chamado, com histórico e OS ligadas.
@tickets_bp.get("/<int:ticket_id>")
@permissao_requerida(can_view_tickets)
def show_ticket(ticket_id: int):
    """Internal ticket details with audit history and allowed actions."""
    ticket_service = TicketService()
    ticket = _get_ticket_or_404(ticket_service, ticket_id)
    ticket_target_disposed = AssetDisposalRepository().ticket_target_disposed(ticket)
    return render_template(
        "tickets/detail.html",
        ticket=ticket,
        history=ticket_service.list_ticket_history(ticket),
        service_orders=ServiceOrderService().list_by_ticket(ticket) if can_view_service_orders(current_user) else [],
        can_resolve=can_resolve_tickets(current_user),
        statuses=TicketStatus,
        can_assign=can_assign_tickets(current_user) and current_user.ativo,
        can_create_order=can_manage_service_orders(current_user) and not ticket_target_disposed,
        ticket_target_disposed=ticket_target_disposed,
        can_change_status=can_change_ticket_status_manually(current_user) and current_user.ativo,
    )


# Técnico assume o chamado. Chama TicketService.assign_ticket.
@tickets_bp.post("/<int:ticket_id>/assign")
@permissao_requerida(can_assign_tickets)
def assign_ticket(ticket_id: int):
    """Assigns a ticket to the logged technician."""
    ticket_service = TicketService()
    ticket = _get_ticket_or_404(ticket_service, ticket_id)
    try:
        ticket_service.assign_ticket(ticket, current_user)
    except (PermissionError, ValueError) as exc:
        flash(work_message(exc), "error")
        return redirect(url_for("tickets.show_ticket", ticket_id=ticket.id))

    flash("Chamado assumido.", "success")
    return redirect(url_for("tickets.show_ticket", ticket_id=ticket.id))


# Coordenador muda o status à mão. Chama TicketService.change_status_by_coordinator.
@tickets_bp.post("/<int:ticket_id>/status")
@permissao_requerida(can_change_ticket_status_manually)
def change_ticket_status(ticket_id: int):
    """Coordinator-only exceptional manual status change."""
    ticket_service = TicketService()
    ticket = _get_ticket_or_404(ticket_service, ticket_id)
    try:
        ticket_service.change_status_by_coordinator(
            ticket,
            request.form.get("status", ""),
            current_user,
            request.form.get("reason", ""),
        )
    except (PermissionError, ValueError) as exc:
        flash(work_message(exc), "error")
        return redirect(url_for("tickets.show_ticket", ticket_id=ticket.id))

    flash("Situação do chamado atualizada.", "success")
    return redirect(url_for("tickets.show_ticket", ticket_id=ticket.id))


# Técnico resolve o chamado com a solução. Chama TicketService.resolve_ticket.
@tickets_bp.post("/<int:ticket_id>/resolve")
@permissao_requerida(can_resolve_tickets)
def resolve_ticket(ticket_id: int):
    """Resolve using the authenticated actor, never submitted author/date IDs."""
    service = TicketService()
    ticket = _get_ticket_or_404(service, ticket_id)
    try:
        service.resolve_ticket(ticket, current_user._get_current_object(), request.form.get("solution"))
    except (PermissionError, ValueError) as error:
        flash(work_message(error), "error")
        return redirect(url_for("tickets.show_ticket", ticket_id=ticket_id))
    flash("Chamado resolvido. As ordens vinculadas mantêm a própria situação.", "success")
    return redirect(url_for("tickets.show_ticket", ticket_id=ticket_id))


# Busca o chamado ou responde 404.
def _get_ticket_or_404(ticket_service: TicketService, ticket_id: int):
    try:
        return ticket_service.get_ticket(ticket_id)
    except LookupError:
        abort(404)
