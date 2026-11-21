# Arquitetura do VITTAL Inventaris

O VITTAL Inventaris segue uma arquitetura de monolito modular em camadas.

Atualizacao em 2026-10-28: GLPI foi retirado da integracao planejada pelo
responsavel; ver [decisao e desenho historico](decisoes-glpi.md). As mencoes
condicionais a GLPI nas secoes abaixo preservam o planejamento anterior e nao
autorizam implementacao. A camada integrations pode permanecer como estrutura
existente, sem integracao real; esta revisao nao altera codigo ou persistencia.

## Leitura vigente em 2026-10-26

Ver o [indice documental](README.md), o [catalogo de decisoes](decisoes-vigentes.md)
e a [matriz de rastreabilidade](estado-e-rastreabilidade.md). A estrutura e um
monolito em camadas, organizado principalmente por responsabilidades tecnicas,
nao modulos de negocio independentes. Nao se declara DDD completo, Clean
Architecture pura, arquitetura hexagonal ou API REST completa. Rotas HTTP e
templates nao bastam para caracterizar uma API REST.

Separacao de responsabilidades, Service Layer, repositories, app factory,
blueprints e autorizacao centralizada sao mecanismos concretos. Nao se afirma
aderencia integral a SOLID, ausencia de acoplamento ou desempenho medido.

## Contexto da qualificacao de 2026-10-22

Este documento combina principios vigentes e planejamento inicial. Bootstrap,
persistencia e varios modulos ja existem; as secoes de fases futuras nao devem
ser lidas como tarefas ainda pendentes. O processo de desenvolvimento e o direcionamento
atual estao em [processo-desenvolvimento.md](processo-desenvolvimento.md).

Na avaliacao anterior, as regras abaixo condicionavam a eventual integracao GLPI;
essa adocao foi retirada em 2026-10-28, conforme a nota de vigencia acima.
O monolito observado inclui `commands/` (entrada CLI), `security/` (autorizacao)
e `extensions.py` (extensoes Flask), alem das camadas originalmente listadas.
A declaracao antiga de dominio independente de Flask foi qualificada nesta
consolidacao: models combinam dominio e ORM, Usuario oferece o contrato do
Flask-Login e alguns services usam db.session. Isso descreve a escolha pragmatica
registrada no Bloco 1; nao autoriza reescrita nem certifica todas as dependencias.

O sistema sera implementado como uma aplicacao web Flask, com PostgreSQL como fonte de verdade para os dados do dominio. O GLPI sera tratado apenas como subsistema integrado de apoio, sem assumir o papel de base principal do VITTAL.

## Objetivo arquitetural

O VITTAL nao e apenas um cadastro de computadores e tambem nao e apenas uma interface para abertura de chamados.

O sistema deve:

- centralizar o inventario tecnico e institucional dos ativos;
- registrar ocorrencias e fluxo de manutencao;
- manter historico por ativo, estacao e laboratorio;
- permitir analise por laboratorio, modelo, tipo de problema e periodo;
- apoiar a tomada de decisao da equipe de TI.

Por isso, a arquitetura precisa ser simples o bastante para o escopo do TCC e solida o bastante para ser defendida tecnicamente.

## Principios obrigatorios

- O sistema nao sera dividido em microservicos nesta fase.
- O Flask sera o framework principal da aplicacao web.
- A interface inicial sera feita com Flask Templates, HTML, CSS e JavaScript.
- O PostgreSQL sera a fonte de verdade do sistema.
- O GLPI sera um subsistema auxiliar integrado.
- A aplicacao deve salvar primeiro no PostgreSQL e sincronizar depois com o GLPI.
- Falhas em integracoes externas nao devem impedir o funcionamento central do VITTAL.
- Controllers nao devem conter regra de negocio pesada.
- Services executam os casos de uso.
- Repositories isolam o acesso ao banco de dados.
- Models e enums representam o dominio e a persistencia.
- Dashboards devem consumir dados do PostgreSQL do VITTAL, nao diretamente do GLPI.

## Decisoes centrais

### VITTAL como sistema principal

O VITTAL e a camada principal da solucao. Ele concentra:

- interface;
- autenticacao;
- regras de negocio;
- organizacao institucional dos dados;
- historicos;
- dashboards;
- relatorios;
- indicadores.

O GLPI nao substitui o VITTAL. Ele apenas apoia operacoes de inventario tecnico e chamados quando essa integracao fizer sentido.

### PostgreSQL como fonte de verdade

O PostgreSQL do VITTAL guarda os dados principais do dominio. Mesmo quando houver sincronizacao com o GLPI, os registros oficiais do sistema devem existir e ser consultados a partir do banco do VITTAL.

### GLPI como integracao encapsulada

A integracao com GLPI deve ficar isolada em `app/integrations/` e ser organizada, no minimo, com os seguintes papeis:

- `glpi_client.py`: autenticacao e chamadas HTTP para a API;
- `glpi_mapper.py`: traducao entre o dominio do VITTAL e o formato esperado pelo GLPI;
- `glpi_adapter.py`: interface interna usada pelos services do sistema.

Controllers, dominio e repositories nao devem conhecer detalhes da API do GLPI.

## Camadas previstas

### Controllers

Camada responsavel por:

- receber requisicoes HTTP;
- validar entradas simples;
- chamar services;
- retornar respostas.

Controllers nao devem conter:

- regra de negocio complexa;
- acesso direto ao banco;
- chamadas diretas ao GLPI.

### Services

Camada responsavel pela execucao dos casos de uso.

Services coordenam:

- validacoes de negocio;
- transacoes;
- repositories;
- historicos;
- integracoes externas quando necessario.

Services previstos como referencia arquitetural:

- `AuthService`
- `InventarioService`
- `ChamadoService`
- `OrdemServicoService`
- `ManutencaoService`
- `DashboardService`
- `GlpiAdapter`

### Domain

Camada responsavel por representar os conceitos do sistema.

Ela deve conter:

- models;
- enums;
- estruturas de apoio do dominio.

Os models atuais dependem do Flask-SQLAlchemy por app.extensions; nao sao
entidades puras independentes do framework. O dominio nao deve conter fluxo
HTTP, templates, dashboards ou chamadas externas ao GLPI. Independencia total
do ORM nao e uma propriedade da implementacao atual nem tarefa aprovada.

### Repositories

Camada responsavel por isolar o acesso ao PostgreSQL.

Repositories devem concentrar:

- consultas;
- persistencia;
- operacoes especificas de banco;
- uso do ORM.

Services nao devem depender de SQL bruto ou de detalhes de driver.

### Fronteiras e limites atuais

O fluxo principal e controller/command -> service -> repository -> ORM/banco.
Models/enums participam como representacao dos dados; nao constituem uma etapa
HTTP independente. Controllers cuidam tambem da sessao web; commands oferecem
entrada CLI para bootstrap administrativo e seed, sem duplicar regras.

security/permissions.py centraliza politicas; security/decorators.py aplica
protecao as views. extensions.py permite init_app sem instancia Flask global
rigida. Esses modulos sao suporte transversal, nao novos subsistemas distribuidos.

O acesso ao banco e sincrono. Repositories ainda confirmam transacoes; alguns
services coordenam alteracoes pela mesma Session. app/transactions.py protege
oito caminhos delimitados, nao todo caso de uso. O complemento TrackedSession
do P1 B esta no working tree, com testes DEV e QA independente pendente.
Nao compor arbitrariamente services que confirmam internamente. Coordenacao
uniforme/Unit of Work foi adiada; ver catalogo de decisoes.

Complemento do pacote 3 (2026-10-27): as duas atribuicoes de ativos tambem usam
a admissao do P1 B, totalizando dez caminhos delimitados. Vinculo, status e
historico continuam na mesma Session e no unico commit final do repository.
O service traduz apenas SQLSTATE 23505 dos indices conhecidos de alocacao e
vinculo atual em ValueError controlado; outros erros conservam seu diagnostico.
Os quatro indices parciais sao a arbitragem de duplicidades da opcao A, sem
FOR UPDATE ou controle otimista. Desvinculo antigo sobreposto a nova vinculacao
permanece limite reproduzido para triagem, nao garantia encerrada pelos indices.

A separacao de InventoryService deve ser avaliada por responsabilidades e
mudancas concretas, nao so por tamanho. Nao ha refatoracao aprovada nesta etapa.

### Integrations

Camada responsavel por integracoes externas.

Toda integracao com GLPI deve ficar isolada em `app/integrations/`.

### Dashboards

Camada prevista para recursos analiticos com Dash, Plotly e Pandas.

Essa camada deve transformar dados persistidos em informacao gerencial.

## Estrutura sugerida de diretorios

Uma estrutura compativel com a arquitetura aprovada e:

```text
app/
  __init__.py
  controllers/
  services/
  domain/
    models/
    enums.py
  repositories/
  integrations/
  dashboards/
  templates/
  static/
  config/
migrations/
tests/
run.py
```

## Regra central de persistencia e sincronizacao

O fluxo correto para dados do dominio e:

1. Receber e validar os dados no VITTAL.
2. Persistir os dados no PostgreSQL.
3. Registrar o estado de sincronizacao quando aplicavel.
4. Sincronizar posteriormente com o GLPI por meio da camada de integracao.

O GLPI nao deve ser requisito para que o PostgreSQL funcione, nem para que o VITTAL execute seus fluxos principais.

## Registro historico: implicacoes para o bootstrap

As orientacoes abaixo pertencem ao planejamento inicial, ja materializado.
Nao representam a proxima tarefa; consultar backlog e rastreabilidade.

Na fase inicial do backend:

- o bootstrap Flask deve nascer alinhado a essa estrutura em camadas;
- a pasta correta e `controllers/`, nao `routes/`;
- o projeto deve preparar `app factory`, configuracao central e endpoint simples de health check;
- a integracao com banco e GLPI vem depois do bootstrap, sem quebrar a organizacao arquitetural aprovada.
