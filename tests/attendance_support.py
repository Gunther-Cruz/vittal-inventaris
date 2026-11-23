"""Apoio de teste: concluir OS de ativo exige atendimento do próprio ativo (decisão vigente)."""
from app.services.service_order_attendance_service import ServiceOrderAttendanceService

TARGET_FIELDS = {'COMPUTER_CASE': 'computer_case_id', 'MONITOR': 'monitor_id',
                 'WORKSTATION': 'workstation_id', 'LABORATORY': 'laboratory_id'}


def complete_own_asset_attendance(order, actor, serviced_at='2026-11-14T09:00:00-03:00'):
    """Registra e preenche um atendimento do próprio ativo da OS, pronto para concluir."""
    service = ServiceOrderAttendanceService()
    kind = order.target_type.value
    identity = getattr(order, TARGET_FIELDS[kind])
    action = order.classification_rules['acoes_permitidas'][0]
    row = service.register_attendance(order.id, actor, {'target_type': kind, 'target_id': identity,
        'actions': [{'componente': action['componente'], 'acao': action['acao'], 'prevista': True}]})
    service.update_attendance_draft(order.id, row.id, actor, {
        'responsible_technician_id': actor.id, 'serviced_at': serviced_at,
        'result_code': 'SEM_PROBLEMA', 'result_description': 'Atendimento de teste concluído sem problema',
        'execution': [{'sequencia': item['sequencia'], 'executada': True} for item in row.actions]})
    return row
