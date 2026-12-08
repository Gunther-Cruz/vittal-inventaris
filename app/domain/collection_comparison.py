"""Pure business comparison, independent of receipt hashing and persistence.

Public API:
  project_confirmed_configuration(mapping): T09 using the existing English
    attribute/reader names (cpu_manufacturer, cpu_model, motherboard_manufacturer,
    motherboard_model, bios_manufacturer, bios_version, bios_date, os_identifier,
    os_version, memory_modules, storage_devices). RAM/disks retain J1 keys.
  project_observation(report): target view v1, never native Telemetry conversion.
  compare_collection(confirmed, report, current_observations=None): compare the
    explicit confirmed mapping and report. current_observations maps KERNEL,
    BOOT, SECURE_BOOT, VIDEO, AUDIO, REDE, USB to their respective current source
    reports (view v1), or None for an unknown reference. It selects no DB state.

Results are detached dictionaries with algorithm identity/version, controlled
before/after projections, group comparisons, changed_groups, observed groups,
field errors and ambiguities. Availability distinguishes ABSENT, NULL, KNOWN,
UNAVAILABLE and INVALID. Status is EQUAL, DIFFERENT, NOT_OBSERVED or INDETERMINATE.
Only two valid KNOWN observations can compare. An initial known observation has
no prior reference: INDETERMINATE/NO_REFERENCE, never a fabricated change.
Invalid reported comparators make valid=False and changed_groups empty. Group
facts remain diagnostic; they never direct persistence, OS or an executed action.

The own algorithm version is NOT comparison_version/signature v1 from receipts.
No hash is read/recalculated, input mutated, units converted or physical identity
inferred. Firmware differences describe distributions within a composition, not
proof of flashing/replacing the same unit. Unsupported CPU spellings retain an
explicit conference requirement. This is not a replacement for view validation
12.1: absent optional groups are not made globally mandatory or removals here.
Essential CPU/board records and RAM/disk containers are nevertheless required
by this comparison contract too; missing/null essentials invalidate the result.
"""
from collections import Counter
from collections.abc import Mapping
from copy import deepcopy
from datetime import date
import re

from app.domain.ram import RAM_FIELDS as _RAM_FIELDS, RAM_NULLABLE_FIELDS as _RAM_NULLABLE

# Nome e versão do algoritmo de comparação.
ALGORITHM_NAME='vittal.collection-comparison'
ALGORITHM_VERSION=2
# Grupos controlados (mudança precisa de revisão do técnico) e grupos só observados.
CONTROLLED_GROUPS=('CPU','PLACA_MAE','RAM','DISCO','BIOS','FIRMWARE_DISCO','SO')
OBSERVED_GROUPS=('KERNEL','BOOT','SECURE_BOOT','VIDEO','AUDIO','REDE','USB')
_MISSING=object()
_INVALID=object()
# Campos comparados em cada grupo (processador, placa, BIOS, sistema e disco).
_CPU_FIELDS={'fabricante_id':'text','modelo':'text'}
_BOARD_FIELDS={'fabricante':'text','modelo':'text'}
_BIOS_FIELDS={'fabricante':'text','versao':'text','data':'date'}
_OS_FIELDS={'id':'text','version_id':'text'}
_DISK_FIELDS={'fabricante':'text','modelo':'text','capacidade_bytes':'quantity','tipo':'text','firmware':'text'}
# Campos que definem a "composição" de um disco (sem o firmware).
_DISK_COMPOSITION=('fabricante','modelo','capacidade_bytes','tipo')
# Nomes de fabricante que significam a mesma empresa (ex.: GenuineIntel = Intel).
# Explicit vendor identifiers/legal-name aliases, never a fuzzy global rule.
_CPU_VENDORS={'intel':'intel','intel corporation':'intel','genuineintel':'intel',
    'amd':'amd','authenticamd':'amd','advanced micro devices, inc.':'amd','advanced micro devices, inc':'amd'}
_BOARD_VENDORS={'asus':'asus','asustek computer inc.':'asus','asustek computer inc':'asus',
    'gigabyte':'gigabyte','gigabyte technology co., ltd.':'gigabyte','gigabyte technology co., ltd':'gigabyte'}
# Padrões para reconhecer modelos de processador Intel Core, Ryzen e Athlon.
_INTEL=re.compile(r'(?<![a-z0-9])i([3579])(?:\s*-\s*|\s+)([0-9]{4,5})([a-z0-9]{0,3})(?![a-z0-9])')
_RYZEN=re.compile(r'(?<![a-z0-9])ryzen\s+([3579])(?:\s*-\s*|\s+)([0-9]{4,5})([a-z0-9]{0,3})(?![a-z0-9])')
_INTEL_SUFFIXES={'','t','k','s','u','h','hq','hk','f','kf','ks','x','xe','y','p','g','g1','g4','g7'}
_RYZEN_SUFFIXES={'','x','xt','x3d','g','ge','u','h','hs','hx','f'}
# Version 2 accepts only complete, anchored declared formats. The optional
# wrappers are the presentation used in the current Telemetry samples; no
# substring search or generic punctuation/word deletion establishes identity.
_INTEL_PRESENTATION=re.compile(
    r'(?:(?:intel(?:\s*\(r\))?\s+)?core(?:\s*\(tm\))?\s+)?'
    r'i([3579])(?:\s*-\s*|\s+)([0-9]{4,5})([a-z][a-z0-9]{0,2})?'
    r'(?:\s+cpu(?:\s+@\s+[0-9]+(?:\.[0-9]+)?\s*ghz)?)?')
_RYZEN_PRESENTATION=re.compile(
    r'(?:amd\s+)?ryzen\s+([3579])(?:\s*-\s*|\s+)([0-9]{4,5})([a-z][a-z0-9]{0,2})?')
_ATHLON_PRESENTATION=re.compile(
    r'(?:amd\s+)?athlon(?:\s*\(tm\))?\s+ii\s+x2(?:\s*-\s*|\s+)(b[0-9]{2})(?:\s+processor)?')


# Acrescenta um erro de comparação na lista.
def _error(errors,side,group,path,code,message):
    errors.append({'side':side,'group':group,'field':path,'code':code,'message':message})


# Descreve a situação de um valor: ausente, null, conhecido ou inválido.
def _state(value=_MISSING,invalid=False):
    availability='INVALID' if invalid or value is _INVALID else 'ABSENT' if value is _MISSING else 'NULL' if value is None else 'KNOWN'
    result={'availability':availability}
    if value is not _MISSING and value is not _INVALID: result['value']=deepcopy(value)
    return result


# Navega no relatório por uma sequência de chaves, anotando erro se o caminho não for um objeto.
def _path(value,keys,errors,side,group,prefix='$.dados.configuracao'):
    for key in keys:
        if value is _MISSING or value is None or value is _INVALID: return value
        if not isinstance(value,Mapping):
            _error(errors,side,group,prefix,'TYPE','Expected a reported object.')
            return _INVALID
        value=value.get(key,_MISSING); prefix+='.'+key
    return value


# Pega o bloco "dados.configuracao" do relatório; sem ele a comparação é inválida.
def _configuration(report,errors,side):
    if not isinstance(report,Mapping):
        _error(errors,side,'REPORT','$','TYPE','Provide a target-view report mapping.')
        return _INVALID
    value=_path(report,('dados','configuracao'),errors,side,'REPORT','$')
    if value is _MISSING or value is None:
        _error(errors,side,'REPORT','$.dados.configuracao','REQUIRED','Provide the explicit target-view configuration object.')
        return _INVALID
    if value is not _INVALID and not isinstance(value,Mapping):
        _error(errors,side,'REPORT','$.dados.configuracao','TYPE','Expected a target-view configuration object.')
        return _INVALID
    return value


# Lê um registro de comparação (ex.: fabricante e modelo) e confere cada campo: presente, não nulo e do tipo certo.
def _record(raw,fields,errors,side,group,path,required=False,nullable=frozenset()):
    if raw is _MISSING or raw is None:
        if required:
            _error(errors,side,group,path,'REQUIRED_CONTAINER' if raw is _MISSING else 'NULL_CONTAINER',
                'This essential comparator record is required and cannot be null.')
        return _state(raw,invalid=required)
    if raw is _INVALID: return _state(raw)
    if not isinstance(raw,Mapping):
        _error(errors,side,group,path,'TYPE','Expected a comparator record.'); return _state(_INVALID)
    start=len(errors); value={}
    for key,kind in fields.items():
        item=raw.get(key,_MISSING)
        field=path+'.'+key
        field_group='FIRMWARE_DISCO' if group=='DISCO' and key=='firmware' else group
        # Campo que o produtor pode não conhecer (ex.: modelo do pente de RAM): ausente ou null é "não informado".
        if item is _MISSING and key in nullable:
            value[key]=None; continue
        if item is _MISSING:
            _error(errors,side,field_group,field,'REQUIRED','A reported record requires this comparator.'); continue
        value[key]=deepcopy(item)
        if item is None and key in nullable: continue
        if item is None:
            _error(errors,side,field_group,field,'NULL_COMPARATOR','A reported comparator cannot be null.'); continue
        if kind=='quantity':
            if type(item) is not int or not 0<item<=9223372036854775807:
                _error(errors,side,field_group,field,'QUANTITY','Expected an exact positive integer in the original bytes/Hz unit.')
        elif not isinstance(item,str) or not item.strip():
            _error(errors,side,field_group,field,'TEXT','Expected a nonempty declared text comparator.')
        elif kind=='date':
            try:
                if not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}',item): raise ValueError()
                date.fromisoformat(item)
            except ValueError: _error(errors,side,field_group,field,'DATE','Expected an unambiguous ISO calendar date.')
    return _state(value,invalid=len(errors)!=start)


# Lê uma lista de registros (módulos de RAM, discos, dispositivos) e confere cada um.
def _records(raw,fields,errors,side,group,path,hardware=False,required=False,nullable=frozenset()):
    if raw is _MISSING or raw is None:
        if required:
            _error(errors,side,group,path,'REQUIRED_CONTAINER' if raw is _MISSING else 'NULL_CONTAINER',
                'This essential occurrence array is required and cannot be null.')
        return _state(raw,invalid=required)
    if raw is _INVALID: return _state(raw)
    if not isinstance(raw,list):
        _error(errors,side,group,path,'TYPE','Expected an occurrence array.'); return _state(_INVALID)
    start=len(errors); values=[]
    for index,row in enumerate(raw):
        record_path=f'{path}[{index}]'
        if hardware:
            row=row.get('hardware',_MISSING) if isinstance(row,Mapping) else _MISSING
            record_path+='.hardware'
        if not isinstance(row,Mapping):
            _error(errors,side,group,record_path,'RECORD','Every reported occurrence requires its comparator object.')
            values.append({}); continue
        state=_record(row,fields,errors,side,group,record_path,nullable=nullable); values.append(state.get('value',{}))
    return _state(values,invalid=len(errors)!=start)


# LADO "ANTES": transforma a configuração confirmada do gabinete no formato da comparação.
def project_confirmed_configuration(configuration):
    """Explicit T09 attribute-name adapter; no ORM access or inferred defaults."""
    errors=[]
    if not isinstance(configuration,Mapping):
        _error(errors,'before','REFERENCE','$','TYPE','Provide the confirmed T09 attribute mapping.')
        configuration={}
    def values(mapping):
        return {key:deepcopy(configuration[source]) for key,source in mapping.items() if source in configuration}
    # Pega os campos de processador, placa-mãe, BIOS e sistema da configuração confirmada.
    cpu=values({'fabricante_id':'cpu_manufacturer','modelo':'cpu_model'})
    board=values({'fabricante':'motherboard_manufacturer','modelo':'motherboard_model'})
    bios=values({'fabricante':'bios_manufacturer','versao':'bios_version','data':'bios_date'})
    if type(bios.get('data')) is date: bios['data']=bios['data'].isoformat()
    system=values({'id':'os_identifier','version_id':'os_version'})
    groups={name:_record(value,fields,errors,'before',name,'$.confirmed.'+name) for name,value,fields in (
        ('CPU',cpu,_CPU_FIELDS),('PLACA_MAE',board,_BOARD_FIELDS),('BIOS',bios,_BIOS_FIELDS),('SO',system,_OS_FIELDS))}
    # RAM e discos da configuração confirmada não podem estar vazios.
    for group,key,fields in (('RAM','memory_modules',_RAM_FIELDS),('DISCO','storage_devices',_DISK_FIELDS)):
        state=_records(configuration.get(key,_MISSING),fields,errors,'before',group,'$.confirmed.'+key,
            nullable=_RAM_NULLABLE if group=='RAM' else frozenset())
        if state['availability'] in ('ABSENT','NULL') or (state['availability']=='KNOWN' and not state['value']):
            _error(errors,'before',group,'$.confirmed.'+key,'REFERENCE_REQUIRED','Confirmed configuration requires nonempty occurrences.')
            state['availability']='INVALID'
        groups[group]=state
    groups['FIRMWARE_DISCO']=deepcopy(groups['DISCO'])
    return {'controlled':groups,'errors':errors}


# Lê o Secure Boot: ativado, desativado ou consulta indisponível.
def _secure_boot(raw,errors,side):
    if raw is _MISSING or raw is None or raw is _INVALID: return _state(raw)
    path='$.dados.configuracao.sistema.firmware.secure_boot'; start=len(errors)
    if not isinstance(raw,Mapping):
        _error(errors,side,'SECURE_BOOT',path,'TYPE','Expected a Secure Boot query object.'); return _state(_INVALID)
    value={key:deepcopy(raw[key]) for key in ('estado','disponivel','codigo_saida','motivo','contexto') if key in raw}
    available=raw.get('disponivel',_MISSING); state=raw.get('estado',_MISSING)
    if available is not _MISSING and type(available) is not bool:
        _error(errors,side,'SECURE_BOOT',path+'.disponivel','TYPE','Availability must be an explicit boolean when reported.')
    if available is False and state is None and len(errors)==start:
        result=_state(value); result['availability']='UNAVAILABLE'; return result
    if state is _MISSING or state not in ('ATIVADO','DESATIVADO'):
        _error(errors,side,'SECURE_BOOT',path+'.estado','STATE','A known state must be ATIVADO/DESATIVADO; only explicit unavailability permits null.')
    if available is False:
        _error(errors,side,'SECURE_BOOT',path,'CONTRADICTION','An unavailable query cannot assert a known or empty state.')
    return _state(value,invalid=len(errors)!=start)


# Lê um grupo observado (kernel, boot, Secure Boot, vídeo, áudio, rede ou USB) do relatório.
def _observed(config,group,errors,side):
    paths={'KERNEL':('sistema','kernel'),'BOOT':('sistema','firmware','modo'),
        'SECURE_BOOT':('sistema','firmware','secure_boot'),'VIDEO':('video','dispositivos'),
        'AUDIO':('audio','dispositivos'),'REDE':('rede','interfaces'),'USB':('usb','dispositivos')}
    path=paths[group]; raw=_path(config,path,errors,side,group)
    if group=='SECURE_BOOT': return _secure_boot(raw,errors,side)
    if group in ('KERNEL','BOOT'):
        if raw is _MISSING or raw is _INVALID: return _state(raw)
        # These are scalar comparators: a reported null differs from an absent
        # parent group and cannot be compared as None == None.
        if raw is None:
            _error(errors,side,group,'$.dados.configuracao.'+'.'.join(path),'NULL_COMPARATOR','A reported comparator cannot be null.')
            return _state(None,invalid=True)
        checked=_record({'value':raw},{'value':'text'},errors,side,group,'$.dados.configuracao.'+'.'.join(path))
        return _state(raw,invalid=checked['availability']=='INVALID')
    return _records(raw,_BOARD_FIELDS,errors,side,group,'$.dados.configuracao.'+'.'.join(path),hardware=group=='REDE')


# LADO "DEPOIS": tira do JSON recebido só os campos usados na comparação.
def project_observation(report):
    """Project only comparison fields; preserve omissions, nulls and occurrences."""
    errors=[]; config=_configuration(report,errors,'after')
    groups={}
    # Processador e placa-mãe são obrigatórios; BIOS e sistema entram se vierem.
    for group,path,fields in (('CPU',('processador',),_CPU_FIELDS),('PLACA_MAE',('placa_mae',),_BOARD_FIELDS),
        ('BIOS',('placa_mae','bios'),_BIOS_FIELDS),('SO',('sistema','sistema_operacional'),_OS_FIELDS)):
        groups[group]=_record(_path(config,path,errors,'after',group),fields,errors,'after',group,
            '$.dados.configuracao.'+'.'.join(path),required=group in ('CPU','PLACA_MAE'))
    # RAM e discos são obrigatórios e não podem vir vazios.
    for group,path,fields in (('RAM',('memoria','modulos'),_RAM_FIELDS),('DISCO',('armazenamento','dispositivos'),_DISK_FIELDS)):
        groups[group]=_records(_path(config,path,errors,'after',group),fields,errors,'after',group,
            '$.dados.configuracao.'+'.'.join(path),required=True,nullable=_RAM_NULLABLE if group=='RAM' else frozenset())
        if groups[group]['availability']=='KNOWN' and not groups[group]['value']:
            _error(errors,'after',group,'$.dados.configuracao.'+'.'.join(path),'REQUIRED_ITEMS','Reported essential hardware requires nonempty occurrences.')
            groups[group]['availability']='INVALID'
    groups['FIRMWARE_DISCO']=deepcopy(groups['DISCO'])
    observed={group:_observed(config,group,errors,'after') for group in OBSERVED_GROUPS}
    provenance={key:deepcopy(report[key]) for key in ('origem','perfil','coletado_em') if isinstance(report,Mapping) and key in report}
    return {'controlled':groups,'observed':observed,'provenance':provenance,'errors':errors}


# Decide se um grupo pode ser comparado: precisa de valor válido e conhecido dos dois lados.
def _comparison(before,after):
    result={'before':deepcopy(before),'after':deepcopy(after),'compared':False,
        'valid':before['availability']!='INVALID' and after['availability']!='INVALID'}
    # Valor inválido: indeterminado. Não observado na coleta: NOT_OBSERVED. Sem referência anterior: indeterminado.
    if not result['valid']: status,reason='INDETERMINATE','INVALID_COMPARATOR'
    elif after['availability']!='KNOWN': status,reason='NOT_OBSERVED',after['availability']
    elif before['availability']!='KNOWN': status,reason='INDETERMINATE','NO_REFERENCE'
    else: status,reason='EQUAL','DECLARED_VALUES'; result['compared']=True
    result.update(status=status,reason=reason)
    return result


# Junta espaços repetidos e passa para minúsculas.
def _spaces(value): return ' '.join(value.split()).lower()


# Versão 1: reconhece o modelo do processador procurando o padrão dentro do texto.
def _cpu_model(value):
    text=_spaces(value); matches=[]
    for pattern,family,suffixes in ((_INTEL,'intel-core',_INTEL_SUFFIXES),(_RYZEN,'amd-ryzen',_RYZEN_SUFFIXES)):
        for match in pattern.finditer(text):
            if match.group(3) in suffixes:
                identity=(family,*match.groups())
                separator='i'+match.group(1)+'-' if family=='intel-core' else 'ryzen '+match.group(1)+'-'
                representation=text[:match.start()]+separator+match.group(2)+match.group(3)+text[match.end():]
                matches.append((identity,representation))
    return (matches[0] if len(matches)==1 else (None,text))


# Versão 2: reconhece o modelo do processador só se o texto inteiro bater com um formato conhecido.
def _cpu_model_v2(value):
    """Return a complete recognized model key, otherwise the declared spelling.

    Core i3/i5/i7/i9 and Ryzen 3/5/7/9 retain all numeric/suffix tokens.
    The observed Athlon II X2 Bnn format retains generation, X2 and Bnn.
    Unknown context, suffix or family is never removed to find a familiar token.
    The original strings remain in the before/after projections.
    """
    text=_spaces(value)
    for pattern,family,suffixes in ((_INTEL_PRESENTATION,'intel-core',_INTEL_SUFFIXES),
        (_RYZEN_PRESENTATION,'amd-ryzen',_RYZEN_SUFFIXES)):
        match=pattern.fullmatch(text)
        if match:
            tier,number,suffix=match.groups(); suffix=suffix or ''
            if suffix in suffixes:
                identity=(family,tier,number,suffix)
                prefix='i'+tier+'-' if family=='intel-core' else 'ryzen '+tier+'-'
                return identity,prefix+number+suffix
    match=_ATHLON_PRESENTATION.fullmatch(text)
    if match:
        return ('amd-athlon','ii','x2',match.group(1)),'athlon ii x2 '+match.group(1)
    return None,text


# Compara o processador: fabricante (com apelidos) e modelo reconhecido; na dúvida, pede conferência.
def _cpu(before,after,ambiguities,algorithm_version):
    result=_comparison(before,after)
    if not result['compared']: return result
    left,right=before['value'],after['value']
    lvendor,rvendor=_spaces(left['fabricante_id']),_spaces(right['fabricante_id'])
    lv,rv=_CPU_VENDORS.get(lvendor,lvendor),_CPU_VENDORS.get(rvendor,rvendor)
    # Fabricante igual, diferente ou indeterminado (se algum nome não é conhecido).
    vendor='EQUAL' if lv==rv else 'DIFFERENT' if lvendor in _CPU_VENDORS and rvendor in _CPU_VENDORS else 'INDETERMINATE'
    normalizer=_cpu_model if algorithm_version==1 else _cpu_model_v2
    li,lm=normalizer(left['modelo']); ri,rm=normalizer(right['modelo'])
    # Modelo: mesmo texto é igual; dois modelos reconhecidos e diferentes é mudança; senão, indeterminado.
    model='EQUAL' if lm==rm else 'DIFFERENT' if li is not None and ri is not None and li!=ri else 'INDETERMINATE'
    result['representations']={'before':{'manufacturer':lv,'model':lm},'after':{'manufacturer':rv,'model':rm}}
    result['components']={'manufacturer':vendor,'model':model}
    result['status']='DIFFERENT' if 'DIFFERENT' in (vendor,model) else 'INDETERMINATE' if 'INDETERMINATE' in (vendor,model) else 'EQUAL'
    result['reason']='CONSERVATIVE_CPU_KEYS'
    if algorithm_version==2:
        result['recognized']={'manufacturer_before':lvendor in _CPU_VENDORS,'manufacturer_after':rvendor in _CPU_VENDORS,
            'model_before':li is not None,'model_after':ri is not None}
        if lvendor not in _CPU_VENDORS or rvendor not in _CPU_VENDORS:
            ambiguities.append({'group':'CPU','code':'UNREGISTERED_MANUFACTURER',
                'message':'No alias is registered for a declared manufacturer; only identical normalized declarations establish equality.'})
    # Se não deu para decidir, marca como ambíguo e exige conferência do técnico.
    if 'INDETERMINATE' in (vendor,model):
        message=('Declared spellings require conference; no fuzzy identity was inferred.' if algorithm_version==1 else
            'Manufacturer/model spelling is outside the recognized complete formats or aliases; equivalence was not established.')
        ambiguities.append({'group':'CPU','code':'UNRECOGNIZED_EQUIVALENCE','message':message})
        result['requires_conference']=True
        result['reason']='CPU_EQUIVALENCE_UNRESOLVED'
    return result


# Conta quantas vezes cada combinação de campos aparece (ex.: dois pentes de 8 GB iguais = 2).
def _counter(records,fields): return Counter(tuple(row[key] for key in fields) for row in records)


# Transforma essa contagem numa lista legível.
def _histogram(counter,fields):
    # Valores null (não informados) vêm antes dos conhecidos, sem comparar None com texto.
    def order(item): return tuple((False,0) if value is None else (True,value) for value in item[0])
    return [{'fields':dict(zip(fields,key)),'count':count} for key,count in sorted(counter.items(),key=order)]


# Agrupa os firmwares dos discos por composição (fabricante, modelo, capacidade e tipo).
def _firmware_groups(records):
    groups={}
    for row in records:
        key=tuple(row[field] for field in _DISK_COMPOSITION)
        groups.setdefault(key,Counter())[row['firmware']]+=1
    return groups


# COMPARA UM GRUPO entre a configuração confirmada e a coleta.
def _compare_group(before,after,group,ambiguities,algorithm_version=ALGORITHM_VERSION):
    if group=='CPU': return _cpu(before,after,ambiguities,algorithm_version)
    result=_comparison(before,after)
    if not result['compared']: return result
    left,right=before['value'],after['value']
    # Placa-mãe: compara fabricante (com apelidos) e modelo.
    if group=='PLACA_MAE':
        def board(value):
            vendor=_spaces(value['fabricante'])
            return (_BOARD_VENDORS.get(vendor,vendor),_spaces(value['modelo']))
        lvalue,rvalue=board(left),board(right)
        result['representations']={'before':lvalue,'after':rvalue}
        result['reason']='BOARD_VENDOR_AND_MODEL_KEYS'
    # RAM, discos e periféricos: compara as quantidades de cada combinação, sem depender da ordem.
    elif group in ('RAM','DISCO','VIDEO','AUDIO','REDE','USB'):
        fields=tuple(_RAM_FIELDS) if group=='RAM' else _DISK_COMPOSITION if group=='DISCO' else tuple(_BOARD_FIELDS)
        lvalue,rvalue=_counter(left,fields),_counter(right,fields)
        result['multisets']={'before':_histogram(lvalue,fields),'after':_histogram(rvalue,fields)}
        result['reason']='OCCURRENCE_MULTISETS'
    # Kernel, boot, sistema, BIOS e Secure Boot: compara o valor direto.
    else:
        lvalue,rvalue=(left['estado'],right['estado']) if group=='SECURE_BOOT' else (left,right)
    # Igual ou diferente.
    result['status']='EQUAL' if lvalue==rvalue else 'DIFFERENT'
    return result


# Compara o firmware dos discos, separado por composição; não afirma que é o mesmo disco físico.
def _firmware(before,after,ambiguities):
    result=_comparison(before,after)
    if not result['compared']: return result
    left,right=before['value'],after['value']
    lcomp,rcomp=_counter(left,_DISK_COMPOSITION),_counter(right,_DISK_COMPOSITION)
    lfirmware,rfirmware=_firmware_groups(left),_firmware_groups(right)
    result['physical_identity_proven']=False; result['correspondences']=[]
    changed=False; incomplete=False; duplicate_identity=False
    # Para cada composição de disco, só compara o firmware se a quantidade de discos for a mesma nos dois lados.
    for combination in sorted(set(lcomp)|set(rcomp)):
        lfw=lfirmware.get(combination,Counter()); rfw=rfirmware.get(combination,Counter())
        comparable=lcomp[combination]==rcomp[combination] and lcomp[combination]>0
        status=('EQUAL' if lfw==rfw else 'DIFFERENT') if comparable else 'INDETERMINATE'
        result['correspondences'].append({'composition':dict(zip(_DISK_COMPOSITION,combination)),
            'before_firmware':[{'value':key,'count':count} for key,count in sorted(lfw.items())],
            'after_firmware':[{'value':key,'count':count} for key,count in sorted(rfw.items())],
            'status':status,'physical_identity_proven':False})
        changed=changed or status=='DIFFERENT'; incomplete=incomplete or not comparable
        duplicate_identity=duplicate_identity or max(lcomp[combination],rcomp[combination])>1
        # Se a composição mudou ou há discos idênticos repetidos, marca como ambíguo.
        if not comparable or max(lcomp[combination],rcomp[combination])>1:
            ambiguities.append({'group':'FIRMWARE_DISCO','code':'COMPOSITION_CHANGED' if not comparable else 'DUPLICATE_PHYSICAL_IDENTITY',
                'composition':dict(zip(_DISK_COMPOSITION,combination)),
                'message':'Only composition/firmware distributions are known; no unit pairing or performed action is proven.'})
    # Resultado: indeterminado se não deu para comparar, diferente se algum firmware mudou, igual caso contrário.
    result['status']='INDETERMINATE' if incomplete else 'DIFFERENT' if changed else 'EQUAL'
    result['reason']='COMPOSITION_NOT_COMPARABLE' if incomplete else 'FIRMWARE_DISTRIBUTIONS'
    result['identity_ambiguous']=incomplete or duplicate_identity
    result['requires_conference']=incomplete or (changed and duplicate_identity)
    return result


# COMPARA A CONFIGURAÇÃO CONFIRMADA COM A COLETA RECEBIDA e devolve o resultado de cada grupo.
def compare_collection(confirmed,report,current_observations=None,*,algorithm_version=ALGORITHM_VERSION):
    """Return detached facts; v1 remains available for its original persisted binding.

    New comparisons default to v2. Callers interpreting existing evidence must
    supply the version resolved from that evidence/context, never reinterpret
    binding 2 as v2 or rewrite a historical receipt/signature/proposal.
    """
    # Só existem as versões 1 e 2 do algoritmo.
    if type(algorithm_version) is not int or algorithm_version not in (1,2):
        raise ValueError('Unsupported collection comparison algorithm version.')
    # Monta o "antes" (configuração confirmada) e o "depois" (coleta).
    before=project_confirmed_configuration(confirmed); after=project_observation(report)
    errors=before['errors']+after['errors']; ambiguities=[]
    # Compara cada grupo controlado: CPU, placa-mãe, RAM, disco, BIOS, firmware dos discos e sistema.
    controlled={group:(_firmware(before['controlled'][group],after['controlled'][group],ambiguities)
        if group=='FIRMWARE_DISCO' else _compare_group(before['controlled'][group],after['controlled'][group],group,ambiguities,algorithm_version))
        for group in CONTROLLED_GROUPS}
    # Grupos observados são comparados com a última coleta conhecida de cada grupo.
    if current_observations is None: current_observations={}
    if not isinstance(current_observations,Mapping):
        _error(errors,'current','OBSERVED','$','TYPE','Provide current source reports keyed by observed group.')
        current_observations={}
    observed={}
    for group in OBSERVED_GROUPS:
        source=current_observations.get(group,_MISSING)
        if source is _MISSING or source is None: previous=_state(source)
        else: previous=_observed(_configuration(source,errors,'current'),group,errors,'current')
        observed[group]=_compare_group(previous,after['observed'][group],group,ambiguities)
    # Se houve erro, a comparação é inválida e não aponta nenhuma mudança.
    valid=not errors
    # Devolve o resultado: grupos que mudaram, erros, ambiguidades, origem da coleta e limitações.
    return {'algorithm':{'name':ALGORITHM_NAME,'version':algorithm_version},'valid':valid,
        'before':deepcopy(before['controlled']),'after':deepcopy(after['controlled']),
        'controlled':controlled,'observed':observed,
        'changed_groups':[group for group in CONTROLLED_GROUPS if controlled[group]['status']=='DIFFERENT'] if valid else [],
        'observed_changed_groups':[group for group in OBSERVED_GROUPS if observed[group]['status']=='DIFFERENT'] if valid else [],
        'errors':errors,'ambiguities':ambiguities,'provenance':after['provenance'],
        'limitations':['No physical component identity or performed maintenance is established.',
            'Observed operating system does not establish installation on a disk.',
            'Availability and indeterminate correspondence must be handled by a future consumer; no state is applied here.']}
