from flask import Flask

from app.controllers.access_request_controller import access_requests_bp

from app.controllers.asset_allocation_controller import asset_allocations_bp
from app.controllers.auth_controller import auth_bp
from app.controllers.computer_case_controller import computer_cases_bp
from app.controllers.collection_controller import collections_bp
from app.controllers.registration_controller import registrations_bp
from app.controllers.dashboard_controller import dashboard_bp
from app.controllers.error_pages import register_error_pages
from app.controllers.health_controller import health_bp
from app.controllers.internal_navigation import internal_navigation_context
from app.controllers.internal_work import user_label, work_message
from app.domain.local_time import local_datetime
from app.controllers.laboratory_controller import laboratories_bp
from app.controllers.monitor_controller import monitors_bp
from app.controllers.problem_type_controller import problem_types_bp
from app.controllers.public_controller import public_bp
from app.controllers.public_ticket_controller import public_tickets_bp
from app.controllers.service_order_controller import service_orders_bp
from app.controllers.ticket_controller import tickets_bp
from app.controllers.usuario_controller import usuarios_bp
from app.controllers.workstation_controller import workstations_bp


def register_controllers(app: Flask) -> None:
    app.context_processor(internal_navigation_context)
    app.jinja_env.globals["user_label"] = user_label
    app.jinja_env.globals["work_message"] = work_message
    app.jinja_env.filters["local_time"] = local_datetime
    register_error_pages(app)
    app.register_blueprint(public_bp)
    app.register_blueprint(asset_allocations_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(access_requests_bp)
    app.register_blueprint(computer_cases_bp)
    app.register_blueprint(collections_bp)
    app.register_blueprint(registrations_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(health_bp)
    app.register_blueprint(laboratories_bp)
    app.register_blueprint(monitors_bp)
    app.register_blueprint(problem_types_bp)
    app.register_blueprint(usuarios_bp)
    app.register_blueprint(public_tickets_bp)
    app.register_blueprint(service_orders_bp)
    app.register_blueprint(tickets_bp)
    app.register_blueprint(workstations_bp)
