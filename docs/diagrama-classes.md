# Diagrama de Classes

O Diagrama de Classes e a fonte principal para a organizacao do dominio do VITTAL Inventaris.

Este documento registra que futuras implementacoes de classes, models, enums, services e repositories devem respeitar as responsabilidades e estruturas definidas no Diagrama de Classes.

## Correspondencia vigente em 2026-10-26

Revisao grafica em 2026-10-28: [Classes atualizadas](Diagramas%20Atualizados/Classes/README.md).
Representam o projeto a entregar, nao somente classes implementadas. Tres
recortes (dominio, services, enums) e geral compartilham definicoes; fonte antiga
preservada e entrada da raiz redirecionada. Nomes novos em ingles; classes
Usuario/UsuarioService/PerfilUsuario existentes nao foram renomeadas no codigo.
Ausencia de implementacao nao cancela previsoes. GLPI sai por decisao expressa;
upgrade fica fora desta versao grafica por escolha do responsavel, mas continua
pendente. Descarte, dashboards, prioridade e manutencao individual foram mantidos.
MaintenanceRecord representa 1 OS -> N registros, sem inventar campos ainda nao
definidos. A matriz e o README do conjunto distinguem previsoes de entregas.

Ler o [catalogo de decisoes](decisoes-vigentes.md) e a
[matriz de conciliacao](estado-e-rastreabilidade.md). O .puml inclui conceitos
futuros; nao e inventario exclusivo de classes implementadas. Nao e exigido criar
uma classe separada por cada nome historico se o comportamento possui local claro.

| Conceito | Codigo observado | Qualificacao |
| --- | --- | --- |
| Laboratorio / EstacaoTrabalho | Laboratory / Workstation | Models ORM, estacao fixa |
| AtivoTI / Gabinete / Monitor | ITAssetMixin / ComputerCase / Monitor | Abstracao sem tabela propria |
| Chamado / HistoricoChamado | Ticket / TicketHistory | Quatro escopos; RESOLVIDO, nao CONCLUIDO |
| OrdemServico / TipoProblema | ServiceOrder / ProblemType | Alvo inclui estacao; classificacao na OS |
| InventarioService / ChamadoService / OrdemServicoService | InventoryService / TicketService / ServiceOrderService | Casos de uso presentes |
| AuthService / UsuarioService | AuthService / UsuarioService | Autenticar separado de gestao administrativa |
| HistoricoChamadoService | Eventos em TicketService e ServiceOrderService | Extracao nao implementada nem obrigatoria so pelo nome |
| ManutencaoRegistro/ManutencaoService | Sem implementacao | Direcao aprovada, detalhes ainda abertos |
| DescarteAtivo / DashboardService | AssetDisposal / DashboardService previstos | Mantidos no projeto grafico, nao classes prontas |
| UpgradeGabinete | Sem implementacao | Fora desta versao grafica por decisao expressa; continua pendente |
| GlpiAdapter | Sem integracao | Retirado do projeto vigente por decisao expressa |

Os models dependem do ORM e Usuario atende ao Flask-Login; a restricao abaixo
e contra fluxo HTTP/logica de tela no dominio, nao alegacao de dominio puro.

Estado em 2026-10-22: as classes listadas incluem previsoes, nao apenas
implementacoes. `ManutencaoRegistro` ainda nao consta como classe no `.puml`
consultado nem no codigo. Nomes/status/escopos de chamados e responsabilidades
de historico precisam de reconciliacao na revisao. Consulte o
[processo vigente](processo-desenvolvimento.md) antes de resolver divergencias.

## Papel do diagrama de classes

O Diagrama de Classes orienta:

- classes do dominio;
- responsabilidades de cada classe;
- enums;
- services;
- repositories;
- associacoes entre objetos do dominio;
- separacao entre camada de dominio e camada de aplicacao.

## Regras obrigatorias

- As classes do dominio devem refletir os conceitos definidos nos documentos tecnicos do projeto.
- Services devem representar casos de uso e regras de negocio.
- Repositories devem representar a interface de acesso aos dados persistidos.
- Enums devem ser criados apenas quando houver definicao de estados, tipos ou categorias no dominio.
- O dominio nao deve conter chamadas HTTP para GLPI, fluxo de requisicao Flask ou logica de tela; models ORM permanecem conforme arquitetura.md.

## Enums centrais

Os nomes conceituais do planejamento original incluem, no minimo:

- `PerfilUsuario`
- `EscopoChamado`
- `AlvoTipo`
- `Prioridade`
- `StatusChamado`
- `StatusOS`
- `TipoManutencao`
- `SituacaoOperacional`
- `DisplayConnection`

Esses estados e categorias devem guiar tanto a modelagem do dominio quanto a futura persistencia.

No codigo, nomes correspondentes incluem TicketScope, TicketStatus, ProblemScope,
ServiceOrderTargetType, ServiceOrderStatus, MaintenanceType e OperationalStatus.
Prioridade nao existe como enum implementado. Nao traduzir automaticamente valores
persistidos; reconciliar nomes conceituais, Python e colunas em vez de equipara-los.

`DisplayConnection` padroniza o tipo de conexao de video do monitor, como
`HDMI`, `VGA`, `DISPLAYPORT`, `DVI`, `USB_C` e `OUTRA`. O objetivo e evitar
variacoes textuais no cadastro e permitir filtros e relatorios futuros.

## Classes de dominio principais

### Laboratorio

Representa o espaco fisico institucional onde as estacoes estao organizadas.

Responsabilidades esperadas:

- identificar o laboratorio;
- agrupar estacoes;
- servir de contexto para inventario, chamados e manutencoes.

### EstacaoTrabalho

Representa a posicao fixa dentro do laboratorio.

Regras importantes:

- e a ancora fisica do sistema;
- pode ter um gabinete atual e um monitor atual;
- precisa preservar historico de alocacoes.

### AtivoTI

Classe de software abstrata para concentrar o que gabinete e monitor tem em comum.

Essa abstracao organiza o dominio, mas nao obriga a existencia de uma tabela unica no banco.

Na implementacao atual, `AtivoTI` e materializado como uma abstracao de codigo por
meio de `ITAssetMixin`. Isso significa que `ComputerCase` herda os atributos comuns
de ativo, e `Monitor` tambem herda a mesma base desde o Bloco 5.

A decisao aprovada foi nao criar uma tabela relacional `ativo_ti` neste momento.
Cada ativo concreto mantem sua propria tabela do DER, como `gabinete` e
`monitor`, enquanto o codigo reaproveita os campos comuns. Essa escolha reduz a
complexidade de joins e migrations agora, preserva aderencia ao DER atual e ainda
mantem o sistema escalavel para novos tipos de ativo.

### Gabinete

Representa o ativo computacional principal.

Deve respeitar o DER e o Diagrama de Classes, incluindo:

- dados patrimoniais;
- atributos tecnicos;
- situacao operacional;
- historico de alocacao;
- upgrades;
- manutencoes;
- descarte;
- nao inclui sincronizacao GLPI no projeto vigente.

### Monitor

Representa o monitor como ativo individualizado.

Tambem deve possuir patrimonio, estado operacional e historico; GLPI foi retirado do projeto vigente.

### Usuario

Representa os usuarios persistidos do sistema.

Perfis persistidos:

- professor;
- tecnico;
- coordenador.

Aluno nao entra como usuario persistido na versao atual.

### Chamado

Representa a ocorrencia relatada.

Regras importantes:

- pode ser aberto por usuario autenticado ou por requerente externo;
- pode ser de laboratorio, estacao, gabinete ou monitor no Bloco 8;
- nao deve absorver a classificacao tecnica final do problema;
- deve manter historico de status;
- deve suportar protocolo de consulta para fluxo externo.

### HistoricoChamado

Representa os eventos do ciclo de vida do chamado.

Serve para rastrear alteracoes de status e observacoes relevantes.

### TipoProblema

Padroniza os codigos de problema utilizados no diagnostico tecnico.

A classificacao tecnica fica mais associada a ordem de servico do que ao chamado inicial.

### OrdemServico

Representa a execucao tecnica do atendimento.

Responsabilidades esperadas:

- associar tecnico responsavel;
- associar tipo de problema;
- aceitar laboratorio, estacao, gabinete ou monitor como alvo principal;
- registrar diagnostico;
- registrar servico executado;
- controlar andamento tecnico.

### ManutencaoRegistro

Materializa o registro final da manutencao executada.

Em chamados de laboratorio, uma ordem de servico pode resultar em mais de um registro de manutencao, um por ativo efetivamente avaliado ou manipulado.

### AlocacaoGabineteEstacao e AlocacaoMonitorEstacao

Representam o historico de movimentacao dos ativos entre estacoes.

Essas classes sao essenciais para manter rastreabilidade do contexto fisico.

### UpgradeGabinete

Representa alteracoes tecnicas relevantes no gabinete, preservando historico.

### DescarteAtivo

Representa o descarte de gabinete, monitor ou peca vinculada.

## Services de referencia

Os services aprovados como referencia arquitetural incluem:

- `AuthService`
- `UsuarioService`
- `InventarioService`
- `ProblemTypeService`
- `ChamadoService`
- `OrdemServicoService`
- `HistoricoChamadoService`
- `ManutencaoService`
- `DashboardService`

### AuthService

Centraliza autenticacao e autorizacao dos usuarios persistidos.

### InventarioService

No pacote 3/CR-02, os nomes e contratos de vinculo/desvinculo do
`InventoryService` sao preservados. Atribuicoes passam a usar a mesma admissao
transacional das retiradas; conflito de unicidade de alocacao e exposto por
`AllocationConflictError`, subclasse de `ValueError` ja tratada pelos controllers.
Nao se acrescentou model de dominio nem outro coordenador de transacoes.
Indices parciais/diagnostico estao qualificados em `modelo-relacional.md`;
nao se infere coerencia concorrente integral entre tabelas a partir deles.

Centraliza:

- cadastro e atualizacao de ativos;
- importacao de JSON tecnico;
- vinculacao e movimentacao;
- atualizacao de situacao operacional;
- upgrade;
- descarte;
- consulta de historico.

### ChamadoService

Centraliza:

- abertura de chamado autenticado;
- abertura de chamado externo;
- geracao e consulta de protocolo;
- atribuicao de tecnico;
- alteracao de status;
- encerramento;
- consulta de historico.

### OrdemServicoService

Centraliza a execucao tecnica do atendimento.

### ManutencaoService

Centraliza a geracao dos registros finais de manutencao.

### DashboardService

Centraliza consolidacao e entrega de indicadores analiticos.

### GlpiAdapter - registro historico, retirado do projeto vigente

O desenho anterior encapsulava aqui a integracao externa com GLPI. A decisao
de 2026-10-28 retirou essa integracao; nao implementar esta classe por esta lista.

## Regras de implementacao

- Services nao devem ser substituidos por controllers com logica pesada.
- Repositories nao devem conter regra de negocio de alto nivel.
- Integracao com GLPI deve ficar fora do dominio.
- O bootstrap inicial do projeto pode criar a estrutura de pastas e classes-base, mas nao deve inventar entidades fora do DER e do Diagrama de Classes.

## Registro historico: implicacoes para as tarefas 3 e 3.1

Bootstrap ja implementado; esta secao preserva a intencao inicial, nao tarefa atual.

Na fase de bootstrap:

- a estrutura de diretorios deve refletir a divisao em `controllers`, `services`, `domain`, `repositories`, `integrations`, `dashboards` e `config`;
- a implementacao inicial deve preparar o terreno para esses modulos, mesmo que nem todos tenham conteudo funcional ainda;
- o objetivo e alinhar o esqueleto do backend com o desenho de classes e responsabilidades ja aprovados.
