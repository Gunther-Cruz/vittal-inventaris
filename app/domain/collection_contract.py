"""Executable expected view v1, materialized from the approved field matrices.

This specifies the producer's target view, not a converter for old sample JSON.
Every leaf carries its original path, unit and comparison role. Optional test
results are never inferred from COM_CARGA. Disk indices are local occurrences,
not physical identities and never an algorithm for cross-report comparison.
"""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import re
from app.domain.collection_json import canonical_json, content_hash

# Marca de "campo não enviado" (diferente de enviado como null).
UNSET = object()
MAX_ERRORS = 100


# Descreve um campo simples do JSON: tipo, obrigatório, aceita null, unidade, limites e papel na comparação.
def scalar(kind='text', *, required=False, nullable=True, unit=None, minimum=None, maximum=None,
           comparison=None, projection=None, choices=None, technical=None):
    return dict(kind=kind, required=required, nullable=nullable, unit=unit, minimum=minimum, maximum=maximum,
                comparison=comparison, projection=projection, choices=choices, technical=technical)


# Descreve um objeto do JSON e os campos que ele pode ter.
def object_field(fields, *, required=False, nullable=False, origin=None):
    return dict(kind='object', fields=fields, required=required, nullable=nullable, origin=origin)


# Descreve uma lista do JSON e o formato de cada item.
def array_field(item, *, required=False, nullable=True, minimum_length=0, origin=None):
    return dict(kind='array', item=item, required=required, nullable=nullable, minimum_length=minimum_length, origin=origin)


# Campo usado na comparação: "controlled" entra na configuração revisada pelo técnico; "automatic" é só observado.
def comparator(role='controlled', kind='text', unit=None, minimum=None):
    return scalar(kind, required=True, nullable=False, unit=unit, minimum=minimum, comparison=role)


# Atalho: vários campos inteiros (contagens) de uma vez.
def count_fields(names, *, positive=False, unit=None):
    return {name: scalar('integer', minimum=1 if positive else 0, unit=unit) for name in names.split()}


# Atalhos: vários campos de texto, de sim/não ou numéricos de uma vez.
def text_fields(names): return {name: scalar() for name in names.split()}
def flag_fields(names): return {name: scalar('boolean') for name in names.split()}
def number_fields(names, *, minimum=None, maximum=None, unit=None):
    return {name: scalar('number', minimum=minimum, maximum=maximum, unit=unit) for name in names.split()}


# Sensores de temperatura: nome original do sensor -> valor em Celsius.
SENSORS = dict(kind='sensors', required=False, nullable=True, unit='Celsius')
# Historical tool results are optional and describe execution, not machine health.
# Commands/output are producer-sanitized contract data, never executable input.
def sanitized_text():
    return {**scalar(), 'content_policy':'Producer-sanitized text; suppress credentials and personal data at source'}


# Formato dos resultados dos testes de estresse (CPU, memória, disco) e do SMART dos discos.
STRESS_COUNTS = object_field({**count_fields('aprovados falhos ignorados metricas_nao_confiaveis')}, nullable=True)
STRESS_METRICS = array_field(object_field({'stressor': scalar(), **count_fields('operacoes_bogo'),
    **number_fields('tempo_real_segundos tempo_sistema_segundos tempo_usuario_segundos', minimum=0, unit='seconds'),
    **number_fields('operacoes_bogo_por_segundo_real operacoes_bogo_por_segundo_cpu', minimum=0, unit='operations/second')}))
STRESS_STAGE = object_field({**flag_fields('executado aprovado kill_switch_acionado processos_remanescentes saida_truncada'),
    'motivo': sanitized_text(), 'codigo_saida': scalar('integer'),
    'duracao_configurada_segundos': scalar('integer', minimum=0, unit='seconds'),
    'duracao_real_segundos': scalar('number', minimum=0, unit='seconds'),
    'inicio_utc': scalar('instant'), 'fim_utc': scalar('instant'),
    'temperatura_maxima_celsius': scalar('number', unit='Celsius'),
    'comando': array_field({**sanitized_text(), 'nullable':False}), 'saida_resumo': sanitized_text(),
    'contagem_stress_ng': STRESS_COUNTS, 'metricas_stress_ng': STRESS_METRICS,
    'observacoes_stress_ng': array_field({**sanitized_text(), 'nullable':False})})
CPU_TEST = object_field({**flag_fields('autorizado executado aprovado kill_switch_acionado processos_remanescentes'),
    **text_fields('motivo motivo_interrupcao'),
    **number_fields('limite_critico limite_preventivo temperatura_maxima_celsius', unit='Celsius'),
    'workers_maximos': scalar('integer', minimum=1),
    'carga_maxima_percentual': scalar('number', minimum=0, maximum=100, unit='%'),
    'codigos_saida_estagios': array_field(scalar('integer', nullable=False)),
    'estagios': array_field(STRESS_STAGE)}, nullable=True, origin='$.processador.teste_estresse')
MEMORY_TEST = object_field({**flag_fields('autorizado executado aprovado kill_switch_acionado processos_remanescentes'),
    **text_fields('duracao_configurada motivo motivo_interrupcao'), **count_fields('falhas_detectadas'),
    'duracao_configurada_segundos': scalar('integer', minimum=0, unit='seconds'),
    'duracao_real_segundos': scalar('number', minimum=0, unit='seconds'),
    'inicio_utc': scalar('instant'), 'fim_utc': scalar('instant'),
    'memoria_solicitada_bytes': scalar('integer', minimum=0, unit='bytes'),
    'estagios': array_field(STRESS_STAGE), 'codigos_saida_estagios': array_field(scalar('integer', nullable=False)),
    'comando': array_field({**sanitized_text(), 'nullable':False}),
    'saida_resumo': sanitized_text(), 'saida_truncada': scalar('boolean'),
    'memoria_disponivel_antes_bytes': scalar('integer', minimum=0, unit='bytes'),
    'percentual_memoria': scalar('number', minimum=0, maximum=100, unit='%'),
    'codigo_saida': scalar('integer'),
    **number_fields('limite_aborto_celsius temperatura_inicial_celsius temperatura_maxima_celsius', unit='Celsius'),
    'contagem_stress_ng': STRESS_COUNTS,
    'metricas_stress_ng': STRESS_METRICS,
    'observacoes_stress_ng': array_field(scalar(nullable=False))}, nullable=True, origin='$.memoria.teste_estresse')
DISK_TEST = object_field({**flag_fields('executado aprovado'), **text_fields('modo erro'),
    'bytes_lidos': scalar('integer', minimum=0, unit='bytes'),
    'bytes_solicitados': scalar('integer', minimum=1, unit='bytes'), 'codigo_saida': scalar('integer'),
    'duracao_segundos': scalar('number', minimum=0, unit='seconds'),
    'taxa_mib_s': scalar('number', minimum=0, unit='MiB/second')}, nullable=True)
ATA = object_field({'id': scalar('integer', required=True, nullable=False, minimum=1), 'nome': scalar(),
    **count_fields('valor_normalizado pior limiar raw'), 'falhou_agora': scalar('boolean')})
NVME = object_field({**count_fields('available_spare available_spare_threshold controller_busy_time critical_warning '
    'data_units_read data_units_written host_reads host_writes media_errors num_err_log_entries percentage_used '
    'power_cycles power_on_hours unsafe_shutdowns'),
    'temperature': scalar('number', unit='producer scale, unconfirmed')}, nullable=True)
SMART = object_field({'smart_aprovado': scalar('boolean'), 'codigo_saida_smartctl': scalar('integer'),
    'estado_coleta': scalar(), 'alertas_saida_smartctl': array_field({**sanitized_text(), 'nullable':False}),
    'temperatura_celsius': scalar('number', unit='Celsius'),
    'horas_ligado': scalar('number', minimum=0, unit='hours'), 'ciclos_energia': scalar('integer', minimum=0),
    'atributos_ata_selecionados': array_field(ATA), 'nvme': NVME}, nullable=True)

# Contexto dos testes (perfil de diagnóstico, ferramentas, o que foi sanitizado).
TEST_CONTEXT = object_field({'perfil_diagnostico': object_field({**text_fields('nome versao cpu_metodo memoria_metodo'),
    **flag_fields('benchmark verify_solicitado'),
    **count_fields('aquecimento_cpu_segundos cpu_segundos memoria_segundos resfriamento_memoria_limite_segundos', unit='seconds'),
    'cpu_workers_limite': scalar('integer', minimum=1),
    'cpu_percentual_por_worker': scalar('number', minimum=0, maximum=100, unit='% per worker'),
    **number_fields('limite_aborto_celsius limite_inicio_celsius', unit='Celsius'),
    'memoria_fracao_disponivel': scalar('number', minimum=0, maximum=1, unit='fraction of available memory'),
    **count_fields('memoria_limite_bytes reserva_memoria_bytes', unit='bytes')}, nullable=True,
    origin='$.metadados.perfil_diagnostico'),
    'ferramenta_carga_versao': {**scalar(), 'origin':'$.metadados.ferramenta_carga_versao'},
    'estresse_executado': {**scalar('boolean'), 'origin':'$.metadados.estresse_executado'},
    'sanitizacao': array_field(object_field({
        'caminho_origem': scalar(required=True, nullable=False),
        'tratamento': scalar(required=True, nullable=False, choices=('SANITIZADO','SUPRIMIDO'))}),
        origin='producer sanitization provenance')}, nullable=True)
SESSION_STAGE = object_field({'estado': scalar(), 'motivo': sanitized_text()}, nullable=True)
UNCLASSIFIED_READING = object_field({
    'caminho_origem': scalar(required=True, nullable=False),
    'identificador': scalar(required=True, nullable=False),
    'valor_original': scalar('number', required=True, nullable=False),
    'grandeza': scalar(required=True, nullable=False, choices=('DESCONHECIDA',)),
    'unidade': scalar(required=True, nullable=False, choices=('DESCONHECIDA',))})


# Periféricos (vídeo, áudio, USB): lista de dispositivos com fabricante e modelo observados.
def peripheral(origin):
    return object_field({'dispositivos': array_field(object_field({
        'fabricante': comparator('automatic'), 'modelo': comparator('automatic'),
        **text_fields('descricao versao driver')}))}, origin=origin)


# Índice de um disco dentro do próprio relatório (não é a identidade física do disco).
DISK_REFERENCE = scalar('integer', required=True, nullable=False, minimum=0,
    technical='Zero-based occurrence in dados.configuracao.armazenamento.dispositivos, same report only')
# CONTRATO DO JSON DA COLETA: todos os campos aceitos, em quatro blocos (configuração, telemetria, testes, diagnóstico).
REPORT_SCHEMA = object_field({
    # Cabeçalho: versão do formato, id da coleta, patrimônio do gabinete, data, origem (Live USB/agente) e perfil.
    'versao_formato': scalar('integer', required=True, nullable=False, choices=(1,)),
    'id_coleta': scalar(required=True, nullable=False), 'patrimonio': scalar(required=True, nullable=False),
    'coletado_em': scalar('instant', required=True, nullable=False),
    'origem': scalar(required=True, nullable=False, choices=('LIVE_USB','AGENTE')),
    'perfil': scalar(required=True, nullable=False, choices=('PASSIVO','COM_CARGA')),
    'metadados': object_field({'versao_coletor': scalar()}, origin='$.metadados'),
    'dados': object_field({
        # Configuração: processador, placa-mãe/BIOS, memória, discos, sistema, vídeo, áudio, USB e rede.
        'configuracao': object_field({
            'gabinete': object_field({'versao': scalar()}, origin='$.equipamento'),
            'processador': object_field({'fabricante_id': comparator(), 'modelo': comparator(),
                **text_fields('arquitetura virtualizacao lista_processadores_online'),
                **count_fields('nucleos_por_soquete processadores_logicos soquetes threads_por_nucleo', positive=True),
                **count_fields('familia modelo_numerico stepping'),
                **number_fields('frequencia_minima_mhz frequencia_maxima_mhz', minimum=0, unit='MHz'),
                'bogomips': scalar('number', minimum=0),
                'caches': object_field(text_fields('l1_dados l1_instrucoes l2 l3'), nullable=True)},
                required=True, origin='$.processador'),
            'placa_mae': object_field({'fabricante': comparator(), 'modelo': comparator(),
                'versao': scalar(), 'socket': scalar(),
                'total_slots_memoria': scalar('integer', minimum=1, maximum=2147483647, projection='motherboard_total_memory_slots'),
                'bios': object_field({'fabricante': comparator(), 'versao': comparator(),
                    'data': comparator(kind='date', unit='YYYY-MM-DD')})}, required=True, origin='$.placa_mae'),
            'memoria': object_field({'modulos': array_field(object_field({
                'slot': comparator(), 'capacidade_bytes': comparator(kind='integer', unit='bytes', minimum=1),
                # Fabricante e modelo do pente podem vir null ou ausentes quando o SPD do módulo não os
                # informa (ex.: JEDEC ID 00 00 sem part number); a comparação trata os dois como "não informado".
                'fabricante': {**comparator(), 'required': False, 'nullable': True},
                'modelo': {**comparator(), 'required': False, 'nullable': True},
                'frequencia_hz': comparator(kind='integer', unit='Hz, producer semantics unconfirmed', minimum=1),
                'descricao': scalar(), 'largura_bits': scalar('integer', minimum=1, unit='bits')}),
                required=True, nullable=False, minimum_length=1)}, required=True, origin='$.memoria'),
            'armazenamento': object_field({'dispositivos': array_field(object_field({
                'id': scalar(required=True, nullable=False), 'modelo': comparator(), 'fabricante': comparator(),
                'capacidade_bytes': comparator(kind='integer', unit='bytes', minimum=1), 'tipo': comparator(),
                'firmware': comparator(), 'interface': scalar(), 'rotacao_rpm': scalar('integer', minimum=0, unit='RPM'),
                'somente_leitura': scalar('boolean')}), required=True, nullable=False, minimum_length=1)},
                required=True, origin='$.armazenamento'),
            'sistema': object_field({'kernel': comparator('automatic'), 'arquitetura': scalar(),
                'sistema_operacional': object_field({'id': comparator(), 'version_id': comparator(), 'pretty_name': scalar()}),
                'firmware': object_field({'modo': comparator('automatic'),
                    'secure_boot': object_field({'estado': {**comparator('automatic'), 'nullable':True,
                        'choices': ('ATIVADO','DESATIVADO'),
                        'condition':'Null only with explicit disponivel=false; known observations require a valid state'},
                        'disponivel': scalar('boolean',nullable=False), 'codigo_saida': scalar('integer'),
                        'motivo': sanitized_text(), 'contexto': sanitized_text()})})}, origin='$.sistema'),
            'video': peripheral('$.video'), 'audio': peripheral('$.audio'), 'usb': peripheral('$.usb'),
            'rede': object_field({'enderecos_coletados': scalar('boolean'),
                'interfaces': array_field(object_field({**text_fields('interface estado duplex driver'),
                    'mtu': scalar('integer', minimum=1, unit='bytes'), 'velocidade_mbps': scalar('number', minimum=0, unit='Mbps'),
                    'hardware': object_field({'fabricante': comparator('automatic'), 'modelo': comparator('automatic'),
                        **text_fields('descricao versao driver')}, required=True)}))}, origin='$.rede')}, required=True),
        # Telemetria: temperaturas, uso de memória e SMART dos discos.
        'telemetria': object_field({
            'processador': object_field({'sensores_temperatura_celsius': SENSORS}, origin='$.processador'),
            'placa_mae': object_field({'sensores_temperatura_celsius': SENSORS}, origin='$.placa_mae'),
            'memoria': object_field({'total_bytes': scalar('integer', minimum=1, unit='bytes'),
                **count_fields('disponivel_bytes swap_total_bytes swap_livre_bytes', unit='bytes')}, origin='$.memoria'),
            'armazenamento': object_field({'sensores_temperatura_celsius': SENSORS,
                'dispositivos': array_field(object_field({'dispositivo_indice': DISK_REFERENCE,
                    'smart': {**SMART, 'origin': '$.armazenamento.dispositivos[].smart'}}))}, origin='$.armazenamento')}, required=True),
        # Testes opcionais: estresse de CPU e memória e leitura de disco.
        'testes': object_field({'contexto': TEST_CONTEXT, 'processador': object_field({'teste_estresse': CPU_TEST}),
            'memoria': object_field({'teste_estresse': MEMORY_TEST}),
            'armazenamento': object_field({'teste_leitura': object_field({**flag_fields('autorizado executado aprovado'),
                'modo': scalar(), 'motivo': sanitized_text(), 'quantidade_blocos': scalar('integer', minimum=1),
                'bloco_original': {**scalar(), 'origin':'$.armazenamento.teste_leitura.bloco',
                    'technical':'Optional original producer text, never interpreted or converted by Inventaris'},
                'bloco': scalar('integer', minimum=1, unit='bytes, no implicit conversion of native 4M')},
                nullable=True, origin='$.armazenamento.teste_leitura'),
                'dispositivos': array_field(object_field({'dispositivo_indice': DISK_REFERENCE,
                    'teste_leitura': {**DISK_TEST, 'origin': '$.armazenamento.dispositivos[].teste_leitura'}}))})}, nullable=True),
        # Diagnóstico: o que foi coletado ou não, e por quê.
        'diagnostico': object_field({
            # Unknown quantities retain original values/identifiers, never a
            # guessed Celsius reading. The producer must explicitly place them here.
            'leituras_nao_classificadas': array_field(UNCLASSIFIED_READING,
                origin='producer sensor readings with unconfirmed quantity/unit'),
            'execucao': object_field({**flag_fields('carga_autorizada cpu_executada estresse_executado '
                'leitura_disco_autorizada leitura_disco_executada memoria_executada'),
                **text_fields('resultado_carga tipo_coleta')}, nullable=True, origin='$.diagnostico.execucao'),
            'resumo_sessao': object_field({'estado': scalar(), 'versao': scalar(), 'texto': sanitized_text(),
                'etapas': object_field({name:SESSION_STAGE for name in ('cpu','inventario','leitura_disco','memoria')}, nullable=True),
                'limitacoes': array_field(object_field({'etapa': scalar(), 'motivo': sanitized_text()}))},
                nullable=True, origin='$.diagnostico.resumo_sessao'),
            'processador': object_field({'coletado': scalar('boolean', required=True, nullable=False)}, required=True, origin='$.processador'),
            'armazenamento': object_field({'coletado': scalar('boolean', required=True, nullable=False),
                'motivo_nao_coletado': scalar()}, required=True, origin='$.armazenamento'),
            'alertas_kernel': object_field({'coletado': scalar('boolean'), 'erro': scalar(),
                'mensagens_sanitizadas': array_field(scalar(nullable=False)), 'quantidade': scalar('integer', minimum=0)},
                nullable=True, origin='$.diagnostico.alertas_kernel'),
            'fontes_coleta': object_field({'lshw': object_field({'coletado': scalar('boolean'), 'codigo_saida': scalar('integer')}, nullable=True),
                'quantidade_nos_lshw_processados': scalar('integer', minimum=0)}, nullable=True, origin='$.diagnostico.fontes_coleta')}, required=True)
    }, required=True)
}, required=True)


# Monta um erro de validação (campo, código e mensagem).
def error(path, code, message): return {'campo': path, 'codigo': code, 'mensagem': message}


# VALIDA O JSON RECEBIDO contra o contrato e devolve a lista de erros (no máximo 100).
def validate_report(value, now):
    errors = []
    def fail(path, code, message):
        if len(errors) < MAX_ERRORS: errors.append(error(path, code, message))
    # Percorre o contrato campo a campo e confere presença, null, tipo, valores permitidos, limites e datas.
    def visit(spec, item, path):
        # Campo obrigatório que não veio.
        if item is UNSET:
            if spec.get('required'): fail(path, 'REQUIRED', 'Required field is missing.')
            return
        # Campo enviado como null onde não pode.
        if item is None:
            if not spec.get('nullable'): fail(path, 'NULL_NOT_ALLOWED', 'This reported field cannot be null.')
            return
        kind = spec['kind']
        # Objeto: não pode ter campos fora do contrato.
        if kind == 'object':
            if type(item) is not dict: fail(path, 'TYPE', 'Expected an object.'); return
            if set(item) - set(spec['fields']): fail(path, 'UNEXPECTED_FIELD', 'Object contains fields outside the approved view.')
            for key, child in spec['fields'].items(): visit(child, item.get(key, UNSET), path + '.' + key)
        # Lista: precisa ter o mínimo de itens (ex.: pelo menos um módulo de memória e um disco).
        elif kind == 'array':
            if type(item) is not list: fail(path, 'TYPE', 'Expected an array.'); return
            if len(item) < spec.get('minimum_length', 0): fail(path, 'REQUIRED_ITEMS', 'Essential hardware occurrences are missing.')
            for index, child in enumerate(item): visit(spec['item'], child, path + '[' + str(index) + ']')
        # Sensores: cada leitura precisa do nome original do sensor e de um número.
        elif kind == 'sensors':
            if type(item) is not dict: fail(path, 'TYPE', 'Expected original sensor identifiers mapped to Celsius values.'); return
            for sensor, reading in item.items():
                if not sensor.strip(): fail(path, 'SENSOR_ID', 'A reported reading requires its original sensor identifier.')
                if re.search(r'::(?:fan\d+|vdd[^:]*)$',sensor,re.I):
                    fail(path,'UNCLASSIFIED_SENSOR','This known mixed quantity belongs in diagnostic unclassified readings, not Celsius telemetry.')
                visit(scalar('number', nullable=False), reading, path + '.{sensor}')
        # Valores simples: tipo certo, texto não vazio, valor permitido, dentro dos limites, data e instante válidos.
        else:
            valid = (type(item) is int if kind == 'integer' else type(item) in (int, Decimal) if kind == 'number'
                else type(item) is bool if kind == 'boolean' else type(item) is str)
            if not valid: fail(path, 'TYPE', 'Unexpected field type.'); return
            if kind in ('text','instant','date') and not item.strip() and (spec.get('required') or spec.get('comparison') or kind != 'text'):
                fail(path, 'EMPTY', 'Text must not be empty.'); return
            if spec.get('choices') is not None and item not in spec['choices']: fail(path, 'VALUE', 'Unsupported explicit value.')
            if spec.get('minimum') is not None and item < spec['minimum']: fail(path, 'RANGE', 'Value is below the field minimum.')
            if spec.get('maximum') is not None and item > spec['maximum']: fail(path, 'RANGE', 'Value exceeds the field maximum.')
            if kind == 'integer' and spec.get('unit') and spec['unit'].startswith(('bytes','Hz')) and item > 9223372036854775807:
                fail(path, 'RANGE', 'Value exceeds the supported 64-bit quantity.')
            if kind == 'date':
                try:
                    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', item): raise ValueError()
                    date.fromisoformat(item)
                except ValueError: fail(path, 'DATE', 'Expected an unambiguous calendar date YYYY-MM-DD.')
            if kind == 'instant':
                try: received_instant(item, now)
                except ValueError: fail(path, 'INSTANT', 'Expected an explicit timezone, at most microsecond precision and no more than five minutes in the future.')
    visit(REPORT_SCHEMA, value, '$')
    # Regras que dependem de mais de um campo:
    if not isinstance(value, dict): return errors
    # Patrimônio e id da coleta têm tamanho máximo.
    for key, maximum in (('patrimonio',80),('id_coleta',512)):
        item = value.get(key)
        if isinstance(item,str) and len(item) > maximum: fail('$.' + key, 'LENGTH', 'Text exceeds the supported field length.')
    data = value.get('dados')
    if not isinstance(data, dict): return errors
    config = data.get('configuracao')
    system = config.get('sistema') if isinstance(config,dict) else None
    firmware = system.get('firmware') if isinstance(system,dict) else None
    secure = firmware.get('secure_boot') if isinstance(firmware,dict) else None
    # Secure Boot: se a consulta estava indisponível, o estado tem que ser null; senão, o estado é obrigatório.
    if isinstance(secure,dict):
        state = secure.get('estado',UNSET)
        unavailable = secure.get('disponivel') is False
        if unavailable and state is not None and state is not UNSET:
            fail('$.dados.configuracao.sistema.firmware.secure_boot.estado','SECURE_BOOT_CONTRADICTION',
                'An explicitly unavailable query must report a null state, never a guessed known state.')
        elif not unavailable and state is None:
            fail('$.dados.configuracao.sistema.firmware.secure_boot.estado','NULL_NOT_ALLOWED',
                'A reported state is required unless the query is explicitly unavailable.')
    # Telemetria e testes de disco só podem apontar para discos que existem no próprio relatório.
    disks = config.get('armazenamento',{}).get('dispositivos') if isinstance(config,dict) and isinstance(config.get('armazenamento'),dict) else None
    for group in ('telemetria','testes'):
        container = data.get(group)
        storage = container.get('armazenamento') if isinstance(container,dict) else None
        records = storage.get('dispositivos') if isinstance(storage,dict) else None
        if isinstance(records,list):
            for index, record in enumerate(records):
                if not isinstance(record,dict): continue
                reference = record.get('dispositivo_indice')
                if type(reference) is int and reference >= 0 and (not isinstance(disks,list) or reference >= len(disks)):
                    fail(f'$.dados.{group}.armazenamento.dispositivos[{index}].dispositivo_indice', 'DISK_REFERENCE', 'Reference must identify an existing disk occurrence in this report.')
    # Leituras não classificadas têm que manter o grupo e o nome original do sensor.
    diagnostic = data.get('diagnostico')
    unclassified = diagnostic.get('leituras_nao_classificadas') if isinstance(diagnostic,dict) else None
    if isinstance(unclassified,list):
        for index,record in enumerate(unclassified):
            if not isinstance(record,dict): continue
            identifier,source = record.get('identificador'),record.get('caminho_origem')
            # Provenance is a reference, not an instruction to fetch a native
            # field. Keep its original identifier and never relocate implicitly.
            if isinstance(identifier,str) and (not isinstance(source,str) or source not in {
                f'$.{group}.sensores_temperatura_celsius.{identifier}'
                for group in ('processador','placa_mae','armazenamento')}):
                fail(f'$.dados.diagnostico.leituras_nao_classificadas[{index}].caminho_origem',
                    'SENSOR_ORIGIN','Origin must retain the original sensor group and identifier.')
    # Se os discos não foram coletados, o motivo é obrigatório.
    storage = diagnostic.get('armazenamento') if isinstance(diagnostic,dict) else None
    if isinstance(storage,dict) and storage.get('coletado') is False and not (isinstance(storage.get('motivo_nao_coletado'),str) and storage['motivo_nao_coletado'].strip()):
        fail('$.dados.diagnostico.armazenamento.motivo_nao_coletado', 'REQUIRED', 'State why storage was not collected; this is not a broken-machine diagnosis.')
    # Contagens do processador não podem passar do limite que o banco aceita.
    if isinstance(config,dict) and isinstance(config.get('processador'),dict):
        cpu = config['processador']
        for key in ('processadores_logicos','nucleos_por_soquete','soquetes','threads_por_nucleo'):
            if type(cpu.get(key)) is int and cpu[key] > 2147483647: fail('$.dados.configuracao.processador.' + key, 'RANGE', 'CPU count exceeds the supported projection.')
        if all(type(cpu.get(k)) is int and cpu[k] > 0 for k in ('nucleos_por_soquete','soquetes')) and cpu['nucleos_por_soquete'] * cpu['soquetes'] > 2147483647:
            fail('$.dados.configuracao.processador', 'RANGE', 'CPU core projection exceeds the supported integer range.')
    return errors


# Converte a data/hora da coleta; exige fuso horário e aceita no máximo 5 minutos no futuro.
def received_instant(text, now):
    if type(text) is not str: raise ValueError('Invalid instant')
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2}(?:\.\d{1,6})?)?(?:Z|[+-]\d{2}:[0-5]\d)', text):
        raise ValueError('Unsupported instant representation')
    try:
        result = datetime.fromisoformat(text)
        if result.tzinfo is None or result.utcoffset() is None: raise ValueError('Missing timezone')
        result = result.astimezone(timezone.utc)
        if result > now + timedelta(minutes=5): raise ValueError('Future collection')
        return result
    except (ValueError, OverflowError):
        raise ValueError('Invalid instant') from None


# Separa só os campos "controlled" do relatório (os que formam a configuração revisada).
def controlled_projection(value):
    def select_fields(spec, item):
        if spec.get('comparison') == 'controlled': return item
        if spec['kind'] == 'object' and isinstance(item,dict):
            result = {}
            for key, child in spec['fields'].items():
                if key not in item: continue
                selected = select_fields(child, item[key])
                if selected is not UNSET: result[key] = selected
            return result if result else UNSET
        if spec['kind'] == 'array' and isinstance(item,list):
            selected = [select_fields(spec['item'], child) for child in item]
            return selected if selected and all(child is not UNSET for child in selected) else UNSET
        return UNSET
    selected = select_fields(REPORT_SCHEMA, value)
    return selected if selected is not UNSET else {}


# Resumos gravados com a coleta: assinatura dos campos controlados e dados do processador, placa, kernel e firmware.
def observed_projections(value):
    config = value['dados']['configuracao']
    cpu, board = config['processador'], config['placa_mae']
    system = config.get('sistema', {})
    firmware = system.get('firmware', {})
    secure = firmware.get('secure_boot', {})
    cores = cpu.get('nucleos_por_soquete') * cpu.get('soquetes') if all(cpu.get(key) is not None for key in ('nucleos_por_soquete','soquetes')) else None
    return dict(comparison_version=1, controlled_signature=content_hash(canonical_json(controlled_projection(value))),
        cpu_cores=cores, cpu_threads=cpu.get('processadores_logicos'), cpu_architecture=cpu.get('arquitetura'),
        motherboard_total_memory_slots=board.get('total_slots_memoria'), kernel_version=system.get('kernel'),
        # Unavailable queries are history, not a new known observation. This
        # receipt never applies/deletes inventory state or emits change notices;
        # future processing must retain the latest known reference separately.
        boot_mode=firmware.get('modo'), secure_boot_state=None if secure.get('disponivel') is False else secure.get('estado'))


# Lista todos os campos do contrato com origem, unidade e destino (documentação gerada pelo código).
def contract_fields():
    """Machine-readable origin -> expected view -> projection/unit/condition map."""
    result = []
    def walk(spec, path, origin=None):
        origin = spec.get('origin') or origin
        kind = spec['kind']
        if kind == 'object':
            for key, child in spec['fields'].items(): walk(child, path + '.' + key, origin + '.' + key if origin else None)
        elif kind == 'array': walk(spec['item'], path + '[]', origin + '[]' if origin else None)
        else:
            result.append({'origin': None if spec.get('technical') and not spec.get('origin') else origin or 'approved envelope: ' + path,
                'view': path, **{key:value for key,value in spec.items() if key != 'kind'}, 'type':kind,
                'receipt_destination': 'coleta.relatorio',
                'signature_destination': 'coleta.assinatura_controlada' if spec.get('comparison') == 'controlled' else None})
            if kind == 'sensors':
                result.append({'origin': origin + '.{sensor}', 'view': path + '.{sensor}', 'type':'number',
                    'nullable':False, 'unit':'Celsius', 'receipt_destination':'coleta.relatorio',
                    'meaning':'Original sensor identifier; physical attribution is not inferred'})
    walk(REPORT_SCHEMA, '$')
    return result
