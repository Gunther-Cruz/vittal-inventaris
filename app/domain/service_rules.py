"""Explicit service pairs and stable seed identities; no persistence or execution."""
from copy import deepcopy
from app.domain.enums import ProblemScope, ServiceBehavior

# Historical problem meanings are retired, never recycled by the new catalogue.
LEGACY_CODES = frozenset((1110, 1210, 1310, 2110, 2210, 2330, 3010, 3020, 3110, 3210, 3320, 4010, 4110, 4210, 4310))

def pairs(component, *actions):
    return [{'componente': component, 'acao': action} for action in actions]

_R = ServiceBehavior.RECORD
_O = ServiceBehavior.OBSERVABLE
_P = ServiceBehavior.POWER_SUPPLY
SERVICE_CATALOG = (
    (3801, 'COMPUTER_CASE', 'Limpeza do gabinete', _R, pairs('GABINETE', 'LIMPAR')),
    (3802, 'COMPUTER_CASE', 'Diagnóstico e inspeção do gabinete', _R, pairs('GABINETE', 'DIAGNOSTICAR', 'INSPECIONAR')),
    (3803, 'COMPUTER_CASE', 'Alteração de peças do gabinete', _O,
     pairs('CPU', 'SUBSTITUIR') + pairs('PLACA', 'SUBSTITUIR') + pairs('RAM', 'SUBSTITUIR', 'ADICIONAR', 'RETIRAR') + pairs('DISCO', 'SUBSTITUIR', 'ADICIONAR', 'RETIRAR')),
    (3804, 'COMPUTER_CASE', 'Troca de fonte de alimentação', _P, pairs('FONTE', 'SUBSTITUIR')),
    (3805, 'COMPUTER_CASE', 'Alteração de sistema e software observado', _O, pairs('SO', 'REINSTALAR', 'ATUALIZAR')),
    (3806, 'COMPUTER_CASE', 'Atualização de BIOS ou firmware observado', _O, pairs('BIOS', 'ATUALIZAR') + pairs('FIRMWARE_DISCO', 'ATUALIZAR')),
    (3807, 'COMPUTER_CASE', 'Ajuste ou reparo sem mudança de configuração observável', _R, pairs('GABINETE', 'AJUSTAR', 'REPARAR')),
    (2801, 'WORKSTATION', 'Reparo elétrico da estação', _R, pairs('ELETRICA', 'REPARAR')),
    (2802, 'WORKSTATION', 'Reparo do ponto de rede', _R, pairs('REDE', 'REPARAR')),
    (2803, 'WORKSTATION', 'Reparo ou substituição de periférico', _R, pairs('PERIFERICO', 'REPARAR', 'SUBSTITUIR')),
    (2804, 'WORKSTATION', 'Organização de conexões da estação', _R, pairs('CONEXOES', 'ORGANIZAR')),
    (2805, 'WORKSTATION', 'Substituição ou realocação de ativos da estação', _R, pairs('ATIVO', 'SUBSTITUIR', 'REALOCAR')),
    (2806, 'WORKSTATION', 'Inspeção da estação', _R, pairs('ESTACAO', 'INSPECIONAR')),
    (1801, 'LABORATORY', 'Reparo da infraestrutura elétrica', _R, pairs('ELETRICA', 'REPARAR')),
    (1802, 'LABORATORY', 'Reparo da infraestrutura de rede', _R, pairs('REDE', 'REPARAR')),
    (1803, 'LABORATORY', 'Manutenção ou substituição de equipamento de uso coletivo', _R, pairs('EQUIPAMENTO_COLETIVO', 'REPARAR', 'SUBSTITUIR')),
    (1804, 'LABORATORY', 'Organização do laboratório', _R, pairs('LABORATORIO', 'ORGANIZAR')),
    (1805, 'LABORATORY', 'Inspeção geral do laboratório', _R, pairs('LABORATORIO', 'INSPECIONAR') + pairs('GABINETE', 'INSPECIONAR')),
    (4801, 'MONITOR', 'Limpeza do monitor', _R, pairs('MONITOR', 'LIMPAR')),
    (4802, 'MONITOR', 'Diagnóstico e inspeção do monitor', _R, pairs('MONITOR', 'DIAGNOSTICAR', 'INSPECIONAR')),
    (4803, 'MONITOR', 'Reparo do monitor', _R, pairs('MONITOR', 'REPARAR')),
    (4804, 'MONITOR', 'Ajuste de imagem ou conexões', _R, pairs('MONITOR', 'AJUSTAR')),
)
RESERVED_CODES = frozenset(row[0] for row in SERVICE_CATALOG)

def pair_set(values):
    if not isinstance(values, list):
        raise ValueError('Allowed actions must be an array of explicit pairs.')
    result = set()
    for item in values:
        if not isinstance(item, dict) or set(item) != {'componente', 'acao'}:
            raise ValueError('Each allowed action needs only component and action.')
        if not isinstance(item['componente'], str) or not isinstance(item['acao'], str):
            raise ValueError('Component and action must be controlled text codes.')
        pair = (item['componente'], item['acao'])
        if pair in result:
            raise ValueError('Duplicate component/action pair.')
        result.add(pair)
    return result

def validate_rules(scope, behavior, values):
    scope = scope if isinstance(scope, ProblemScope) else ProblemScope(scope)
    behavior = behavior if isinstance(behavior, ServiceBehavior) else ServiceBehavior(behavior)
    allowed = set()
    for _, row_scope, _, row_behavior, row_pairs in SERVICE_CATALOG:
        if row_scope == scope.value and row_behavior == behavior:
            allowed |= pair_set(row_pairs)
    if behavior != ServiceBehavior.RECORD and scope != ProblemScope.COMPUTER_CASE:
        raise ValueError('Observable and power supply services require a computer case.')
    chosen = pair_set(values)
    if not chosen <= allowed:
        raise ValueError('Component/action pair is incompatible with scope or behavior.')
    # Even within OBSERVAVEL, pieces, system and firmware are separate services.
    if behavior == ServiceBehavior.OBSERVABLE and chosen:
        groups = [pair_set(row[4]) for row in SERVICE_CATALOG if row[3] == behavior]
        if not any(chosen <= group for group in groups):
            raise ValueError('Pieces, operating system and firmware require separate services.')
    return deepcopy(values)

def snapshot_rules(service):
    return {'tipo_id': service.id, 'codigo': service.code, 'nome': service.name, 'escopo': service.scope.value,
            'comportamento': service.behavior.value, 'acoes_permitidas': deepcopy(service.allowed_actions)}
