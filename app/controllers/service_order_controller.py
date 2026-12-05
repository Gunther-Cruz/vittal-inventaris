from datetime import datetime, timezone

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user

from app.controllers.internal_work import work_message
from app.controllers.list_filters import INVALID_FILTER_STATUS, FilterError, accepted_values, read_filters
from app.domain.enums import AttendanceResult, MaintenanceType, ServiceBehavior, ServiceOrderStatus, ServiceOrderTargetType
from app.repositories.asset_disposal_repository import AssetDisposalRepository
from app.security.decorators import permissao_requerida
from app.security.permissions import can_manage_service_orders, can_view_service_orders
from app.services.service_order_service import ServiceOrderService, order_targets_asset
from app.services.ticket_service import TicketService
from app.services.problem_type_service import ProblemTypeService
from app.services.service_order_attendance_service import AttendanceTimeConflict, ServiceOrderAttendanceService
from app.domain.service_rules import SERVICE_CATALOG
from app.domain.local_time import LOCAL_TIMEZONE

service_orders_bp = Blueprint("service_orders", __name__, url_prefix="/service-orders")


@service_orders_bp.get("")
@permissao_requerida(can_view_service_orders)
def list_service_orders():
    """Internal queue of technical service orders."""
    service = ServiceOrderService()
    status_code, filter_error, orders, filters = 200, None, [], {}
    try:
        filters = read_filters(request.args, {
            "status": ("Situação", accepted_values(item.value for item in ServiceOrderStatus)),
        })
    except FilterError as error:
        status_code, filter_error = INVALID_FILTER_STATUS, str(error)
    else:
        orders = service.list_service_orders(filters)
    return render_template(
        "service_orders/list.html",
        service_orders=orders,
        filter_error=filter_error,
        selected_status=filters.get("status", ""),
        statuses=ServiceOrderStatus,
        can_manage=can_manage_service_orders(current_user),
    ), status_code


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
        flash(work_message(exc), "error")
        return _render_form(form_data=request.form), 400

    flash("Ordem de serviço criada.", "success")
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
        flash(work_message(exc), "error")
        return _render_form(ticket=ticket, form_data=request.form), 400

    flash("Ordem de serviço criada para este chamado.", "success")
    return redirect(url_for("service_orders.show_service_order", service_order_id=service_order.id))


@service_orders_bp.get("/<int:service_order_id>")
@permissao_requerida(can_view_service_orders)
def show_service_order(service_order_id: int):
    return _render_service_order(service_order_id)


def _render_service_order(service_order_id, *, failed_step=None, form_data=None, attendance_id=None, field_error=None):
    """Internal details of a service order and its current lifecycle actions."""
    service = ServiceOrderService()
    service_order = _get_service_order_or_404(service, service_order_id)
    attendance_service = ServiceOrderAttendanceService()
    attendances = attendance_service.list_for_order(service_order.id, current_user) if current_user.ativo else []
    can_manage = can_manage_service_orders(current_user)
    can_finish = can_manage and service_order.status not in (ServiceOrderStatus.FINALIZADA, ServiceOrderStatus.CANCELADA)
    registration_form = form_data if failed_step == 'plan' else None
    completion_options = attendance_service.completion_options(service_order, attendances) if can_finish else {}
    step, selected_attendance, attendance_errors = _order_workflow(
        service_order, attendances, attendance_service, can_finish, failed_step, attendance_id,
    )
    registration_types = []
    registration_type = None
    registration_choices = []
    if can_finish and service_order.classification_rules and service_order.required_behavior == ServiceBehavior.RECORD:
        registration_types = attendance_service.registration_target_types(service_order)
        target_type_value = (
            registration_form.get("target_type")
            if registration_form is not None else request.args.get("attendance_target_type")
        )
        requested_type = _selected_target_type(target_type_value)
        registration_type = requested_type if requested_type in registration_types else service_order.target_type
        try:
            registration_choices = attendance_service.registration_target_choices(
                service_order, attendances, registration_type, current_user,
            )
        except PermissionError:
            abort(403)
    return render_template(
        "service_orders/detail.html",
        service_order=service_order,
        statuses=ServiceOrderStatus,
        classification_history=service.list_classifications(service_order),
        available_services=[item for item in ProblemTypeService().list_active_by_scope(service_order.target_type.value)
                            if item.behavior == service_order.required_behavior],
        maintenance_types=MaintenanceType,
        can_manage=can_manage,
        attendances=attendances,
        completion_options=completion_options,
        workflow_step=step,
        selected_attendance=selected_attendance,
        attendance_errors=attendance_errors,
        workflow_form=form_data,
        failed_step=failed_step,
        field_error=field_error,
        attendance_components=attendance_service.TARGET_COMPONENTS,
        attendance_results=AttendanceResult,
        technicians=ServiceOrderAttendanceService().technicians() if can_manage_service_orders(current_user) else [],
        principal_evidences=_principal_evidences(service_order.id),
        registration_form=registration_form,
        registration_types=registration_types,
        registration_type=registration_type,
        registration_choices=registration_choices,
        work_message=work_message,
    )


def _order_workflow(order, attendances, attendance_service, editable, failed_step, attendance_id):
    """Choose a presentation step from saved data; write services still decide eligibility."""
    requested = failed_step or request.args.get('step')
    if requested == 'history' or not editable:
        return 'history', None, {}
    if requested in ('classify', 'manage'):
        return requested, None, {}
    if not order.technician_id or not order.classification_rules or not order.maintenance_type:
        return 'classify', None, {}

    errors = {}
    for attendance in attendances:
        try:
            attendance_service.validate_completion(order, [attendance])
            if order.required_behavior == ServiceBehavior.OBSERVABLE and not attendance.intervention_at:
                raise ValueError('Informe a data e a hora da intervenção.')
            if order.required_behavior == ServiceBehavior.POWER_SUPPLY:
                attendance_service.power_supply_change(attendance)
        except ValueError as error:
            errors[attendance.id] = work_message(error)

    if requested == 'plan' or request.args.get('attendance_target_type'):
        return 'plan', None, errors
    if not attendances and (order_targets_asset(order) or order.required_behavior != ServiceBehavior.RECORD):
        return 'plan', None, errors
    if order_targets_asset(order):
        target_field = attendance_service.repository.TARGETS[order.target_type.value][1]
        if not any(row.target_type == order.target_type and
                   getattr(row, target_field) == getattr(order, target_field) for row in attendances):
            return 'plan', None, errors
    if requested in ('service', 'actions') or errors:
        wanted = attendance_id if attendance_id is not None else request.args.get('attendance', type=int)
        selected = next((row for row in attendances if row.id == wanted), None)
        if selected is None:
            selected = next((row for row in attendances if row.id in errors), next(iter(attendances), None))
        if selected is not None:
            return 'service', selected, errors
    return 'finish', None, errors


def _principal_evidences(order_id):
    if not current_user.ativo:
        return {}
    from app.services.collection_processing_service import CollectionProcessingService
    rows = ServiceOrderAttendanceService().list_for_order(order_id, current_user)
    return {row.id: CollectionProcessingService().principal_evidence(row.id) for row in rows}


@service_orders_bp.post('/<int:service_order_id>/assume')
@permissao_requerida(can_manage_service_orders)
def assume_service_order(service_order_id):
    if set(request.form) - {'csrf_token'}:
        abort(400)
    try:
        ServiceOrderService().assume_service_order(service_order_id, current_user)
    except PermissionError:
        abort(403)
    except ValueError as error:
        flash(work_message(error), 'error')
    else:
        flash('Você assumiu a OS.', 'success')
    return redirect(url_for('service_orders.show_service_order', service_order_id=service_order_id))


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
        service.update_service_order(service_order, request.form, current_user)
    except (PermissionError, ValueError) as exc:
        if isinstance(exc, PermissionError):
            abort(403)
        flash(work_message(exc), "error")
        return render_template("service_orders/edit.html", service_order=service_order), 400

    flash("Ordem de serviço atualizada.", "success")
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
        flash(work_message(exc), "error")
        return redirect(url_for("service_orders.show_service_order", service_order_id=service_order.id))

    flash("Situação da ordem de serviço atualizada.", "success")
    return redirect(url_for("service_orders.show_service_order", service_order_id=service_order.id))


@service_orders_bp.post("/<int:service_order_id>/finish")
@permissao_requerida(can_manage_service_orders)
def finish_service_order(service_order_id: int):
    """Finalizes only the eligible service order, independently of its ticket."""
    service = ServiceOrderService()
    service_order = _get_service_order_or_404(service, service_order_id)
    try:
        data = {}
        selections = {}
        for name, values in request.form.lists():
            if len(values) != 1:
                raise ValueError('Cada campo de conclusão deve ser enviado uma única vez.')
            if name.startswith('completion_evidence_'):
                attendance_id = _form_identity(name.removeprefix('completion_evidence_'))
                if attendance_id in selections:
                    raise ValueError('Escolha um único vínculo por atendimento.')
                selections[attendance_id] = _form_identity(values[0])
            else:
                data[name] = values[0]
        if 'evidence_selections' in data:
            raise ValueError('Escolha as evidências nos campos de cada atendimento.')
        if selections:
            data['evidence_selections'] = selections
        service.finish_service_order(service_order, current_user, data)
    except (PermissionError, ValueError) as exc:
        flash(work_message(exc), "error")
        return _render_service_order(service_order.id, failed_step='finish', form_data=request.form), 400

    flash("Ordem de serviço concluída.", "success")
    return redirect(url_for("service_orders.show_service_order", service_order_id=service_order.id))


@service_orders_bp.post("/<int:service_order_id>/cancel")
@permissao_requerida(can_manage_service_orders)
def cancel_service_order(service_order_id: int):
    """Cancels only the service order, preserving its independent ticket."""
    service = ServiceOrderService()
    service_order = _get_service_order_or_404(service, service_order_id)
    try:
        service.cancel_service_order(service_order, current_user, request.form.get("reason", ""))
    except (PermissionError, ValueError) as exc:
        flash(work_message(exc), "error")
        return redirect(url_for("service_orders.show_service_order", service_order_id=service_order.id))

    flash("Ordem de serviço cancelada.", "success")
    return redirect(url_for("service_orders.show_service_order", service_order_id=service_order.id))


def _render_form(ticket=None, form_data=None):
    selected_type = None
    target_choices = []
    if ticket is None:
        selected_type = _selected_target_type(
            form_data.get("target_type") if form_data is not None else request.args.get("target_type"),
        )
        if selected_type is not None:
            try:
                target_choices = ServiceOrderService().standalone_target_choices(selected_type, current_user)
            except PermissionError:
                abort(403)
    scope = ticket.scope if ticket is not None else selected_type
    return render_template(
        "service_orders/form.html",
        ticket=ticket,
        ticket_target_disposed=ticket is not None and AssetDisposalRepository().ticket_target_disposed(ticket),
        form_data=form_data,
        available_services=ProblemTypeService().list_active_by_scope(scope.value) if scope is not None else [],
        target_types=ServiceOrderTargetType,
        selected_type=selected_type,
        target_choices=target_choices,
        maintenance_types=MaintenanceType,
    )


def _selected_target_type(value):
    try:
        return ServiceOrderTargetType(value)
    except ValueError:
        return None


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


@service_orders_bp.post('/<int:service_order_id>/classify')
@permissao_requerida(can_manage_service_orders)
def classify_service_order(service_order_id):
    service = ServiceOrderService()
    order = _get_service_order_or_404(service, service_order_id)
    try:
        service.classify(order, current_user, request.form)
    except PermissionError:
        abort(403)
    except ValueError as error:
        flash(work_message(error), 'error')
        return _render_service_order(service_order_id, failed_step='classify', form_data=request.form), 400
    flash('Classificação da ordem de serviço atualizada.', 'success')
    return redirect(url_for('service_orders.show_service_order', service_order_id=service_order_id))


def _form_integer(value):
    if not value or not str(value).strip():
        return None
    try:
        return int(value)
    except (ValueError, TypeError):
        raise ValueError('Informe um número inteiro válido.') from None


def _form_identity(value):
    """Identifier sent by the form's own fields; anything else means an old or edited form."""
    try:
        return int(value)
    except (ValueError, TypeError):
        raise ValueError('Os dados do formulário estão incompletos ou inválidos. Recarregue a página e tente de novo.') from None


class AttendanceFieldError(ValueError):
    def __init__(self, field, message):
        super().__init__(message)
        self.field = field


def _attendance_integer(form, field):
    try:
        return _form_integer(form.get(field))
    except ValueError as error:
        raise AttendanceFieldError(field, str(error)) from error


ATTENDANCE_TIMESTAMPS = ('serviced_at', 'intervention_at')


def _attendance_instant(value, field):
    if not value:
        return None
    try:
        instant = datetime.fromisoformat(value)
        if instant.tzinfo is None:
            if 'T' not in value:
                raise ValueError('Expected a date and time.')
            instant = instant.replace(tzinfo=LOCAL_TIMEZONE)
        return ServiceOrderAttendanceService.date(instant)
    except (ValueError, OverflowError) as error:
        raise AttendanceFieldError(field, 'Informe uma data e hora válidas, até o momento atual.') from error


def _attendance_timestamp_expectations(form):
    expected = {}
    for field in ATTENDANCE_TIMESTAMPS:
        if field not in form:
            continue
        entered = form[field]
        expected_field = f'{field}_original'
        # Offset-bearing ISO inputs keep their legacy write semantics.
        if entered and datetime.fromisoformat(entered).tzinfo is not None:
            continue
        if expected_field not in form and not entered:
            continue
        try:
            original = form[expected_field]
            original = datetime.fromisoformat(original) if original else None
            if original is not None and original.tzinfo is None:
                raise ValueError('Expected an offset-bearing version.')
            expected[field] = original.astimezone(timezone.utc) if original is not None else None
        except (KeyError, ValueError, OverflowError) as error:
            raise AttendanceFieldError(field, 'Reabra a ordem e confira o horário atual antes de editar.') from error
    return expected


def _planned_actions(form):
    actions = []
    for token in form.getlist('planned_pairs'):
        if token.count(':') != 1:
            raise ValueError('Invalid explicit action pair.')
        component, action = token.split(':')
        flag = form.get('planflag_' + token, 'true')
        if flag not in ('true', 'false'):
            raise ValueError('Invalid planned flag.')
        actions.append({'componente': component, 'acao': action, 'prevista': flag == 'true',
            'quantidade_prevista': _attendance_integer(form, 'planquantity_' + token)})
    return actions


def _planning_fields():
    return {prefix + item['componente'] + ':' + item['acao'] for service in SERVICE_CATALOG
            for item in service[4] for prefix in ('planflag_', 'planquantity_')}


def _attendance_form(operation):
    """Translate structured controls, rejecting control-field injection first."""
    form = request.form
    common = {'csrf_token'}
    if operation == 'register':
        ServiceOrderAttendanceService.fields(form, common | {'target_type', 'target_id', 'planned_pairs'} | _planning_fields())
        return {'target_type': form.get('target_type'), 'target_id': _attendance_integer(form, 'target_id'),
                'actions': _planned_actions(form)}
    if operation == 'extend':
        ServiceOrderAttendanceService.fields(form, common | {'planned_pairs', 'reason'} | _planning_fields())
        return {'actions': _planned_actions(form), 'reason': form.get('reason')}
    if operation == 'context':
        ServiceOrderAttendanceService.fields(form, common | {'reason', 'origin', 'laboratorio_id', 'laboratorio_nome', 'estacao_id', 'estacao_codigo'})
        context = {key: (_form_integer(value) if key.endswith('_id') else value) for key, value in form.items()
                   if key in ServiceOrderAttendanceService.CONTEXT_FIELDS}
        return {'context': context, 'origin': form.get('origin'), 'reason': form.get('reason')}
    static = {'responsible_technician_id', 'serviced_at', 'result_code', 'result_description', 'intervention_at'}
    static |= ServiceOrderAttendanceService.POWER_SUPPLY_FIELDS
    dynamic = set()
    execution = []
    for key in form:
        if key.startswith('executed_'):
            sequence = _form_identity(key.removeprefix('executed_'))
            keys = {f'executed_{sequence}', f'quantity_{sequence}', f'justification_{sequence}', f'observation_{sequence}'}
            dynamic |= keys
            value = form[key]
            if value not in ('', 'true', 'false'):
                raise ValueError('Invalid executed flag.')
            execution.append({'sequencia': sequence, 'executada': {'': None, 'true': True, 'false': False}[value],
                'quantidade_executada': _attendance_integer(form, f'quantity_{sequence}'),
                'justificativa': form.get(f'justification_{sequence}'), 'observacao': form.get(f'observation_{sequence}')})
    ServiceOrderAttendanceService.fields(form, common | static | dynamic | {f'{field}_original' for field in ATTENDANCE_TIMESTAMPS})
    data = {key: form.get(key) for key in static if key in form}
    for field in ATTENDANCE_TIMESTAMPS:
        if field in data:
            data[field] = _attendance_instant(data[field], field)
    if 'responsible_technician_id' in data:
        data['responsible_technician_id'] = _form_integer(data['responsible_technician_id'])
    if 'proposed_power_supply_model' in data:
        data['proposed_power_supply_model'] = data['proposed_power_supply_model'] or None
    if 'proposed_power_supply_watts' in data:
        data['proposed_power_supply_watts'] = _attendance_integer(form, 'proposed_power_supply_watts')
    if 'proposed_power_supply_dual_voltage' in data:
        flag = data['proposed_power_supply_dual_voltage']
        if flag not in ('', 'true', 'false'):
            raise ValueError('Informe bivolt como sim, não ou desconhecido.')
        data['proposed_power_supply_dual_voltage'] = {'': None, 'true': True, 'false': False}[flag]
    return {**data, 'execution': execution}


@service_orders_bp.post('/<int:service_order_id>/attendances')
@permissao_requerida(can_manage_service_orders)
def register_attendance(service_order_id):
    return _write_attendance(service_order_id, None, 'register')


@service_orders_bp.post('/<int:service_order_id>/attendances/<int:attendance_id>/<operation>')
@permissao_requerida(can_manage_service_orders)
def change_attendance(service_order_id, attendance_id, operation):
    if operation not in ('draft', 'extend', 'context'):
        abort(404)
    return _write_attendance(service_order_id, attendance_id, operation)


def _write_attendance(order_id, identity, operation):
    service = ServiceOrderAttendanceService()
    try:
        data = _attendance_form(operation)
        if operation == 'register':
            service.register_attendance(order_id, current_user, data)
        elif operation == 'draft':
            service.update_attendance_draft(order_id, identity, current_user, data,
                                            expected_timestamps=_attendance_timestamp_expectations(request.form))
        else:
            method = {'extend': service.extend_attendance, 'context': service.complement_context}[operation]
            method(order_id, identity, current_user, data)
    except PermissionError:
        abort(403)
    except ValueError as error:
        message = work_message(error)
        field_error = (error.field, message) if isinstance(error, (AttendanceFieldError, AttendanceTimeConflict)) else None
        form_data = request.form
        if isinstance(error, AttendanceTimeConflict):
            form_data = form_data.copy()
            for field in ATTENDANCE_TIMESTAMPS:
                form_data.pop(field, None)
        if not field_error:
            flash(message, 'error')
        if operation == 'register':
            return _render_service_order(order_id, failed_step='plan', form_data=request.form, field_error=field_error), 400
        if operation in ('draft', 'extend'):
            return _render_service_order(order_id, failed_step='service' if operation == 'draft' else 'actions',
                                         form_data=form_data, attendance_id=identity, field_error=field_error), 400
        return redirect(url_for('service_orders.show_service_order', service_order_id=order_id, step='manage'))
    else:
        flash('Atendimento salvo.', 'success')
    return redirect(url_for('service_orders.show_service_order', service_order_id=order_id))


@service_orders_bp.get('/history')
@permissao_requerida(can_view_service_orders)
def attendance_history():
    """Maintenance history combining asset, registered location and period."""
    if not current_user.ativo:
        abort(403)
    service = ServiceOrderAttendanceService()
    rows, filters, status = [], {}, 200
    selected_type = _selected_target_type(request.args.get("target_type"))
    target_choices, current_context = [], None
    try:
        rows, filters = service.search_history(current_user, request.args)
        if selected_type is not None:
            target_choices = service.history_target_choices(selected_type, current_user)
            if filters.get('target_id'):
                current_context = service.current_context(selected_type.value, filters['target_id'], current_user)
    except PermissionError:
        abort(403)
    except ValueError as error:
        flash(work_message(error), 'error')
        rows, status = [], 400
        if selected_type is not None:
            target_choices = service.history_target_choices(selected_type, current_user)
    return render_template(
        'service_orders/attendance_history.html',
        attendances=rows,
        target_types=ServiceOrderTargetType,
        selected_type=selected_type,
        target_choices=target_choices,
        selected_id=request.args.get("target_id"),
        current_context=current_context,
        filters=filters,
        form_values=request.args,
        laboratory_choices=service.repository.target_choices('LABORATORY'),
        workstation_choices=service.repository.target_choices('WORKSTATION'),
        filtered=any(request.args.get(key) for key in ('target_id', 'laboratory_id', 'workstation_id', 'start', 'end')),
    ), status
