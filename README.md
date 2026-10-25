# VITTAL Inventaris

Sistema web de apoio a decisao para gestao de inventario e manutencao de computadores em instituicoes publicas de ensino, com foco inicial no Pavilhao 10 do IFRS.

## Organizacao do desenvolvimento

Consulte [Processo de desenvolvimento](docs/processo-desenvolvimento.md) para as
diretrizes de planejamento, implementacao, revisao independente, QA e aceite.

Prioridades vigentes: inventario utilizavel no Pavilhao 10, historico rastreavel,
dashboards gerenciais e login Google institucional, mantendo chamados e OSs.
O [backlog](docs/backlog.md) separa trabalho existente e frentes futuras.

## Stack

- Python
- Flask
- PostgreSQL
- Docker
- SQLAlchemy
- Alembic/Flask-Migrate
- Flask Templates, HTML, CSS e JavaScript
- Dash/Plotly e Pandas em etapa futura
- Integracao futura com GLPI via camada isolada

## Arquitetura

O projeto segue uma arquitetura de monolito modular em camadas.

Camadas principais:

- `controllers`
- `services`
- `domain`
- `repositories`
- `integrations`
- `dashboards`
- `config`

## Regra central

O PostgreSQL do VITTAL e a fonte de verdade. A adocao do GLPI permanece em avaliacao;
se integrado, sera um subsistema auxiliar, conforme [decisoes GLPI](docs/decisoes-glpi.md).

O fluxo correto para dados do dominio e salvar primeiro no PostgreSQL e sincronizar depois com o GLPI, quando essa integracao existir.

## Estado observado em 2026-10-22

Ja existem:

- bootstrap Flask com app factory;
- health check em `/health`;
- configuracao central;
- SQLAlchemy e Flask-Migrate;
- migration real da tabela `usuario`;
- autenticacao por sessao com Flask-Login;
- protecao CSRF com Flask-WTF;
- controle de acesso por perfil;
- criacao do primeiro coordenador por CLI;
- criacao web de usuarios por coordenador;
- testes automatizados para autenticacao, usuarios e permissionamento.

Tambem existem gestao administrativa de usuarios, laboratorios, estacoes,
gabinetes/monitores, vinculo/desvinculo com historico e tipos de problema.
Chamados publicos/internos com protocolo e historico estao no commit `c72be7e`.
O Bloco 9 (OS, migrations, templates e testes) esta no working tree da `main`,
ainda nao commitado na verificacao registrada nesta data.

Dashboard atual e apenas tela de validacao de permissao. Login Google, indicadores
reais, manutencao granular por ativo, upgrade/descarte e importacao JSON ainda nao
estao implementados. Mapas possuem navegacao/listas basicas; o acabamento visual
continua pendente. A existencia do codigo nao equivale a nova aprovacao de QA.

Registros locais ignorados pelo Git: `local/progresso_codex.md`, os checklists
operacional/funcional e `local/panorama-desenvolvimento.md` (diagnostico tecnico).
Os testes historicos estao documentados nesses registros; nao foram reexecutados
nesta verificacao documental. Consulte [execucao local](docs/execucao-local.md) antes
de executar testes, especialmente com PostgreSQL.

## Execucao local

Crie ou atualize o ambiente Python e instale as dependencias:

```powershell
python -m pip install -r requirements.txt
```

Para comandos locais fora do Docker, configure o banco em `localhost`:

```powershell
$env:DATABASE_URL = "postgresql://vittal:vittal_dev_password@localhost:5432/vittal_inventaris"
```

Execute a aplicacao:

```powershell
python run.py
```

Health check:

```powershell
Invoke-RestMethod http://127.0.0.1:5000/health
```

## Primeiro coordenador

Depois de aplicar as migrations, crie o coordenador inicial de desenvolvimento:

```powershell
python -m flask --app app:create_app auth criar-coordenador-inicial
```

Credenciais de desenvolvimento:

- email: `coordenador.inicial@ifrs.edu.br`
- senha: `SenhaCoordenador123!`

Essas credenciais devem ser trocadas/removidas antes de qualquer uso real.

## Testes

```powershell
python -m compileall app run.py tests
python -m unittest discover -v
python -m flask --app app:create_app db check
```
