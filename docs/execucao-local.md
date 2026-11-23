# Execucao local

Este documento registra os comandos minimos para executar o VITTAL Inventaris em ambiente local.

Para a leitura do .env, precedencia, SECRET_KEY de producao e flags aceitas,
consultar [configuracao e execucao](configuracao.md). O pacote 2 prepara a
configuracao; nao transforma o servidor de desenvolvimento em implantacao real.
Preferir `.\.venv\Scripts\python.exe -m app.cli` nos comandos Flask abaixo;
essa entrada carrega o .env da raiz antes da CLI, sem busca pelo cwd.

## Destino da demonstracao atual - 2026-11-06

Responsavel definiu entrega operacional na propria maquina com Docker/PostgreSQL.
Servidor institucional, WSGI/proxy/HTTPS publico e homologacao de rede do campus
sao trabalho futuro, sem condicionar esta demonstracao. Nao chamar Docker local
de implantacao institucional. Critérios B20/F20 incluem subida, fluxos no navegador,
persistencia apos reinicio e restauracao de copia em ambiente dedicado. Dockerfile
usa python run.py e Compose existentes; esta nota nao altera nem valida esses arquivos.
Configuracao segura P2 e limites reais de execucao permanecem aplicaveis.

## Uso na organizacao atual

Conforme [processo-desenvolvimento.md](processo-desenvolvimento.md), o DEV verifica
sua entrega e o QA valida os fluxos independentemente. Prefira explicitamente
`.\.venv\Scripts\python.exe` quando a `.venv` existir, inclusive no lugar de
`python` nos exemplos abaixo. Existencia de codigo ou de um comando documentado
nao comprova execucao bem-sucedida.

Uma indisponibilidade de Docker registrada em 2026-10-22 nao e bloqueio atual
presumido: houve baterias PostgreSQL posteriores em ambientes exclusivos.
O banco de trabalho nao foi consultado nesta consolidacao. Conferir o ambiente
antes de executar; nao gerar migration por anotacao antiga de pendencia.
Resultados por versao estao na [matriz de estado](estado-e-rastreabilidade.md).

## Dependencias

Instale as dependencias em um ambiente Python:

```powershell
python -m pip install -r requirements.txt
```

Se estiver usando a `.venv` do projeto:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Banco de dados

O PostgreSQL e a fonte de verdade do VITTAL.

Para execucao local via PowerShell, use `localhost`:

```powershell
$env:DATABASE_URL = "postgresql://vittal:vittal_dev_password@localhost:5432/vittal_inventaris"
```

Dentro do Docker Compose, o host do banco e `postgres`.

## Migrations

Comandos principais:

```powershell
python -m flask --app app:create_app db current
python -m flask --app app:create_app db upgrade
python -m flask --app app:create_app db check
```

Para criar uma nova migration depois de alterar models:

```powershell
python -m flask --app app:create_app db migrate -m "descricao da migration"
```

Nao gere migrations de entidades ainda nao validadas pelo DER Revisado.

## Aplicacao

Execute a aplicacao:

```powershell
python run.py
```

Health check:

```powershell
Invoke-RestMethod http://127.0.0.1:5000/health
```

Tela de login:

```text
http://127.0.0.1:5000/auth/login
```

## Primeiro coordenador

Depois de aplicar a migration da tabela `usuario`, crie o primeiro coordenador.
O comando pede a senha (oculta, com confirmacao); nenhuma senha fica no codigo:

```powershell
python -m flask --app app:create_app auth criar-coordenador-inicial
```

- email do coordenador inicial: `coordenador.inicial@ifrs.edu.br`
- senha: a que voce digitar no comando.

Em producao o comando e recusado: use `auth criar-usuario` com perfil
COORDENADOR e senha definidos por quem instala, e troque a senha no primeiro acesso.

Cuidados: a opcao `--senha` deixa a senha no historico do terminal, entao prefira
o prompt oculto. Ao subir em modo desenvolvimento o sistema registra um aviso no
log; o padrao dos arquivos de exemplo continua `development` para permitir login
local em http, e producao exige chave propria e cookies Secure. Datas publicas e
filtros usam o dia local (UTC-3 fixo); sem a base de fusos do sistema, o calculo
cai nesse deslocamento fixo sem aviso.

## Criacao de usuarios

Depois de entrar como coordenador, acesse:

```text
http://127.0.0.1:5000/usuarios/novo
```

Somente usuarios com perfil `COORDENADOR` podem criar usuarios pela interface web.

Perfis persistidos validos:

- `PROFESSOR`
- `TECNICO`
- `COORDENADOR`

Aluno nao deve ser criado como usuario persistido do sistema.

## Testes

A configuracao de teste usa SQLite em memoria por padrao. `TEST_DATABASE_URL`
pode mudar o destino; varios testes executam `db.create_all()` e `db.drop_all()`.
Antes de rodar, confirme que essa variavel nao aponta ao banco de trabalho.
Validacao com PostgreSQL exige banco de testes dedicado e descartavel. Passar a
suite em SQLite nao comprova migrations ou comportamento especifico do PostgreSQL.
`/health` verifica resposta HTTP da aplicacao, nao a conexao com o banco.

```powershell
python -m compileall app run.py tests
python -m unittest discover -v
python -m flask --app app:create_app db check
```
