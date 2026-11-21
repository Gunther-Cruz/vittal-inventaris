# Modelo Relacional

O DER Revisado e a fonte principal para a modelagem relacional do VITTAL Inventaris.

O DER orienta tabelas, campos, chaves e relacionamentos, em conjunto com as
[decisoes aprovadas](decisoes-vigentes.md). Divergencias ja conhecidas nao autorizam
alterar schema automaticamente. A [matriz de rastreabilidade](estado-e-rastreabilidade.md)
identifica pontos de conciliacao para o Reviewer.

## Implementado versus previsto

Revisao grafica em 2026-10-28: [DER atualizado e recortes](Diagramas%20Atualizados/Entidade-Relacionamento/README.md)
representam a base fisica versionada e a previsao de descarte solicitada pelo
responsavel, sem notas explicativas nas imagens. A conciliacao com o projeto
previsto reintegrou titulo, prioridade, urgencia e observacao_encerramento em
CHAMADO; nao foram implementados nem houve migration. O geral tem 12 entidades
e 131 campos (118 existentes mais nove de descarte e quatro de chamado);
isso nao significa 12 tabelas implementadas. Campos detalhados de
MANUTENCAO_REGISTRO ainda exigem definicao; o conceito foi mantido em classes,
sem inventar colunas nesta tarefa.
O arquivo da raiz de docs redireciona para a nova fonte. Originais preservados.
Foram conferidas 11 tabelas, 118 colunas e 24 FKs no PostgreSQL local, somente
por leitura de metadados. Banco em c1d2e3f4a5b6, anterior a d2e3f4a5b6c7:
os quatro indices parciais ainda nao estao nesse banco; nenhuma migration foi
aplicada. Nomes/tipos/nulabilidade/tamanhos/precisao das colunas e FKs conferem
com os models. Evidencia e limites no indice do DER. Isso nao verifica fluxos
funcionais nem altera a triagem dos defeitos de contexto/concorrencia.

Existem models/migrations de usuario, laboratorio, estacao, gabinete, monitor,
alocacoes, tipo de problema, chamado/historico e OS. Onze revisoes Alembic estao
presentes; isso nao comprova a revisao aplicada no banco de trabalho atual.
MANUTENCAO_REGISTRO, UPGRADE_GABINETE e DESCARTE_ATIVO permanecem previsoes,
nao tabelas implementadas. DESCARTE_ATIVO voltou ao DER por decisao do responsavel,
mantendo os nove campos e relacionamentos anteriores; upgrade permanece fora
da imagem, sem cancelar sua implementacao futura. GLPI foi retirado
da integracao planejada em 2026-10-28, sem limpeza de codigo/banco nesta tarefa.
O DER anterior misturava essas finalidades e foi preservado no historico.
O novo DER permanece sujeito a revisao independente.

Estado em 2026-10-22: o DER inclui previsoes futuras e divergencias em
relacao ao schema implementado, especialmente CHAMADO. `MANUTENCAO_REGISTRO` e
descrito neste texto, mas ainda nao tem entidade no `.puml` consultado nem model
implementado. Uma divergencia deve ser triada conforme o
[processo vigente](processo-desenvolvimento.md), sem sobrescrever banco ou codigo
para obter alinhamento apenas nominal. A revisao grafica posterior esta indicada acima.

## Papel do banco

### Alocacoes abertas - pacote 3, opcao A (2026-10-27)

A revisao `d2e3f4a5b6c7`, posterior a `c1d2e3f4a5b6`, acrescenta quatro indices
unicos parciais com `WHERE data_fim IS NULL`: por `id_gabinete` e `id_estacao`
em `alocacao_gabinete_estacao`; por `id_monitor` e `id_estacao` em
`alocacao_monitor_estacao`. Models declaram os mesmos nomes e predicados;
SQLite possui o predicado equivalente apenas para testes isolados de metadados.
Historicos fechados podem repetir ativo/estacao; gabinete e monitor continuam
ocupando slots independentes. A migration original `f7a9c2d4e6b8` foi preservada.

O upgrade exige PostgreSQL online e diagnostica duplicidades abertas, vinculos
sem historico aberto correspondente, historicos divergentes do vinculo atual e
status incompativeis. Se encontrar conflitos, interrompe antes dos indices com
contagens/IDs limitados e solicita decisao de saneamento. Nao escolhe vencedor,
encerra historico ou altera dados. Upgrade/downgrade nao saneiam a base de trabalho.

Os indices impedem duplicidades abertas, mas nao constituem restricao entre
tabelas para toda coerencia de vinculo/status/historico. A investigacao DEV
reproduziu desvinculo antigo continuando apos retirada e nova vinculacao, com
perda do vinculo atual do substituto, sem violar esses indices. Esse limite
requer triagem do Tech Lead; nao representa regra aprovada ou concorrencia
integralmente resolvida. Nao foram adotados locks explicitos nem versionamento.

O PostgreSQL e a fonte de verdade do VITTAL Inventaris.

Mesmo quando houver sincronizacao com o GLPI, os dados principais do inventario, da manutencao, do historico e dos chamados devem ser armazenados e consultados a partir do PostgreSQL.

## Regras obrigatorias

- Nenhuma tabela, campo, chave, constraint ou relacionamento deve ser criado fora do que estiver definido nos documentos tecnicos do projeto sem justificativa previa e aprovacao.
- O modelo relacional do VITTAL nao deve depender estruturalmente do schema do GLPI.
- O banco do GLPI nao deve ser tratado como banco principal.
- Campos de sincronizacao com GLPI nao devem ser obrigatorios em entradas de usuario.
- A modelagem deve privilegiar rastreabilidade, historico e apoio a decisao.

## Estruturas centrais do dominio

O nucleo relacional do projeto gira em torno destes blocos:

### Estrutura fisica

- `LABORATORIO`
- `ESTACAO_TRABALHO`
- `GABINETE`
- `MONITOR`
- `ALOCACAO_GABINETE_ESTACAO`
- `ALOCACAO_MONITOR_ESTACAO`

### Atendimento e fluxo tecnico

- `USUARIO`
- `CHAMADO`
- `HISTORICO_CHAMADO`
- `TIPO_PROBLEMA`
- `ORDEM_SERVICO`
- `MANUTENCAO_REGISTRO`

### Ciclo de vida do ativo

- `UPGRADE_GABINETE`
- `DESCARTE_ATIVO`

## Regras conceituais importantes

### Estacao como ancora fisica

Laboratorio e fixo.

Estacao de trabalho e fixa dentro do laboratorio.

Gabinete e monitor podem mudar de estacao ao longo do tempo.

Por isso:

- a estacao e a ancora fisica/lógica do sistema;
- o vinculo atual pode ficar na estacao;
- o historico de movimentacao deve ser preservado em tabelas de alocacao.

### Ativos separados

Gabinete e monitor sao ativos separados, com patrimonio e historico proprios.

Nao devem ser tratados como um unico objeto simplificado.

### Chamado com escopos diferentes

O projeto trabalha com um unico conceito de chamado, mas com escopos diferentes:

- chamado de estacao;
- chamado de laboratorio;
- chamado de gabinete;
- chamado de monitor.

Os dois ultimos escopos foram implementados no Bloco 8. O DER grafico ainda
precisa incorporar/reconciliar essa evolucao e os campos correspondentes.

O modelo relacional deve permitir esse comportamento sem duplicar a ideia de chamado em duas tabelas separadas.

### Historico como requisito central

O sistema deve manter historico util de:

- movimentacao;
- manutencao;
- upgrades;
- descarte;
- evolucao de chamados;
- mudanca de estado operacional.

## Regras derivadas do DER

### CHAMADO

O chamado deve suportar:

- abertura por usuario autenticado;
- abertura externa por requerente nao persistido;
- vinculo com laboratorio;
- vinculo opcional com estacao;
- escopo e alvo coerentes com o fluxo funcional;
- status e historico proprios; prioridade e previsao adiada, nao campo atual;
- campos de sincronizacao com GLPI quando previstos.

### ORDEM_SERVICO

O tipo de problema entra na ordem de servico, nao no chamado inicial.

Essa separacao deve ser preservada no banco e no backend.

A ordem de servico deve aceitar laboratorio, estacao, gabinete ou monitor como
alvo principal. A inclusao de `id_estacao` em `ORDEM_SERVICO` foi aprovada para
preservar a estacao de trabalho como ancora fisica tambem no fluxo tecnico.
Mesmo assim, a OS continua tendo um alvo principal; manutencoes que afetarem
varios ativos devem ser materializadas depois por `MANUTENCAO_REGISTRO`.

### MANUTENCAO_REGISTRO

O registro de manutencao materializa o resultado tecnico da ordem de servico.

Em manutencoes de laboratorio, o sistema pode precisar gerar multiplos registros a partir de uma mesma ordem, um para cada ativo efetivamente avaliado ou manipulado.

### USUARIO

Os perfis persistidos do sistema sao:

- `PROFESSOR`
- `TECNICO`
- `COORDENADOR`

Aluno nao deve ser persistido como usuario do banco na versao atual.

## Campos de sincronizacao GLPI

Campos de apoio a sincronizacao com o GLPI, como identificadores externos, status de sincronizacao e data da ultima sincronizacao, devem existir somente quando previstos pelo DER Revisado.

Exemplos previstos:

- `glpi_computer_id`
- `glpi_monitor_id`
- `glpi_ticket_id`
- `glpi_sync_status`
- `glpi_last_sync_at`

Esses campos serao controlados pelo sistema e nao devem ser tratados como campos obrigatorios enviados pelo usuario em contratos de entrada.

## Implicacoes para implementacao

Antes de criar models e migrations, o Codex deve confirmar:

- nomes exatos das tabelas e colunas no DER;
- cardinalidades principais;
- campos obrigatorios e unicos;
- regras de vinculacao atual versus historico;
- campos de sincronizacao com GLPI;
- regras especiais de chamado, OS e manutencao.

Se houver divergencia entre uma ideia nova e o DER, a implementacao deve parar e explicar a divergencia antes de prosseguir.
