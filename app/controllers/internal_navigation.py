"""Present the existing internal route permissions to Jinja."""

from flask_login import current_user

from app.controllers.collection_controller import can_access_receipts
from app.security import permissions


def internal_navigation_context():
    return {
        "inventory_access": {
            "laboratories": permissions.can_view_laboratories(current_user),
            "stations": permissions.can_view_workstations(current_user),
            "bindings": permissions.can_view_asset_allocations(current_user),
            "edit_bindings": permissions.can_manage_asset_allocations(current_user),
            "cases": permissions.can_view_computer_cases(current_user),
            "edit_cases": permissions.can_manage_computer_cases(current_user),
            "monitors": permissions.can_view_monitors(current_user),
            "edit_monitors": permissions.can_manage_monitors(current_user),
            "tickets": permissions.can_view_tickets(current_user),
            "orders": permissions.can_view_service_orders(current_user),
            "collections": can_access_receipts(current_user),
            "registrations": permissions.can_manage_registrations(current_user),
            "problem_types": permissions.can_view_problem_types(current_user),
            "users": permissions.pode_gerenciar_usuarios(current_user),
            "dashboard": permissions.pode_visualizar_dashboard(current_user),
        },
    }
