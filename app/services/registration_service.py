"""Fixed-base initial registration; receipt and later processing stay separate."""
from datetime import date, datetime, timezone
from collections.abc import Mapping
import re
from sqlalchemy.exc import IntegrityError
from app.domain.collection_json import parse_report
from app.domain.collection_contract import validate_report
from app.domain.enums import (PerfilUsuario,OperationalStatus,RegistrationStatus,
    CollectionProcessingStatus,CollectionAssociationStatus)
from app.domain.field_limits import (BATCH_MAX, MANUFACTURER_MAX, MODEL_MAX, POWER_SUPPLY_MODEL_MAX,
    POWER_SUPPLY_WATTS_MAX, SERIAL_NUMBER_MAX)
from app.domain.models import RegistrationRequest, ComputerCase, CaseConfiguration
from app.domain.ram import project_memory_modules, summarize_memory
from app.extensions import db
from app.repositories.registration_repository import RegistrationRepository
from app.repositories.collection_repository import CollectionRepository
from app.services.asset_disposal_service import AssetDisposalService, DisposedAssetError
from app.services.service_authorization import require_actor
from app.transactions import atomic_service_operation


# Erro quando o estado no banco mudou e a ação de cadastro não pode mais ser feita.
class RegistrationConflict(ValueError):
    """Persisted state no longer permits the requested registration action."""


# Erro com a lista de campos inválidos do cadastro (mostrada no formulário).
class RegistrationValidationError(ValueError):
    def __init__(self, errors):
        self.errors=errors
        super().__init__('Confira os campos indicados; nenhum cadastro foi confirmado.')


# CADASTRO INICIAL DO GABINETE: a coleta de um patrimônio novo vira uma solicitação que o técnico aprova ou recusa.
class RegistrationService:
    # Monta o serviço com o repositório de solicitações.
    def __init__(self,repository=None):
        self.repository=repository or RegistrationRepository()

    # Traduz erro de duplicidade (patrimônio ou número de série já existe) numa mensagem clara.
    @staticmethod
    def _translate_integrity(error):
        constraint=getattr(getattr(error.orig,'diag',None),'constraint_name',None)
        if constraint in ('ix_gabinete_numero_serie','ix_gabinete_num_patrimonio'):
            raise RegistrationConflict('Patrimônio ou número de série já confirmado em outra operação; atualize os dados.') from error
        raise error  # Unexpected FK/check/database failures retain their identity.

    # Envia as mudanças ao banco sem confirmar, traduzindo erro de duplicidade.
    def _flush(self):
        try: self.repository.flush()
        except IntegrityError as error: self._translate_integrity(error)

    # Confirma a transação, traduzindo erro de duplicidade.
    def _commit(self):
        try: db.session.commit()
        except IntegrityError as error: self._translate_integrity(error)

    # Confere que o id é um número inteiro positivo.
    @staticmethod
    def _identity(value):
        if type(value) is not int or value<=0: raise LookupError('Registro não encontrado.')
        return value

    # Confere que a data tem fuso horário e converte para UTC.
    @staticmethod
    def _utc(value):
        if value is None or value.tzinfo is None or value.utcoffset() is None:
            raise RegistrationConflict('Instante persistido sem fuso; não é possível enquadrar o episódio com segurança.')
        return value.astimezone(timezone.utc)

    # Coletas que chegaram antes de uma decisão já tomada ficam com essa decisão (aprovada ou recusada).
    def _settle_closed(self,collections,requests,case):
        """Attach late-visible receipts to the first covering decision interval.

        received_at is the immutable receipt fact, not collection time or retry
        time. The first covering upper bound also handles exact ties. Never
        redistribute an already linked collection or promote a rejected wait.
        """
        closed=[row for row in requests if row.status!=RegistrationStatus.PENDING]
        previous=None
        for request in closed:
            end=self._utc(request.decided_at)
            if previous is not None and end<previous:
                raise RegistrationConflict('A sequência de decisões tem instantes incompatíveis; atualize os dados.')
            previous=end
        # Cada coleta ainda solta vai para a primeira decisão que veio depois do recebimento dela.
        for row in collections:
            if row.registration_request_id is not None or row.computer_case_id is not None or row.processing_status!=CollectionProcessingStatus.RECEIVED:
                continue
            received=self._utc(row.received_at)
            covering=next((request for request in closed if received<=self._utc(request.decided_at)),None)
            if covering is None: continue
            # Decisão aprovada: a coleta passa a ser do gabinete criado e espera processamento. Recusada: não é aplicada.
            if covering.status==RegistrationStatus.APPROVED:
                if case is None or covering.created_computer_case_id!=case.id:
                    raise RegistrationConflict('O gabinete da decisão anterior não corresponde ao patrimônio.')
                row.computer_case_id=case.id
                row.processing_status=CollectionProcessingStatus.WAITING_REGISTRATION
            else:
                row.processing_status=CollectionProcessingStatus.NOT_APPLIED_REJECTION
            row.registration_request_id=covering.id

    # Hora da decisão; recusa se o relógio do servidor estiver atrás de dados já gravados.
    def _decision_time(self,request,base,requests):
        now=datetime.now(timezone.utc)
        previous=[self._utc(row.decided_at) for row in requests if row.id<request.id and row.status!=RegistrationStatus.PENDING]
        if self._utc(base.received_at)>now or any(value>now for value in previous):
            raise RegistrationConflict('O relógio do servidor não permite registrar uma decisão consistente; retome após correção.')
        return now

    # Trava, nesta ordem, o patrimônio, o gabinete, as coletas e as solicitações dele.
    def _locked(self,tag):
        # Admission is performed by the public entry before every query/lock.
        # Uniform protocol: tag -> existing case -> collections by ID -> requests.
        self.repository.lock_tag(tag)
        case=self.repository.lock_case(tag)
        collections=self.repository.lock_collections(tag)
        requests=self.repository.lock_requests(tag)
        # Se chegou coleta nova no meio da operação, pede para refazer.
        if self.repository.collection_ids(tag)!=[row.id for row in collections]:
            # Do not acquire a newly discovered collection after request locks.
            # The receipt remains committed; a new invocation gets a full set.
            raise RegistrationConflict('Chegaram novas coletas durante a operação; atualize e retome o encaminhamento.')
        return case,collections,requests

    # Encaminha uma coleta recebida, a pedido de um técnico.
    @atomic_service_operation
    def route_collection(self,collection_id,user):
        require_actor(user,(PerfilUsuario.TECNICO,))
        return self._route(collection_id,user)

    # Encaminha uma coleta pelo canal interno confiável.
    @atomic_service_operation
    def route_trusted_collection(self,collection_id):
        """Explicit trusted internal continuation, never an unauthenticated URL."""
        return self._route(collection_id)

    # ENCAMINHA A COLETA: patrimônio já cadastrado vai para o gabinete; patrimônio novo abre (ou entra numa) solicitação de cadastro.
    def _route(self,collection_id,user=None):
        item=self.repository.find_collection(self._identity(collection_id))
        if item is None: raise LookupError('Coleta não encontrada.')
        # Só coleta válida e com patrimônio pode ser encaminhada.
        if not item.is_valid or item.asset_tag is None: raise ValueError('Somente recibo válido pode ser encaminhado.')
        tag=item.asset_tag
        case,collections,requests=self._locked(tag)
        if user is not None: require_actor(user,(PerfilUsuario.TECNICO,))
        # Gabinete já baixado não recebe coletas novas.
        if case is not None and AssetDisposalService().repository.find('COMPUTER_CASE', case.id) is not None:
            locked_item = next((row for row in collections if row.id == collection_id), None)
            if locked_item is None:
                raise RegistrationConflict('A coleta mudou; atualize os dados.')
            if locked_item.computer_case_id is not None or locked_item.registration_request_id is not None:
                self._commit()
                return locked_item.registration_request_id
            raise DisposedAssetError()
        self._settle_closed(collections,requests,case)
        item=next((row for row in collections if row.id==collection_id),None)
        if item is None or item.asset_tag!=tag: raise RegistrationConflict('A coleta mudou; atualize os dados.')
        # Coleta já encaminhada: não faz nada de novo.
        if item.registration_request_id is not None or item.computer_case_id is not None:
            self._commit()  # Release transaction-scoped locks on replay too.
            return item.registration_request_id
        # Só coleta recém-recebida pode ser encaminhada agora.
        if item.processing_status!=CollectionProcessingStatus.RECEIVED or item.processed_at is not None:
            raise RegistrationConflict('A coleta não está elegível para encaminhamento inicial.')
        available=[row for row in collections if row.registration_request_id is None and row.computer_case_id is None
            and row.processing_status==CollectionProcessingStatus.RECEIVED]
        # Patrimônio já cadastrado: as coletas soltas passam a ser desse gabinete, sem solicitação.
        if case is not None:
            for row in available: row.computer_case_id=case.id
            self._commit()
            return None  # Known case: no registration, comparison or application.
        # Patrimônio novo: usa a solicitação pendente ou cria uma; a coleta mais antiga vira a BASE do cadastro.
        pending=next((row for row in requests if row.status==RegistrationStatus.PENDING),None)
        if not available:
            self._commit(); return None
        if pending is None:
            base=min(available,key=lambda row:(row.received_at,row.id))
            pending=RegistrationRequest(asset_tag=tag,base_collection_id=base.id,status=RegistrationStatus.PENDING,
                created_at=datetime.now(timezone.utc))
            self.repository.add(pending); self._flush()
        self._attach(pending,available)
        self._flush(); self._commit()
        return pending.id

    # Liga as coletas à solicitação: a base fica como base; as outras ficam esperando o cadastro.
    @staticmethod
    def _attach(request,collections):
        for row in collections:
            if row.registration_request_id is None and row.computer_case_id is None and row.processing_status==CollectionProcessingStatus.RECEIVED:
                row.registration_request_id=request.id
                row.processing_status=(CollectionProcessingStatus.REGISTRATION_BASE if row.id==request.base_collection_id
                    else CollectionProcessingStatus.WAITING_REGISTRATION)

    # Trava e lê a solicitação, a coleta-base e as coletas do mesmo patrimônio para decidir.
    def _decision_rows(self,request_id):
        initial=self.repository.find_request(self._identity(request_id))
        if initial is None: raise LookupError('Solicitação não encontrada.')
        tag=initial.asset_tag
        case,collections,requests=self._locked(tag)
        request=next((row for row in requests if row.id==request_id),None)
        if request is None or request.asset_tag!=tag: raise RegistrationConflict('Solicitação alterada; atualize os dados.')
        # A coleta-base tem que estar ligada a esta solicitação, ter o mesmo patrimônio e ser válida.
        base=next((row for row in collections if row.id==request.base_collection_id),None)
        if base is None or base.registration_request_id!=request.id or base.asset_tag!=tag or not base.is_valid:
            raise RegistrationConflict('A base fixa da solicitação não está íntegra.')
        return request,base,case,collections,requests

    # Relê o JSON da coleta-base e confere que é o mesmo recebido e continua válido.
    @staticmethod
    def _report(base):
        parsed=parse_report(CollectionRepository().report_text(base.id))
        if parsed.errors or not isinstance(parsed.value,dict) or parsed.digest!=base.content_hash:
            raise RegistrationConflict('O relatório da base não corresponde ao recibo preservado.')
        if parsed.value.get('id_coleta')!=base.external_collection_id or parsed.value.get('patrimonio')!=base.asset_tag:
            raise RegistrationConflict('A identidade da base não corresponde ao recibo preservado.')
        errors=validate_report(parsed.value,datetime.now(timezone.utc))
        if errors: raise RegistrationValidationError(errors)
        # O cadastro inicial exige BIOS (fabricante, versão e data) e sistema operacional (id e versão) na coleta-base.
        config=parsed.value['dados']['configuracao']
        required={'placa_mae.bios':('fabricante','versao','data'),'sistema.sistema_operacional':('id','version_id')}
        errors=[]
        for path,fields in required.items():
            parent=config
            for key in path.split('.'): parent=parent.get(key,{}) if isinstance(parent,dict) else {}
            for key in fields:
                if not isinstance(parent,dict) or not isinstance(parent.get(key),str) or not parent[key].strip():
                    errors.append({'campo':'$.dados.configuracao.'+path+'.'+key,'codigo':'INITIAL_CONFIGURATION_REQUIRED',
                        'mensagem':'A configuração inicial exige este comparador na coleta-base. Corrija na origem; a base não pode ser substituída.'})
        if errors: raise RegistrationValidationError(errors)
        return config

    # Valida os campos digitados pelo técnico: fabricante, modelo, fonte, número de série, lote e observações.
    @staticmethod
    def _manual(data):
        if not isinstance(data,Mapping):
            raise RegistrationValidationError([{'campo':'form','codigo':'TYPE','mensagem':'Informe os campos manuais do cadastro.'}])
        allowed={'manufacturer','model','power_supply_model','power_supply_watts','power_supply_bivolt',
            'serial_number','batch','notes','csrf_token'}
        errors=[]; result={}
        if set(data)-allowed: errors.append({'campo':'form','codigo':'UNEXPECTED_FIELD','mensagem':'Há campos não permitidos no cadastro.'})
        # Textos obrigatórios e opcionais, dentro do limite e sem caracteres que o banco não aceita.
        for name,limit,required in (('manufacturer',MANUFACTURER_MAX,True),('model',MODEL_MAX,True),
            ('power_supply_model',POWER_SUPPLY_MODEL_MAX,True),
            ('serial_number',SERIAL_NUMBER_MAX,False),('batch',BATCH_MAX,False),('notes',65536,False)):
            value=data.get(name)
            if value is None: value=''
            if not isinstance(value,str): value=''; errors.append({'campo':name,'codigo':'TYPE','mensagem':'Informe texto.'})
            value=value.strip()
            # Unicode uppercasing can expand text; validate the actual value
            # that will be persisted, just as administrative editing does.
            if name=='serial_number': value=value.upper()
            if (required and not value) or len(value)>limit or '\x00' in value or any(0xd800<=ord(c)<=0xdfff for c in value):
                errors.append({'campo':name,'codigo':'VALUE','mensagem':'Informe texto obrigatório dentro do limite permitido.'})
            result[name]=value or None
        # Potência da fonte: número inteiro positivo em watts.
        watts=data.get('power_supply_watts')
        if isinstance(watts,str) and re.fullmatch(r'[0-9]{1,10}',watts.strip()): watts=int(watts.strip())
        if type(watts) is not int or not 0<watts<=POWER_SUPPLY_WATTS_MAX:
            errors.append({'campo':'power_supply_watts','codigo':'VALUE','mensagem':'Informe potência inteira positiva em W.'})
        result['power_supply_watts']=watts
        # Bivolt: sim, não ou desconhecido.
        bivolt=data.get('power_supply_bivolt')
        if bivolt in ('',None): bivolt=None
        elif type(bivolt) is bool: pass
        elif bivolt in ('true','false'): bivolt=bivolt=='true'
        else: errors.append({'campo':'power_supply_bivolt','codigo':'VALUE','mensagem':'Escolha sim, não ou desconhecido.'})
        result['power_supply_bivolt']=bivolt
        if errors: raise RegistrationValidationError(errors)
        return result

    # APROVA O CADASTRO: cria o gabinete e a versão 1 da configuração a partir da coleta-base.
    @atomic_service_operation
    def approve(self,request_id,user,data):
        actor=require_actor(user,(PerfilUsuario.TECNICO,))
        request,base,case,collections,requests=self._decision_rows(request_id)
        actor=require_actor(user,(PerfilUsuario.TECNICO,))
        # Aprovar de novo uma solicitação aprovada não faz nada; recusada não pode ser aprovada.
        if request.status==RegistrationStatus.APPROVED:
            self._commit(); return request
        if request.status!=RegistrationStatus.PENDING: raise RegistrationConflict('Esta solicitação já foi recusada.')
        # O patrimônio não pode já ter gabinete, e a coleta-base tem que estar disponível.
        if case is not None: raise RegistrationConflict('O patrimônio já possui gabinete; atualize os dados.')
        if base.processing_status!=CollectionProcessingStatus.REGISTRATION_BASE:
            raise RegistrationConflict('A coleta-base não está disponível para confirmação.')
        # Lê a configuração da coleta-base e os campos digitados; calcula o resumo da RAM (vai para a versão 1).
        config=self._report(base); values=self._manual(data)
        try:
            ram_summary = summarize_memory(project_memory_modules(config['memoria']['modulos']))
        except ValueError as error:
            raise RegistrationValidationError([{
                'campo': '$.dados.configuracao.memoria.modulos', 'codigo': 'RAM_TOTAL_RANGE',
                'mensagem': 'A capacidade total de RAM excede o limite suportado.',
            }]) from error
        # O número de série não pode estar repetido.
        if self.repository.serial_exists(values['serial_number']):
            raise RegistrationValidationError([{'campo':'serial_number','codigo':'DUPLICATE','mensagem':'Número de série já cadastrado.'}])
        now=self._decision_time(request,base,requests)
        self._settle_closed(collections,requests,case)
        self._attach(request,collections)
        # Cria o gabinete como "funcional, desalocado" (ainda sem estação).
        case=ComputerCase(asset_tag=request.asset_tag,operational_status=OperationalStatus.FUNCIONAL_DESALOCADO,
            **values)
        self.repository.add(case); self._flush()
        # As coletas que esperavam o cadastro passam a ser deste gabinete.
        waits=[row for row in collections if row.registration_request_id==request.id]
        for row in waits: row.computer_case_id=case.id
        self._flush()  # Composite references require case/tag on the source first.
        # Cria a VERSÃO 1 da configuração confirmada: processador, placa-mãe, BIOS, sistema, resumo da RAM e discos da coleta-base.
        cpu,board=config['processador'],config['placa_mae']; bios=board['bios']; system=config['sistema']['sistema_operacional']
        version=CaseConfiguration(computer_case_id=case.id,version_number=1,source_collection_id=base.id,
            confirmed_by_id=actor.id,confirmed_at=now,cpu_manufacturer=cpu['fabricante_id'],cpu_model=cpu['modelo'],
            motherboard_manufacturer=board['fabricante'],motherboard_model=board['modelo'],
            bios_manufacturer=bios['fabricante'],bios_version=bios['versao'],bios_date=date.fromisoformat(bios['data']),
            os_identifier=system['id'],os_version=system['version_id'],**ram_summary,
            storage_devices=[{key:row[key] for key in ('fabricante','modelo','tipo','capacidade_bytes','firmware')}
                for row in config['armazenamento']['dispositivos']],
            cpu_anchor_collection_id=base.id,motherboard_anchor_collection_id=base.id)
        self.repository.add(version); self._flush()
        # A coleta-base vira a referência dos grupos observados (kernel, boot, vídeo, áudio, rede, USB...).
        case.latest_eligible_collection_id=base.id; case.latest_relevant_collection_id=base.id
        groups={'CPU_DETALHES':('cpu_details_collection_id',True),'PLACA_DETALHES':('motherboard_details_collection_id',True),
            'KERNEL':('kernel_collection_id',base.kernel_version is not None),'BOOT':('boot_collection_id',base.boot_mode is not None),
            'SECURE_BOOT':('secure_boot_collection_id',base.secure_boot_state is not None)}
        for name,attribute in (('video','video_collection_id'),('audio','audio_collection_id'),
            ('rede','network_collection_id'),('usb','usb_collection_id')):
            value=config.get(name)
            groups[name.upper()]=(attribute,isinstance(value,dict) and
                isinstance(value.get('interfaces' if name=='rede' else 'dispositivos'),list))
        events=[]
        for group,(attribute,known) in groups.items():
            if known:
                setattr(case,attribute,base.id)
                events.append({'grupo':group,'aplicada_em':now.isoformat(),'coleta_anterior_id':None,'coleta_nova_id':base.id})
        # A coleta-base fica como processada; a solicitação fica aprovada, com quem aprovou e quando.
        base.processing_status=CollectionProcessingStatus.PROCESSED; base.processed_at=now
        base.automatic_application={'versao':1,'eventos':events}
        base.association_status=CollectionAssociationStatus.NOT_NEEDED
        base.association_context={'versao':1,'avaliada_em':now.isoformat(),'origem_configuracao_id':None,
            'versao_comparacao':base.comparison_version,'componentes':[],'candidatos':[],'resultado':[]}
        request.status=RegistrationStatus.APPROVED; request.decided_by_id=actor.id
        request.decided_at=now; request.created_computer_case_id=case.id
        self._flush(); self._commit()
        return request

    # Depois de aprovar, processa uma a uma as coletas que esperavam o cadastro.
    def forward_waiting_collections(self,request_id,user):
        """Send the waits of an APPROVED request to normal processing, one by one.

        Runs after approval was committed, so a later failure never undoes the
        registration. Order is deterministic: collection time, then receipt time,
        then id. Each wait uses the existing single-collection operation (own
        transaction, own diagnostics, idempotent on replay). Calling this again
        (the "Retomar esperas" action) or processing a collection manually
        resumes whatever is still waiting, without duplicating anything. The
        fixed base was already processed by the approval itself.

        Failure classes (existing error types): a failure of ONE collection
        (ProcessingConflict, ValueError, LookupError) leaves that collection
        pending with its stored diagnostics and the next eligible collection
        proceeds. Any other failure (database/infrastructure) is general: the
        sequence is suspended and ``suspended`` is set, with the collections
        not yet attempted in ``remaining``.
        """
        from app.services.collection_processing_service import CollectionProcessingService, ProcessingConflict
        # Só depois da aprovação; a ordem é pela data da coleta, depois recebimento, depois id.
        require_actor(user,(PerfilUsuario.TECNICO,))
        request=self.repository.find_request(self._identity(request_id))
        if request is None: raise LookupError('Solicitação não encontrada.')
        if request.status!=RegistrationStatus.APPROVED:
            raise RegistrationConflict('As esperas só podem ser retomadas depois da aprovação do cadastro.')
        waits=[row for row in self.repository.list_waits(request.id)
               if row.processing_status==CollectionProcessingStatus.WAITING_REGISTRATION]
        waits.sort(key=lambda row:(self._utc(row.collected_at),self._utc(row.received_at),row.id))
        outcome={'processed':[],'pending':[],'remaining':[],'suspended':None}
        processing=CollectionProcessingService()
        # Capture identities first: a failed operation rolls the session back.
        queue=[(row.id,row.external_collection_id) for row in waits]
        # Se uma coleta falha, ela fica pendente e segue para a próxima; erro geral de banco interrompe a fila.
        for position,(identity,external) in enumerate(queue):
            try:
                processing.process_collection(identity,user)
            except PermissionError:
                raise
            except (ProcessingConflict,ValueError,LookupError) as error:
                outcome['pending'].append({'id':identity,'external_id':external,
                                           'error':type(error).__name__,
                                           'code':(getattr(error,'diagnostics',None) or [{}])[0].get('codigo')})
                continue
            except Exception as error:
                outcome['suspended']={'id':identity,'external_id':external,'error':type(error).__name__}
                outcome['remaining']=[item[0] for item in queue[position:]]
                break
            outcome['processed'].append(identity)
        return outcome

    # RECUSA O CADASTRO: motivo obrigatório; as coletas do patrimônio ficam como não aplicadas.
    @atomic_service_operation
    def reject(self,request_id,user,reason):
        actor=require_actor(user,(PerfilUsuario.TECNICO,))
        request,base,case,collections,requests=self._decision_rows(request_id)
        actor=require_actor(user,(PerfilUsuario.TECNICO,))
        # Recusar de novo não faz nada; aprovada não pode ser recusada.
        if request.status==RegistrationStatus.REJECTED:
            self._commit(); return request
        if request.status!=RegistrationStatus.PENDING: raise RegistrationConflict('Esta solicitação já foi aprovada.')
        # O motivo é obrigatório e precisa ser um texto válido.
        if not isinstance(reason,str) or not reason.strip() or len(reason)>65536 or '\x00' in reason or any(0xd800<=ord(c)<=0xdfff for c in reason):
            raise RegistrationValidationError([{'campo':'reason','codigo':'REQUIRED','mensagem':'Informe o motivo da recusa.'}])
        if case is not None: raise RegistrationConflict('O patrimônio já possui gabinete; atualize os dados.')
        now=self._decision_time(request,base,requests)
        self._settle_closed(collections,requests,case)
        self._attach(request,collections)
        # Todas as coletas da solicitação ficam como não aplicadas por recusa.
        for row in collections:
            if row.registration_request_id==request.id: row.processing_status=CollectionProcessingStatus.NOT_APPLIED_REJECTION
        request.status=RegistrationStatus.REJECTED; request.decided_by_id=actor.id
        request.decided_at=now; request.decision_reason=reason.strip()
        self._flush(); self._commit(); return request

    # Mostra o último erro de cada coleta que ainda espera o cadastro.
    @atomic_service_operation
    def waiting_diagnostics(self,request_id,user):
        """Stored diagnostic of the latest failed attempt for each wait of the request."""
        require_actor(user,(PerfilUsuario.TECNICO,))
        rows=self.repository.list_waits(self._identity(request_id))
        return self.repository.last_failures([row.id for row in rows
            if row.processing_status==CollectionProcessingStatus.WAITING_REGISTRATION])

    # Lista as solicitações e as coletas ainda não encaminhadas.
    @atomic_service_operation
    def list_requests(self,user,page=1):
        require_actor(user,(PerfilUsuario.TECNICO,))
        unrouted,more=self.repository.list_unrouted(page)
        return self.repository.list_requests(),unrouted,more

    # Mostra uma solicitação e as coletas ligadas a ela.
    @atomic_service_operation
    def get_request(self,request_id,user):
        require_actor(user,(PerfilUsuario.TECNICO,))
        request=self.repository.find_request(self._identity(request_id))
        if request is None: raise LookupError('Solicitação não encontrada.')
        return request,self.repository.list_waits(request.id)
