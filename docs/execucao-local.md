# Execucao local

Este documento registra os comandos minimos para executar o VITTAL Inventaris em ambiente local.

## Uso na organizacao atual

Conforme [processo-desenvolvimento.md](processo-desenvolvimento.md), o DEV verifica
sua entrega e o QA valida os fluxos independentemente. Prefira explicitamente
`.\.venv\Scripts\python.exe` quando a `.venv` existir, inclusive no lugar de
`python` nos exemplos abaixo. Existencia de codigo ou de um comando documentado
nao comprova execucao bem-sucedida.

Na verificacao de ambiente em 2026-10-22, `docker compose ps -a` nao conseguiu acessar o pipe
`dockerDesktopLinuxEngine`. Estado atual do banco e migrations nao foi verificado.
O historico local relata aplicacao anterior da migration de OS; nao reaplicar ou
gerar migration so porque existe uma anotacao antiga de pendencia.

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

Depois de aplicar a migration da tabela `usuario`, crie o primeiro coordenador de desenvolvimento:

```powershell
python -m flask --app app:create_app auth criar-coordenador-inicial
```

Credenciais iniciais de desenvolvimento:

- email: `coordenador.inicial@ifrs.edu.br`
- senha: `SenhaCoordenador123!`

Essas credenciais sao apenas para desenvolvimento e devem ser trocadas/removidas antes de qualquer uso real.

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
