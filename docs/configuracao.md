# Configuracao e execucao - pacote 2

Escopo: preparacao e rejeicao de configuracoes inseguras (CR-01, opcao B).
Nao e implantacao institucional nem certificacao de prontidao de producao.
O servidor de desenvolvimento, inclusive o CMD atual do Dockerfile, nao deve
ser apresentado como servidor institucional de producao.

## Leitura e precedencia

O app factory le e valida a configuracao antes de inicializar extensoes.
Cada chamada recebe um snapshot novo; nao ha os.getenv executado para congelar
atributos das classes na importacao. Ordem:

1. Nome de ambiente passado explicitamente a create_app, quando houver.
2. Variaveis do processo (inclusive valores vazios, que nao resgatam um segredo
   valido do arquivo se producao tiver recebido SECRET_KEY vazia no processo).
3. .env na raiz do repositorio, localizado pelo caminho de settings.py.
4. Defaults do ambiente: desenvolvimento quando FLASK_ENV esta ausente.

FLASK_ENV aceita exatamente development, testing ou production. Valor vazio,
desconhecido ou com erro de digitacao gera ConfigurationError, sem fallback.
O factory nao modifica os.environ. O parametro env_file=None desliga a leitura
de arquivo para testes sinteticos; o padrao continua sendo o arquivo da raiz.
Valores do .env sao literais, sem referencias aninhadas ${VAR}. Isso evita
interpolacao implicita de segredos e torna explicita a URL configurada.

## Variaveis e validacao

| Variavel | Regra |
| --- | --- |
| SECRET_KEY | Propria, nao vazia, minimo de 32 caracteres em producao; exemplos conhecidos e espacos externos sao rejeitados |
| FLASK_DEBUG | true/false ou 1/0, sem espacos; producao exige false/0 |
| SESSION_COOKIE_SECURE | Mesmo booleano estrito; default true em producao e false local/teste; false e rejeitado em producao |
| REMEMBER_COOKIE_SECURE | Mesma regra de Secure da sessao |
| SESSION_COOKIE_SAMESITE | Lax (default) ou Strict |
| REMEMBER_COOKIE_SAMESITE | Lax (default) ou Strict |
| DATABASE_URL | Obrigatoria e nao vazia em producao; desenvolvimento conserva o default local |
| TEST_DATABASE_URL | Default SQLite em memoria; configurar somente destino dedicado e descartavel |

Booleanos aceitam variacoes de maiusculas/minusculas; off/on, yes/no, vazio e
outros tokens nao fazem parte desse contrato. A restricao evita interpretacao
diferente pelo Flask CLI. HttpOnly de sessao/remember e protecao CSRF permanecem
habilitados; nao foram adicionadas variaveis para desliga-los. testing mantem
debug desabilitado e, por padrao, SQLite isolado mesmo se DATABASE_URL existir.
SQLite continua util para testes sinteticos, nao substitui o PostgreSQL do dominio.

Erros informam o nome e a regra, sem imprimir chave ou URL. Validar a sintaxe
da URL e criar o engine nao comprovam conectividade, privilegios ou migrations.
Os drivers previstos continuam PostgreSQL/psycopg2 e SQLite/pysqlite.

## Gerar e manter uma chave propria

Gerar uma vez, em ambiente controlado, usando o gerador criptografico do Python:

```powershell
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
```

Guardar o resultado como SECRET_KEY em variavel do processo/gerenciador de
segredos ou em .env com acesso restrito. O minimo de 32 caracteres nao mede
entropia: use o gerador, nao frases ou repeticoes manuais. Nao publicar o
resultado em codigo, Git, conversa, logs, capturas ou evidencias de teste.

Manter a MESMA chave entre processos e reinicios da mesma instalacao. Nao
gerar uma chave em cada startup. Troca da chave invalida sessoes anteriores;
nao configurar a chave antiga conhecida como fallback para conservar cookies.
.env e local/ permanecem fora da imagem e do Git. .env.example e um modelo
local, nao um conjunto de segredos de producao.

## Pontos de entrada

Executar a partir da raiz Git vittal-inventaris e usar a .venv:

```powershell
.\.venv\Scripts\python.exe run.py
.\.venv\Scripts\python.exe -m app.cli routes
.\.venv\Scripts\python.exe -m app.cli run
```

run.py usa o factory antes de app.run e desliga o carregamento tardio de
dotenv do servidor. app.cli e o Flask CLI (FlaskGroup), com os mesmos comandos
da aplicacao e extensoes. Ele prepara o snapshot da raiz antes de o Click
processar FLASK_DEBUG e desliga a busca automatica de dotenv pelo cwd.
Para debug local explicito, usar FLASK_DEBUG=1 ou --debug. Producao rejeita debug.

A CLI generica continua disponivel para quem configura seu ambiente:

```powershell
$env:FLASK_SKIP_DOTENV = "1"
.\.venv\Scripts\python.exe -m flask --app app:create_app routes
```

Nessa variante, o Flask controla sua flag de debug pelas variaveis do processo
e opcoes da CLI; nao depender de busca de arquivos pela CLI generica. Preferir
app.cli para unificar preparacao do .env. Nenhum destes comandos de servidor
de desenvolvimento equivale a WSGI/proxy/HTTPS institucional.

## Docker Compose

O Compose encaminha explicitamente ambiente, debug, chave, URL, Secure e
SameSite. Definir uma variavel no .env do Compose, sozinha, nao a injeta no
container: a declaracao environment e necessaria. As variaveis reais do processo
prevalecem sobre o arquivo do Compose. Usar --env-file explicito quando chamado
fora da raiz, e nao misturar arquivos de outra aplicacao.

DATABASE_URL e exigida pelo Compose. SECRET_KEY vazia ainda permite o modo
local, mas e rejeitada pelo factory em producao. Secure ausente deixa o factory
escolher o default do ambiente; valor explicito invalido/inseguro gera erro.
Os booleanos do Compose tambem devem usar os tokens documentados acima.
.dockerignore exclui .env, .env.* reais e local/; nao usar build args para chaves.
Evitar docker compose config/inspect completos em logs: podem revelar segredos.

## Bootstrap e limites

auth criar-coordenador-inicial nao tem mais senha no codigo: a senha e
informada por quem executa (prompt oculto ou opcao) e o comando e recusado em
producao (correcao da Etapa 20, politica P-06 aceita em 2026-11-22). Em uma
instalacao real o primeiro coordenador e criado com auth criar-usuario, com
perfil COORDENADOR e senha definidos por quem instala. Isso nao declara concluida
a politica institucional de provisionamento (solicitacao de conta, etapa 18).

WSGI/proxy/HTTPS, certificados, rede/portas, privilegios, credenciais reais,
backup/restauracao e operacao no destino continuam adiados conforme
[decisoes vigentes](decisoes-vigentes.md) e local/refinamentos_futuros.md.
Nao se presumem distribuicao Linux, dominio ou infraestrutura institucional.
