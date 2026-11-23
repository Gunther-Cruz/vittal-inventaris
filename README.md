# VITTAL Inventaris

Sistema web de apoio a decisao para gestao de inventario e manutencao de computadores em instituicoes publicas de ensino, com foco inicial no Pavilhao 10 do IFRS.

## Organizacao do desenvolvimento

Comece pelo [indice de documentacao](docs/README.md), que separa referencias
vigentes, decisoes, estado da implementacao e acervo historico.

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
- GLPI apenas no estudo comparativo; integracao retirada em 2026-10-28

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

O PostgreSQL do VITTAL e a fonte de verdade. GLPI nao integra a solucao planejada
desde a decisao de 2026-10-28; permanece no estudo de tecnologias semelhantes.
O desenho anterior foi preservado em [decisoes GLPI](docs/decisoes-glpi.md).

## Estado documental em 2026-10-26

Inventario, usuarios, chamados e OSs possuem implementacao. O repositorio esta
na branch `codex/correcoes-revisao`, checkpoint `ac43ba2`, com a correcao P1 B
no working tree. QA independente dessa correcao ainda nao foi concluido; ha
outros achados abertos. Nao se declara aceite integral nem prontidao de producao.

Dashboard real, Google institucional, historico tecnico granular, upgrades,
descarte, importacao JSON e frontend/mapas finais continuam pendentes. GLPI
permanece em avaliacao. Consulte [estado e evidencias](docs/estado-e-rastreabilidade.md)
e [decisoes vigentes](docs/decisoes-vigentes.md), sem precisar reconstruir regras
atuais lendo todo o progresso local.

## Registro historico: estado observado em 2026-10-22

A fotografia abaixo e preservada com sua data; nao descreve o Git atual.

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

Leia [configuracao e execucao](docs/configuracao.md) para ambiente, .env,
segredos e flags. Producao exige chave propria de pelo menos 32 caracteres;
configuracoes inseguras sao rejeitadas antes das extensoes. A CLI recomendada
e `.\.venv\Scripts\python.exe -m app.cli`; `python run.py` continua disponivel
para desenvolvimento. Isso nao declara prontidao de implantacao institucional.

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

Depois de aplicar as migrations, crie o coordenador inicial. A senha nao fica no
codigo: o comando a pede (oculta, com confirmacao) ou a recebe por opcao.

```powershell
python -m flask --app app:create_app auth criar-coordenador-inicial
```

- email do coordenador inicial: `coordenador.inicial@ifrs.edu.br`
- senha: a que voce digitar no comando.

Em producao esse comando e recusado. Para criar o primeiro coordenador em uma
instalacao real, quem instala usa `auth criar-usuario`, definindo e-mail, perfil
COORDENADOR e senha proprios, e troca a senha depois do primeiro acesso.

## Testes

```powershell
python -m compileall app run.py tests
python -m unittest discover -v
python -m flask --app app:create_app db check
```
