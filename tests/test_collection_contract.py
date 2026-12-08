"""Independent approved-field examples, adversarial parsing and exact receipts."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import json
from pathlib import Path
import unittest
from app.domain.collection_json import parse_report, canonical_json, content_hash, MAX_UPLOAD_BYTES
from app.domain.collection_contract import validate_report, observed_projections, controlled_projection, received_instant

FIXTURES=Path(__file__).parent/'fixtures'
NOW=datetime(2026,11,16,12,tzinfo=timezone.utc)
UNSET_AVAILABILITY=object()


def fixture(name='complete'):
    return json.loads((FIXTURES/f'collection_v1_{name}.json').read_text(encoding='utf-8'))


def raw(value): return json.dumps(value,ensure_ascii=False,allow_nan=False)


def numeric_raw(token,identity='synthetic-numeric'):
    """Place a literal JSON number without passing through a float serializer."""
    value=fixture('minimal'); value['id_coleta']=identity
    value['dados']['configuracao']['processador']['bogomips']='SYNTHETIC_NUMERIC_TOKEN'
    return raw(value).replace('"SYNTHETIC_NUMERIC_TOKEN"',token)


def errors(value):
    parsed=parse_report(raw(value))
    return list(parsed.errors) or validate_report(parsed.value,NOW)


class CollectionContractTestCase(unittest.TestCase):
    def test_r121_01_extreme_decimal_conversion_is_controlled_and_has_no_partial_identity(self):
        for exponent in ('9999999999999999999999999999999','-9999999999999999999999999999999'):
            parsed=parse_report(numeric_raw('1e'+exponent))
            self.assertEqual('JSON_LIMIT',parsed.errors[0]['codigo'])
            self.assertIsNone(parsed.value); self.assertIsNone(parsed.digest); self.assertIsNone(parsed.canonical_text)
            self.assertNotIn(exponent,raw(parsed.errors)); self.assertNotIn('synthetic-numeric',raw(parsed.errors))

    def test_r121_02_numeric_domain_is_closed_under_its_own_canonical_form(self):
        cases=(('1e254',True),('1e255',False),('1e300',False),('1e-300',True),('1e-301',False),
            ('9'*255+'.0',True),('9'*256+'.0',False),('1.2500',True),('1.25e-2',True))
        for token,accepted in cases:
            with self.subTest(token=token):
                parsed=parse_report(numeric_raw(token))
                self.assertEqual(accepted,not parsed.errors)
                if accepted:
                    again=parse_report(parsed.canonical_text)
                    self.assertFalse(again.errors); self.assertEqual(parsed.digest,again.digest)
                    self.assertEqual(parsed.value,again.value)
                    self.assertEqual([],validate_report(parsed.value,NOW))
                else:
                    self.assertEqual('JSON_LIMIT',parsed.errors[0]['codigo'])
                    self.assertIsNone(parsed.value); self.assertIsNone(parsed.digest)

    def test_r121_03_decimal_zero_matches_jsonb_without_merging_integer_and_decimal(self):
        zero=parse_report(numeric_raw('0.0'))
        for token in ('-0.0','0.0','0e3','-0e-300'):
            parsed=parse_report(numeric_raw(token))
            self.assertFalse(parsed.errors); self.assertEqual(zero.digest,parsed.digest)
            again=parse_report(parsed.canonical_text)
            self.assertEqual(zero.digest,again.digest)
        integer=parse_report(numeric_raw('-0'))
        self.assertEqual(integer.digest,parse_report(numeric_raw('0')).digest)
        self.assertNotEqual(integer.digest,zero.digest)
        precise=parse_report(numeric_raw('0.12345678901234567890123456789'))
        self.assertEqual(Decimal('0.12345678901234567890123456789'),
            precise.value['dados']['configuracao']['processador']['bogomips'])

    def test_secure_boot_unavailable_is_explicit_history_not_a_known_observation(self):
        for state in ('ATIVADO','DESATIVADO'):
            for available in (True,UNSET_AVAILABILITY):
                value=fixture(); secure=value['dados']['configuracao']['sistema']['firmware']['secure_boot']
                secure.update(estado=state)
                if available is UNSET_AVAILABILITY: secure.pop('disponivel',None)
                else: secure['disponivel']=available
                self.assertEqual([],errors(value))
                self.assertEqual(state,observed_projections(parse_report(raw(value)).value)['secure_boot_state'])
        value=fixture('unavailable')
        self.assertEqual([],errors(value))
        secure=value['dados']['configuracao']['sistema']['firmware']['secure_boot']
        self.assertIsNone(secure['estado']); self.assertIs(secure['disponivel'],False)
        self.assertIsNone(observed_projections(parse_report(raw(value)).value)['secure_boot_state'])
        self.assertEqual(observed_projections(parse_report(raw(fixture('history'))).value)['controlled_signature'],
            observed_projections(parse_report(raw(value)).value)['controlled_signature'])
        for available,state in ((False,'ATIVADO'),(False,'DESATIVADO'),(False,''),(False,'unknown'),
            (True,None),(True,''),(True,False),(True,'unknown'),('false',None),(0,None),(None,'ATIVADO')):
            changed=fixture(); changed['dados']['configuracao']['sistema']['firmware']['secure_boot'].update(
                disponivel=available,estado=state)
            self.assertTrue(errors(changed),(available,state))
        for available in (False,True):
            changed=fixture(); secure=changed['dados']['configuracao']['sistema']['firmware']['secure_boot']
            secure['disponivel']=available; del secure['estado']; self.assertTrue(errors(changed))
        changed=fixture('unavailable')
        del changed['dados']['configuracao']['armazenamento']['dispositivos'][0]['fabricante']
        self.assertTrue(errors(changed))

    def test_new_history_preserves_context_without_comparison_or_machine_diagnosis(self):
        value=fixture('history'); self.assertEqual([],errors(value))
        first=observed_projections(parse_report(raw(fixture())).value)
        current=observed_projections(parse_report(raw(value)).value)
        self.assertEqual(first,current)
        self.assertEqual(2,len(value['dados']['testes']['processador']['teste_estresse']['estagios']))
        memory=value['dados']['testes']['memoria']['teste_estresse']
        self.assertEqual(30,memory['duracao_configurada_segundos'])
        self.assertEqual([],memory['estagios']); self.assertIsNone(memory['inicio_utc'])
        # Execution may be blocked, absent or null without fabricating results.
        for group in ('contexto','processador','memoria','armazenamento'):
            changed=fixture('history'); changed['dados']['testes'].pop(group)
            self.assertEqual([],errors(changed))
        changed=fixture('history'); changed['dados']['diagnostico']['resumo_sessao']=None
        self.assertEqual([],errors(changed))

    def test_new_history_types_units_allowlists_and_original_unknown_sensor_values(self):
        value=fixture('history'); readings=value['dados']['diagnostico']['leituras_nao_classificadas']
        self.assertEqual([1200.125,0.875],[r['valor_original'] for r in readings])
        self.assertEqual([],errors(value))
        mutations=(lambda v:v['dados']['testes']['contexto']['perfil_diagnostico'].update(memoria_fracao_disponivel=25),
            lambda v:v['dados']['testes']['contexto']['perfil_diagnostico'].update(cpu_workers_limite=True),
            lambda v:v['dados']['testes']['processador']['teste_estresse']['estagios'][0].update(duracao_real_segundos=-1),
            lambda v:v['dados']['testes']['memoria']['teste_estresse'].update(duracao_configurada_segundos='30s'),
            lambda v:v['dados']['testes']['processador']['teste_estresse']['estagios'][0].update(inicio_utc='2026-11-15T12:00:00'),
            lambda v:v['dados']['testes']['processador']['teste_estresse']['estagios'][0]['contagem_stress_ng'].update(falhos=-1),
            lambda v:v['dados']['testes']['contexto'].update(cadastro_id='excluded'),
            lambda v:v['dados']['testes']['contexto']['sanitizacao'][0].update(tratamento='RAW'),
            lambda v:v['dados']['diagnostico']['leituras_nao_classificadas'][0].update(unidade='Celsius'),
            lambda v:v['dados']['diagnostico']['leituras_nao_classificadas'][0].update(valor_original=True),
            lambda v:v['dados']['diagnostico']['leituras_nao_classificadas'][0].update(caminho_origem='invented-source'),
            lambda v:v['dados']['diagnostico']['leituras_nao_classificadas'][0].update(caminho_origem=[]),
            lambda v:v['dados']['diagnostico']['resumo_sessao'].update(unknown='not approved'))
        for mutate in mutations:
            changed=fixture('history'); mutate(changed); self.assertTrue(errors(changed))
        for sensor in ('synthetic::fan1','synthetic::vddgfx'):
            changed=fixture('history')
            changed['dados']['telemetria']['placa_mae']['sensores_temperatura_celsius']={sensor:1200}
            self.assertIn('UNCLASSIFIED_SENSOR',[e['codigo'] for e in errors(changed)])

    def test_complete_and_minimal_views_optional_tests_and_all_groups(self):
        for name in ('minimal','complete'):
            value=fixture(name)
            self.assertEqual([],errors(value))
        value=fixture(); value['perfil']='COM_CARGA'; value['dados']['testes']=None
        self.assertEqual([],errors(value))
        value['dados'].pop('testes'); value.pop('metadados')
        self.assertEqual([],errors(value))
        # A failed/unavailable test is reported information, not an import veto.
        self.assertFalse(fixture()['dados']['testes']['processador']['teste_estresse']['executado'])
        self.assertFalse(fixture()['dados']['testes']['memoria']['teste_estresse']['aprovado'])

    def test_ram_module_without_reported_manufacturer_or_model_is_accepted_and_compared(self):
        from app.domain.collection_comparison import compare_collection
        from app.domain.ram import summarize_memory, project_memory_modules
        value=fixture(); modules=value['dados']['configuracao']['memoria']['modulos']
        modules[0]['modelo']=None
        self.assertEqual([],errors(value))
        modules[0]['fabricante']=None
        self.assertEqual([],errors(value))
        absent=deepcopy(value); del absent['dados']['configuracao']['memoria']['modulos'][0]['modelo']
        self.assertEqual([],errors(absent))
        config=value['dados']['configuracao']; cpu,board=config['processador'],config['placa_mae']
        so=config['sistema']['sistema_operacional']
        confirmed={'cpu_manufacturer':cpu['fabricante_id'],'cpu_model':cpu['modelo'],
            'motherboard_manufacturer':board['fabricante'],'motherboard_model':board['modelo'],
            'bios_manufacturer':board['bios']['fabricante'],'bios_version':board['bios']['versao'],'bios_date':board['bios']['data'],
            'os_identifier':so['id'],'os_version':so['version_id'],
            'memory_modules':project_memory_modules(deepcopy(modules)),
            'storage_devices':[{k:d[k] for k in ('fabricante','modelo','capacidade_bytes','tipo','firmware')}
                for d in config['armazenamento']['dispositivos']]}
        same=compare_collection(confirmed,value)
        self.assertTrue(same['valid'],same.get('errors'))
        self.assertEqual('EQUAL',same['controlled']['RAM']['status'])
        changed=deepcopy(value); changed['dados']['configuracao']['memoria']['modulos'][0]['modelo']='KVR1333D3N9/4G'
        result=compare_collection(confirmed,changed)
        self.assertTrue(result['valid'],result.get('errors'))
        self.assertEqual('DIFFERENT',result['controlled']['RAM']['status'])
        self.assertIn('RAM',result['changed_groups'])
        # Campo ausente equivale a null: o mesmo pente não vira mudança.
        missing=compare_collection(confirmed,absent)
        self.assertTrue(missing['valid'],missing.get('errors'))
        self.assertEqual('EQUAL',missing['controlled']['RAM']['status'])
        summary=summarize_memory(project_memory_modules(modules))
        self.assertGreater(summary['ram_total_capacity_bytes'],0)

    def test_comparators_missing_and_null_by_group_reject_the_whole_input(self):
        cases=[('processador.fabricante_id',),('processador.modelo',),('placa_mae.fabricante',),('placa_mae.modelo',),
            ('placa_mae.bios.fabricante',),('placa_mae.bios.versao',),('placa_mae.bios.data',),
            ('memoria.modulos',0,'slot'),('memoria.modulos',0,'capacidade_bytes'),('memoria.modulos',0,'fabricante'),
            ('memoria.modulos',0,'modelo'),('memoria.modulos',0,'frequencia_hz'),
            ('armazenamento.dispositivos',0,'modelo'),('armazenamento.dispositivos',0,'capacidade_bytes'),
            ('armazenamento.dispositivos',0,'fabricante'),('armazenamento.dispositivos',0,'tipo'),('armazenamento.dispositivos',0,'firmware'),
            ('sistema.sistema_operacional.id',),('sistema.sistema_operacional.version_id',),('sistema.kernel',),
            ('sistema.firmware.modo',),('sistema.firmware.secure_boot.estado',),
            ('video.dispositivos',0,'fabricante'),('audio.dispositivos',0,'modelo'),('usb.dispositivos',0,'modelo'),
            ('rede.interfaces',0,'hardware.fabricante')]
        for case in cases:
            for missing in (True,False):
                # Fabricante/modelo do pente de RAM aceitam null ou ausência (SPD sem essa informação).
                if case in (('memoria.modulos',0,'fabricante'),('memoria.modulos',0,'modelo')): continue
                with self.subTest(case=case,missing=missing):
                    value=fixture(); parent=value['dados']['configuracao']
                    keys=[]
                    for component in case: keys.extend(component.split('.') if isinstance(component,str) else [component])
                    for key in keys[:-1]: parent=parent[key]
                    if missing: del parent[keys[-1]]
                    else: parent[keys[-1]]=None
                    found=errors(value)
                    self.assertTrue(found); self.assertTrue(all('campo' in item for item in found))

    def test_essential_groups_cannot_be_omitted_or_replaced_with_empty_hardware(self):
        for group in ('processador','placa_mae','memoria','armazenamento'):
            value=fixture(); del value['dados']['configuracao'][group]
            self.assertTrue(errors(value))
        for group,array in (('memoria','modulos'),('armazenamento','dispositivos')):
            value=fixture(); value['dados']['configuracao'][group][array]=[]
            self.assertTrue(errors(value))
        value=fixture(); value['dados']['configuracao']['video']['dispositivos']=[]
        value['dados']['configuracao']['audio']['dispositivos']=None
        self.assertEqual([],errors(value))

    def test_disk_occurrence_references_validate_zero_last_types_and_order(self):
        value=fixture()
        self.assertEqual(value['dados']['configuracao']['armazenamento']['dispositivos'][0],
            value['dados']['configuracao']['armazenamento']['dispositivos'][1])
        self.assertEqual([1,0,0],[r['dispositivo_indice'] for r in value['dados']['telemetria']['armazenamento']['dispositivos']])
        self.assertEqual([],errors(value))
        for group in ('telemetria','testes'):
            for bad in (True,False,0.0,'0',-1,2,None):
                changed=fixture(); record=changed['dados'][group]['armazenamento']['dispositivos'][0]
                record['dispositivo_indice']=bad
                self.assertTrue(errors(changed),(group,bad))
            changed=fixture(); del changed['dados'][group]['armazenamento']['dispositivos'][0]['dispositivo_indice']
            self.assertTrue(errors(changed))

    def test_types_units_dates_unknown_states_and_positive_quantities(self):
        mutations=[('version',lambda v:v.update(versao_formato=True)),('asset number',lambda v:v.update(patrimonio=123)),
            ('asset blank',lambda v:v.update(patrimonio='   ')),('asset long',lambda v:v.update(patrimonio='0'*81)),
            ('origin',lambda v:v.update(origem='USB')),('profile',lambda v:v.update(perfil='ALL_TESTS')),
            ('RAM unit',lambda v:v['dados']['configuracao']['memoria']['modulos'][0].update(frequencia_hz='1333 MHz')),
            ('RAM bool',lambda v:v['dados']['configuracao']['memoria']['modulos'][0].update(capacidade_bytes=True)),
            ('RAM zero',lambda v:v['dados']['configuracao']['memoria']['modulos'][0].update(capacidade_bytes=0)),
            ('disk negative',lambda v:v['dados']['configuracao']['armazenamento']['dispositivos'][0].update(capacidade_bytes=-1)),
            ('BIOS ambiguous',lambda v:v['dados']['configuracao']['placa_mae']['bios'].update(data='05/07/2012')),
            ('BIOS invalid',lambda v:v['dados']['configuracao']['placa_mae']['bios'].update(data='2026-02-30')),
            ('Secure Boot unknown',lambda v:v['dados']['configuracao']['sistema']['firmware']['secure_boot'].update(estado='unknown',disponivel=False)),
            ('Secure Boot false',lambda v:v['dados']['configuracao']['sistema']['firmware']['secure_boot'].update(estado=False)),
            ('test block native unit',lambda v:v['dados']['testes']['armazenamento']['teste_leitura'].update(bloco='4M')),
            ('test load',lambda v:v['dados']['testes']['processador']['teste_estresse'].update(carga_maxima_percentual=101)),
            ('network unknown native unit',lambda v:v['dados']['configuracao']['rede']['interfaces'][0].update(velocidade_mbps=-1))]
        for label,mutate in mutations:
            with self.subTest(label=label):
                value=fixture(); mutate(value); self.assertTrue(errors(value))
        self.assertEqual([],errors(fixture()))  # NVMe percentage_used=130 remains valid/raw.

    def test_instant_precision_future_tolerance_timezone_and_original_are_distinct(self):
        self.assertEqual(NOW,received_instant('2026-11-16T09:00:00-03:00',NOW))
        self.assertEqual(NOW+timedelta(minutes=5),received_instant('2026-11-16T12:05:00Z',NOW))
        for value in ('2026-11-16T12:05:00.000001Z','2026-11-16T12:00:00','2026-11-16T12:00:00.123456789Z',
            '2026-11-16T12:00:00+01:99','9999-12-31T23:59:59-23:59','not-a-date'):
            with self.assertRaises(ValueError): received_instant(value,NOW)

    def test_hash_presentation_exact_decimal_precision_strings_arrays_and_numeric_types(self):
        a=parse_report(b'{"x":1,"a": [1, 1],"decimal":1.000}')
        b=parse_report(b'{ "decimal": 1e0, "a":[1,1], "x": 1 }')
        self.assertEqual(a.digest,b.digest)
        self.assertNotEqual(parse_report('{"x":1}').digest,parse_report('{"x":1.0}').digest)
        for left,right in (([1,2],[2,1]),([1,1],[1]),('Model-01','model 01')):
            self.assertNotEqual(content_hash(canonical_json(left)),content_hash(canonical_json(right)))
        precise=parse_report('{"n":1.0000000000000000000000000001}')
        self.assertEqual(Decimal('1.0000000000000000000000000001'),precise.value['n'])
        self.assertNotEqual(precise.digest,parse_report('{"n":1.0}').digest)
        self.assertEqual(parse_report('{"s":"é"}').digest,parse_report('{"s":"\\u00e9"}').digest)

    def test_malformed_ambiguous_non_finite_unicode_and_limits_are_explicit(self):
        for raw_value in ('{"x":1,"x":2}','{"x":{"y":1,"y":2}}','{"x":NaN}','{"x":Infinity}',
            '{"x":1e9999}','{"x":"\\ud800"}','{"x":"\\u0000"}','{} trailing','[broken',b'\xff',
            b' '* (MAX_UPLOAD_BYTES+1),'['*100+'0'+']'*100):
            with self.subTest(length=len(raw_value)):
                parsed=parse_report(raw_value)
                self.assertTrue(parsed.errors); self.assertIsNone(parsed.digest); self.assertIsNone(parsed.value)

    def test_excluded_and_internal_fields_are_not_accepted_or_echoed_in_errors(self):
        marker='synthetic-secret-that-must-not-be-echoed'
        for group in ('baterias','localizacao','processada_em','id_gabinete','hash','estado_interno'):
            value=fixture(); value[group]=marker
            found=errors(value); self.assertTrue(found); self.assertNotIn(marker,raw(found))
        value=fixture(); value['dados']['configuracao']['gabinete']['fabricante']=marker
        self.assertTrue(errors(value))
        value=fixture(); value['metadados']['machine_id_planejado']=marker
        self.assertTrue(errors(value))

    def test_shared_projections_are_exact_not_normalized_or_confirmed(self):
        value=parse_report(raw(fixture())).value
        projection=observed_projections(value)
        self.assertEqual(8,projection['cpu_cores']); self.assertEqual(16,projection['cpu_threads'])
        self.assertEqual(4,projection['motherboard_total_memory_slots']); self.assertEqual('ATIVADO',projection['secure_boot_state'])
        controlled=controlled_projection(value)
        self.assertEqual(2,len(controlled['dados']['configuracao']['memoria']['modulos']))
        self.assertEqual(2,len(controlled['dados']['configuracao']['armazenamento']['dispositivos']))
        self.assertNotIn('testes',controlled['dados']); self.assertNotIn('telemetria',controlled['dados'])
        changed=deepcopy(value); changed['dados']['telemetria']['processador']['sensores_temperatura_celsius']['synthetic-core0']=Decimal('99.125')
        self.assertEqual(projection['controlled_signature'],observed_projections(changed)['controlled_signature'])
        changed['dados']['configuracao']['processador']['modelo']='model 0001 t'
        self.assertNotEqual(projection['controlled_signature'],observed_projections(changed)['controlled_signature'])
        minimal=parse_report(raw(fixture('minimal'))).value
        self.assertIsNone(observed_projections(minimal)['cpu_cores']); self.assertIsNone(observed_projections(minimal)['kernel_version'])
