"""Processing metadata and explicit adapters; no ORM, clocks or persistence."""
from copy import deepcopy
from app.domain.collection_comparison import project_confirmed_configuration

COMPARISON_BINDINGS = {1: {'name': 'receipt.exact-projection', 'version': 1},
    2: {'name': 'vittal.collection-comparison', 'version': 1},
    3: {'name': 'vittal.collection-comparison', 'version': 2}}
PROCESSING_BINDING = 3
PARTITIONS = {'PECAS': frozenset(('CPU', 'PLACA_MAE', 'RAM', 'DISCO')),
    'SO': frozenset(('SO',)), 'BIOS_FIRMWARE': frozenset(('BIOS', 'FIRMWARE_DISCO'))}
ACTION_COMPONENTS = {'PLACA_MAE': 'PLACA'}
CONFIGURATION_FIELDS = {'cpu_manufacturer': 'cpu_fabricante', 'cpu_model': 'cpu_modelo',
    'motherboard_manufacturer': 'placa_fabricante', 'motherboard_model': 'placa_modelo',
    'bios_manufacturer': 'bios_fabricante', 'bios_version': 'bios_versao', 'bios_date': 'bios_data',
    'os_identifier': 'so_identificador', 'os_version': 'so_versao',
    'memory_modules': 'ram', 'storage_devices': 'discos'}


def resolve_binding(value, metadata=None):
    if type(value) is not int or value not in COMPARISON_BINDINGS:
        raise ValueError('Unknown persisted comparison binding; refresh the implementation before interpreting evidence.')
    identity = deepcopy(COMPARISON_BINDINGS[value])
    if metadata is not None and metadata != {'nome': identity['name'], 'versao': identity['version'], 'binding': value}:
        raise ValueError('Comparison metadata does not match its persisted binding.')
    return identity


def comparison_algorithm_version(binding):
    """Resolve the algorithm used by a fact; the receipt projection is not one."""
    identity = resolve_binding(binding)
    if identity['name'] != 'vittal.collection-comparison':
        raise ValueError('Legacy receipt projection is not a business comparison algorithm.')
    return identity['version']


def binding_metadata():
    identity = resolve_binding(PROCESSING_BINDING)
    return {'nome': identity['name'], 'versao': identity['version'], 'binding': PROCESSING_BINDING}


def resolve_context_binding(context):
    value = context.get('versao_comparacao')
    metadata = context.get('comparacao')
    if value in (2, 3) and metadata is None:
        raise ValueError('Processing context is missing its explicit comparison identity.')
    return resolve_binding(value, metadata)


def collection_service_obligations(context):
    """Validate persisted service metadata even before an automatic OS is classified."""
    service = context.get('servico_coleta')
    if service is None:
        return set()
    if not isinstance(service, dict):
        raise ValueError('Invalid persisted collection service obligation.')
    partition = service.get('particao')
    components = service.get('componentes_obrigatorios')
    if (type(service.get('versao')) is not int or service['versao'] != 1 or not isinstance(partition, str) or partition not in PARTITIONS
            or not isinstance(components, list) or not components or any(not isinstance(item, str) for item in components)):
        raise ValueError('Invalid persisted collection service obligation.')
    if not set(components) <= PARTITIONS[partition]:
        raise ValueError('Attendance obligation crosses collection service partitions.')
    return set(components)


def validate_obligations(context, rules):
    """An empty action list cannot erase an automatic attendance's service."""
    components = collection_service_obligations(context)
    allowed = {item['componente'] for item in rules['acoes_permitidas']}
    if not {ACTION_COMPONENTS.get(group, group) for group in components} <= allowed:
        raise ValueError('Classification cannot discard the collection service obligation, even without planned actions.')


def controlled_proposal(reference, comparison):
    """Whole T09 proposal; optional unobserved groups retain their confirmed value.

    Original declared text/arrays are retained. This is not an applied
    configuration, physical disk pairing or a review decision.
    """
    proposal = {stored: deepcopy(reference[attr]) for attr, stored in CONFIGURATION_FIELDS.items()}
    proposal['bios_data'] = proposal['bios_data'].isoformat() if hasattr(proposal['bios_data'], 'isoformat') else proposal['bios_data']
    after = comparison['after']
    for group, fields in (
        ('CPU', {'fabricante_id': 'cpu_fabricante', 'modelo': 'cpu_modelo'}),
        ('PLACA_MAE', {'fabricante': 'placa_fabricante', 'modelo': 'placa_modelo'}),
        ('BIOS', {'fabricante': 'bios_fabricante', 'versao': 'bios_versao', 'data': 'bios_data'}),
        ('SO', {'id': 'so_identificador', 'version_id': 'so_versao'})):
        if after[group]['availability'] == 'KNOWN':
            for source, destination in fields.items():
                proposal[destination] = deepcopy(after[group]['value'][source])
    for group, field in (('RAM', 'ram'), ('DISCO', 'discos')):
        if after[group]['availability'] == 'KNOWN':
            proposal[field] = deepcopy(after[group]['value'])
    return proposal


def configuration_report(configuration):
    """Explicit confirmed/proposed T09 -> comparison view; not a producer report."""
    projection = project_confirmed_configuration(configuration)
    if projection['errors']:
        raise ValueError('The controlled configuration has invalid required comparators.')
    values = {group: state['value'] for group, state in projection['controlled'].items()}
    board = deepcopy(values['PLACA_MAE'])
    board['bios'] = deepcopy(values['BIOS'])
    return {'dados': {'configuracao': {'processador': deepcopy(values['CPU']), 'placa_mae': board,
        'memoria': {'modulos': deepcopy(values['RAM'])}, 'armazenamento': {'dispositivos': deepcopy(values['DISCO'])},
        'sistema': {'sistema_operacional': deepcopy(values['SO'])}}}}
