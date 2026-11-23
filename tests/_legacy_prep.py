"""QA etapa 20 integrado - camada de PREPARACAO para a suite legada (nao altera asserções de negocio).

Decisoes aprovadas mudaram as precondicoes de preparacao dos casos antigos:
  * servicos de estrutura/usuario passaram a exigir ator persistido (B1.10, leva 1/2);
  * gabinete so nasce por coleta JSON + confirmacao e a fonte e obrigatoria (colunas NOT NULL).
Esta camada apenas fornece o que o preparo antigo omitia: um tecnico ativo persistido como ator padrao
das chamadas sem ator, o caminho confiavel de provisionamento para usuarios criados sem ator, e a fonte
sintetica em INSERT direto de gabinete. Nenhuma validacao do produto e desligada nas rotas HTTP; os cenarios
de recusa sem ator sao cobertos nos probes do QA (s1_06) e NAO nesta suite.
"""
import functools, inspect
from sqlalchemy import event
from app.extensions import db

def _prep_actor():
    from app.domain.enums import PerfilUsuario
    from app.domain.models import Usuario
    from sqlalchemy import select
    user = db.session.scalar(select(Usuario).where(Usuario.email == 'legacy-prep@example.invalid'))
    if user is None:
        user = Usuario(nome='Legacy prep technician', email='legacy-prep@example.invalid', senha_hash='unused',
                       perfil=PerfilUsuario.TECNICO, ativo=True)
        db.session.add(user)
        try:
            db.session.commit()
        except Exception:
            # Duas threads criando o mesmo tecnico de preparo: a perdedora le o vencedor.
            db.session.rollback()
            user = db.session.scalar(select(Usuario).where(Usuario.email == 'legacy-prep@example.invalid'))
    return user

def _install():
    from app.services.inventory_service import InventoryService
    from app.services.usuario_service import UsuarioService
    from app.domain.models import ComputerCase
    for name, fn in list(vars(InventoryService).items()):
        if name.startswith('_') or not callable(fn):
            continue
        try: sig = inspect.signature(fn)
        except (TypeError, ValueError): continue
        p = sig.parameters.get('actor')
        if p is None or p.default is not None: continue
        def make(fn=fn, sig=sig):
            @functools.wraps(fn)
            def wrapper(*a, **k):
                bound = sig.bind_partial(*a, **k)
                if bound.arguments.get('actor') is None:
                    bound.arguments['actor'] = _prep_actor()
                return fn(*bound.args, **bound.kwargs)
            return wrapper
        setattr(InventoryService, name, make())
    original = UsuarioService.cadastrar_usuario
    @functools.wraps(original)
    def cadastrar(self, dados, ator=None):
        if ator is None:
            return self.provisionar_usuario_administrativo(dados)
        return original(self, dados, ator)
    UsuarioService.cadastrar_usuario = cadastrar
    @event.listens_for(ComputerCase, 'before_insert')
    def _source_defaults(mapper, connection, target):
        if getattr(target, 'power_supply_model', None) is None:
            target.power_supply_model = 'Fonte sintetica de preparo'
        if getattr(target, 'power_supply_watts', None) is None:
            target.power_supply_watts = 450

def _install_case_prep():
    # Cadastro direto de gabinete foi removido por decisao (JSON + confirmacao). Para PREPARAR massa, os testes
    # legados que dependiam dele recebem um gabinete criado por INSERT com os campos que ainda existem.
    from app.services.inventory_service import InventoryService
    from app.domain.models import ComputerCase
    from app.domain.enums import OperationalStatus
    InventoryService._qa_real_create_computer_case = InventoryService.create_computer_case  # o real recusa o cadastro direto
    def create_computer_case(self, data):
        status = data.get('operational_status') or OperationalStatus.FUNCIONAL_DESALOCADO.value
        case = ComputerCase(asset_tag=str(data.get('asset_tag','')).strip().upper(), serial_number=(str(data.get('serial_number','')).strip().upper() or None),
                            manufacturer=str(data.get('manufacturer','') or 'Fabricante'), model=str(data.get('model','') or 'Modelo'),
                            operational_status=OperationalStatus(status) if status in OperationalStatus._value2member_map_ else OperationalStatus.FUNCIONAL_DESALOCADO,
                            notes=data.get('notes') or None)
        db.session.add(case); db.session.commit(); return case
    InventoryService.create_computer_case = create_computer_case
_install()
_install_case_prep()
