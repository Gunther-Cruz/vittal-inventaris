# Classes - revisao de 2026-10-28

Diagramas de projeto, nao inventario exclusivo do codigo pronto. Preservam o
escopo previsto ainda valido, incorporam decisoes posteriores e usam nomes do
codigo quando ja estabelecidos. Imagens sem notas, cores ou rotulos de estado.
A presenca de uma classe/metodo/enum nao certifica implementacao.

## Imagens

| Visao | Fonte | Exportacoes |
| --- | --- | --- |
| Dominio (slide 15) | [PUML](fontes/Classes_Dominio.puml) | [PNG](imagens/Classes_Dominio.png) / [SVG](imagens/Classes_Dominio.svg) |
| Services (slide 16) | [PUML](fontes/Classes_Services.puml) | [PNG](imagens/Classes_Services.png) / [SVG](imagens/Classes_Services.svg) |
| Enums (slide 17) | [PUML](fontes/Classes_Enums.puml) | [PNG](imagens/Classes_Enums.png) / [SVG](imagens/Classes_Enums.svg) |
| Completo (consulta) | [PUML](fontes/Classes_VITTAL_Inventaris.puml) | [PNG](imagens/Classes_VITTAL_Inventaris.png) / [SVG](imagens/Classes_VITTAL_Inventaris.svg) |

As quatro visoes incluem as mesmas definicoes em fontes/partes/, evitando
copias de atributos, metodos e valores de enums. O geral inclui dependencias
entre services, dominio e enums. O recorte services distribui os nove servicos
em tres colunas, em formato horizontal para o slide, e mostra as dependencias
com as classes de dominio, apenas com seus nomes, na faixa inferior. Mantem
linhas ortogonais e o conteudo compartilhado. As mesmas 25 dependencias sao
compartilhadas com a visao completa; UsuarioService -> AuthService e a chamada
entre services representada, nao se inventam chamadas para preencher o desenho.
Setas tracejadas indicam dependencia, nao sequencia de requisicoes. Enums ficam
alinhados em duas colunas, sem ligacoes artificiais entre conjuntos de valores.
Dominio possui colunas por proximidade funcional, sem retirar associacoes.
Controllers/repositories/security ficam
para o estrutural; nao foram eliminados da arquitetura.

## Correspondencia com o planejamento anterior

| Anterior | Representacao atual | Motivo |
| --- | --- | --- |
| Laboratorio, EstacaoTrabalho | Laboratory, Workstation | Nomes Python existentes; estacao continua posicao fixa |
| AtivoTI | ITAssetMixin abstrato no modelo conceitual | Reuso por heranca sem tabela ativo_ti; nao afirma uso de abc.ABC |
| Gabinete | ComputerCase | 13 atributos proprios, incluindo id, mais sete herdados: 20 no total |
| Monitor | Monitor | id, polegadas e conexao; demais atributos herdados, inclusive compra |
| Chamado, HistoricoChamado | Ticket, TicketHistory | Quatro escopos, eventos tipificados, nomes atuais |
| TipoProblema | ProblemType | Codigo inteiro e escopo tipificado, sem classificar chamado publico |
| OrdemServico | ServiceOrder | Inclui estacao como alvo; chamado opcional |
| DescarteAtivo | AssetDisposal | Previsao mantida, seis atributos nao relacionais do desenho anterior |
| UpgradeGabinete | Fora desta versao grafica | Exclusao expressa somente da imagem; implementacao continua pendente |
| ManutencaoRegistro | MaintenanceRecord | Direcao aprovada 1 OS -> N registros por ativo efetivamente atendido |
| InventarioService | InventoryService | Casos de uso existentes mais importacao JSON e descarte previstos |
| consultarHistoricoAtivo | InventoryService.get_asset_history(asset) | Consulta completa prevista: alocacoes, manutencoes e descarte; nao apenas listagens de alocacao |
| ChamadoService, OrdemServicoService | TicketService, ServiceOrderService | Nomes e principais contratos presentes no codigo |
| HistoricoChamadoService | TicketHistoryService | Responsabilidade prevista preservada; hoje eventos estao em TicketService/ServiceOrderService; extracao nao e obrigatoria so pelo nome |
| ManutencaoService, DashboardService | MaintenanceService, DashboardService | Previsoes mantidas; nao removidas por ausencia de implementacao |
| GlpiAdapter e atributos glpi* | Retirados | Decisao expressa de nao integrar GLPI, nao simples ausencia no codigo |
| Prioridade | Priority | Valores originais mantidos; enum e politica ainda nao implementados |

Foram mantidas 14 classes de dominio: a previsao UpgradeGabinete saiu por
decisao expressa e MaintenanceRecord, antes apenas descrita no texto, ganhou
representacao. O conjunto tem nove services e onze enums. ProblemTypeService
foi incluido porque a classificacao passou a ter seu proprio caso de uso.
AuthService permanece focado em autenticacao/hash; gestao de contas fica em
UsuarioService. Autorizacao geral permanece no modulo security/permissions.py,
nao em um metodo ficticio verificarPermissao de AuthService.

## Implementado, previsto e ainda sem detalhamento

- Models e enums presentes foram conferidos por metadados SQLAlchemy, sem
  create_app, conexao ou escrita em banco; nomes/parametros dos metodos atuais
  foram conferidos por AST. Nao sao novos testes funcionais.
- PerfilUsuario, OperationalStatus, DisplayConnection, ProblemScope, TicketScope,
  TicketStatus, TicketHistoryEvent, ServiceOrderStatus, MaintenanceType e
  ServiceOrderTargetType existem. Priority nao existe; BAIXA/MEDIA/ALTA/CRITICA
  preservam o planejamento original. Mantem-se INSPECAO: trocar por PREDITIVA
  ainda nao foi decidido. Nenhum valor persistido foi traduzido.
- Ticket preserva title, priority, urgency e closing_notes como correspondencias
  dos quatro campos futuros do desenho anterior. Foram tambem reintegrados a
  CHAMADO no DER e no detalhe, pois falta de implementacao nao os cancela.
  Eles continuam ausentes do codigo/banco; obrigatoriedade e contratos finais
  dependem de implementacao futura, nao de uma migration documental.
- AssetDisposal, MaintenanceRecord, TicketHistoryService, MaintenanceService,
  DashboardService e metodos import_computer_case_json/register_asset_disposal/get_asset_history
  representam previsoes, nao classes/metodos entregues. Suas assinaturas sao
  modelagem de referencia, nao contrato executavel congelado.
- A consulta completa do historico fica sob responsabilidade de InventoryService,
  reunindo os registros pertinentes ao ativo; list_computer_case_allocations e
  list_monitor_allocations continuam consultas especificas de movimentacao.
  get_asset_history foi restaurado como referencia do projeto, nao implementado
  nesta tarefa. A politica de acesso e o formato da resposta ainda acompanham
  a implementacao futura, sem criar outro service ou DTO por este desenho.
- MaintenanceRecord mantem apenas o conceito e as associacoes aprovadas: OS e
  ativos atendidos. Nao inventa campos nem FKs. Laboratorio/estacao como alvo do
  registro, classificacao por item, grupos tecnicos alteraveis e antes/depois
  ainda exigem decisao. O DER nao ganhou uma tabela de colunas inventadas.
- Autocadastro do professor e Google institucional continuam previstos; regras
  de aprovacao/provisionamento ainda em aberto, sem classe de integracao nova.
  Indicadores tambem precisam de formulas e criterios de aceite.
- Alocacoes e descarte se relacionam com Usuario; ser tecnico e regra de
  autorizacao, nao subtipo de tabela. Criador/responsavel em Ticket sao papeis
  distintos. As cardinalidades nao certificam as invariantes entre tabelas.

## Preservacao e validacao

Fonte anterior e imagens originais dos slides permanecem no
[acervo](../../historico/diagramas-anteriores-2026-10-28/README.md).
Classes_VITTAL_Inventaris.puml da raiz de docs redireciona para a fonte unica
atual. Nao houve alteracao de codigo, banco, migrations, checklists ou PPTX.

Gerar as quatro visoes na raiz do repositorio, ajustando o caminho do JAR:

~~~powershell
$jar = 'C:/Users/gunth/.vscode/extensions/jebbs.plantuml-2.18.1/plantuml.jar'
$src = 'docs/Diagramas Atualizados/Classes/fontes'
java '-DPLANTUML_LIMIT_SIZE=16000' -jar $jar -charset UTF-8 -checkonly $src
java '-DPLANTUML_LIMIT_SIZE=16000' -jar $jar -charset UTF-8 -tpng -o '../imagens' $src
java '-DPLANTUML_LIMIT_SIZE=16000' -jar $jar -charset UTF-8 -tsvg -o '../imagens' $src
~~~

O geral e material de consulta; slides usam os tres recortes. Validacao de
sintaxe/renderizacao e comparacao de fontes nao substituem revisao independente
ou QA. Escala final na apresentacao ainda sera conferida. Estrutural fica para
a proxima etapa; nenhum commit/push nesta entrega.
