# Estado e rastreabilidade

Fotografia documental de 2026-10-26, por leitura de Git, codigo e registros.
Nenhuma bateria funcional foi executada nesta consolidacao. As evidencias abaixo
sao anteriores e pertencem aos seus autores/versoes; nao sao novo aceite.

## Acompanhamento vigente em 2026-11-12

Aceite do desenho 6.7 registrado em
local/analise_json_20261109/pacote_aceite_6_7.md. Planejamento 7/8 revisado no
escopo da primeira entrega; dependencias 9 conferidas pelo DEV nessa fatia.
Etapa 10 em execucao: retirada das datas de compra entregue e QA independente
aprovado em local/qa_remove_purchase_date_20261112/relatorio.md. Os 13 hashes
de entrega em final_review.json do DEV foram reconferidos pela coordenacao e
coincidem com os arquivos atuais. Nenhum teste funcional foi reexecutado aqui.
Revisao 03 e aceite humano desta entrega continuam pendentes.

B10.01/B11.08/B13.08 passam a decisoes documentadas, junto de B11.03 ja aceito;
nenhum novo BE/QA foi marcado. B11.01-02 (conciliacao semantica/comparacao),
B13.01 (catalogo final), B11.04-07 e B0.09 integrais permanecem abertos.
Detalhes e preservacao em
local/conferencia_checklists_etapa9_20261112/204544/relatorio.md.
As OSs observaveis sao separadas por servico (pecas, SO, BIOS/firmware); fonte
propria. A fotografia abaixo antecede essas decisoes posteriores e o aceite.

## Historico de acompanhamento em 2026-11-10
 
Atualizacao posterior de planejamento (2026-11-09): aprovados atributos nas dez
partes e servicos por alvo com tres comportamentos. Checklists B/F conciliados
com revisao integral da coleta, fonte pela finalizacao, OS observavel com evidencia
e resolucao independente do chamado. B9.05/F9.05 reabertos por alteracao do requisito,
nao por teste novo. Ordem detalhada centralizada no checklist operacional. Codigo
atual ainda tem fechamento/reabertura automaticos por OS e status manual de chamado
restrito ao coordenador: sao adaptacoes pendentes, nao comportamento entregue.
Codigo e funcionalidades existentes continuam; dados atuais, inclusive tipos/OSs
persistidos, foram declarados descartaveis em 2026-11-10. Novas regras ainda
exigem modelo, migrations e DEV.
Os atributos das dez partes, comparadores e destinos OS/aviso da etapa 4 estao
aprovados. A etapa 5 fechou comparadores nao nulos, OS automatica inicialmente
sem tecnico/tipo, vinculo por gabinete/componente/servico, evidencia principal
por coletado_em, recusa inicial e JSON permanente. Contratos de persistencia,
classes e banco permanecem abertos; etapa 6.1 reuniu a base e a proposta 6.2
recebeu parecer e cinco respostas do responsavel, consolidadas no catalogo
de decisoes. Protecao de proposta ultrapassada, aplicacao so do conjunto
controlado, atendimentos por alvo, evidencia da conclusao e acoes estruturadas
sao regras aprovadas, sem schema, implementacao ou QA aprovados. Diferencas
controladas exigem OS automatica conjunta; grupos de observacao definidos
atualizam historico e notificam sem OS automatica. O levantamento
de impacto em leitura foi registrado na etapa 3, cobrindo tipos, OS, chamados,
permissoes, gabinete, persistencia e telas. E marco documental, nao B11.04
integral nem implementacao. O proximo marco e B11.03, classes e banco juntos;
as evidencias QA anteriores nao validam essas regras novas. Reset de dados
sera considerado na etapa 6.3 somente apos verificacao do alvo Inventaris;
nenhum reset ou teste funcional foi executado nesta coordenacao.

Fonte operacional unica: checklists B/F, conciliados para entrega Docker local e
redacao por bloco. Preserva numeracao 0-21 e origens dos 13 pacotes/seis partes.
R0.02-03 continuam pendentes nas fontes disponiveis; nenhuma nova entrega de
produto ou QA foi gerada por esta conferencia. Detalhes anteriores de organizacao
estao no progresso e na fotografia local de 04/11, sem regras substituidas ativas.

Conferidos em leitura: ComputerCase ainda tem campos resumidos; ServiceOrder
exige tecnico/classificacao, possui narrativa e estados, mas finalizar nao aplica
troca de componentes. MaintenanceType nao possui UPGRADE. Dockerfile/Compose
existem, sem nova subida/validacao local nesta conferencia. Nenhum banco acessado.

Dependencias documentadas: B11.06 usa plano de schema/banco vazio B0.09,
cadeia final fica B0.06/B19.02; QA percorre desde Bloco 1;
B15.02 inclui coletas/decisoes como F15.06; B20 exige Docker local, nao servidor;
B21 inicia texto apos modelo e acompanha cada entrega. Nova aprovacao de backend
apos B10 passa a ser possivel no validador com referencia explicita de evidencia,
sem autoaceite. Propostas de troca manual/descarte componente em B11.08/B13.08/B14.06.

Historicos de QA abaixo preservam P1 B aprovado, P2 com ressalvas e complemento
P3 aprovado no escopo, com revisao/aceite pendentes. Pacotes 4-13 continuam dez
referencias abertas, salvo entrega posterior identificada e validada pelo responsavel.

## Atualizacao consolidada em 2026-10-28

As secoes seguintes preservam a fotografia de 2026-10-26. O estado posterior
dos pacotes e: P1 B aprovado pelo QA em seu escopo; P2 aprovado com ressalvas
de CLI generica e SQLite arquivo; P3 inicialmente reprovado por retirada
obsoleta, seguido de complemento condicional aprovado no escopo testado.
Revisao agrupada e aceite final permanecem pendentes, sem inicio de pacote 4.
Referencias locais: qa_p1b_20261026/relatorio.md,
qa_package2_20261027/relatorio.md, qa_package3_20261027/relatorio.md e
qa_package3_conditional_20261027/run_0a357671/SUMMARY.json.

O ultimo QA executou 374/374 testes em PostgreSQL e 74 cenarios proprios
(72 mais duas provas de visibilidade); a repeticao dos mesmos 72 com evidencias
ampliadas nao conta como outros 72 distintos. Dez controles negativos reproduzem
o codigo anterior, nao falhas toleradas no corrigido. Nova rodada nao teve
teste visual ou ciclo Alembic completo; fresh upgrade nao equivale a downgrade.
Migrations do complemento nao mudaram. Historico completo permanece no progresso.

## Versao observada em 2026-10-26

Nota documental de 2026-10-28: os [casos de uso revisados](Diagramas%20Atualizados/Casos%20de%20Uso/README.md)
substituem as fontes antigas da raiz; revisao independente pendente. A heranca
operacional entre coordenador e tecnico foi retirada. Autocadastro do professor
permanece planejado, com regra de aprovacao em aberto; codigo nao foi alterado.
GLPI foi retirado da integracao planejada, sem limpeza de codigo/persistencia.
As divergencias abaixo sao fotografia historica. O [DER revisado](Diagramas%20Atualizados/Entidade-Relacionamento/README.md)
foi confrontado com models/migrations e catalogos PostgreSQL: 11 tabelas,
118 colunas e 24 FKs; banco local ainda em c1d2e3f4a5b6, sem os quatro indices
de d2e3f4a5b6c7. Sem migration aplicada ou verificacao funcional nesta tarefa.
Classes foram atualizadas como projeto previsto; estrutural ainda aguarda sua
etapa. Revisao independente das novas classes e ultimas alteracoes do DER pendente.

Decisao posterior na mesma revisao: DESCARTE_ATIVO foi reincluido no DER de
apresentacao, mantendo o desenho anterior; nao implementado no banco. A figura
passou a 12 entidades, 127 campos e 27 relacoes, sem alterar os numeros da
inspecao fisica acima. UPGRADE_GABINETE continua pendente e fora da figura.
Rotulos criador/responsavel identificam os dois vinculos usuario-chamado.

Conciliacao posterior com a finalidade de projeto, nao inventario de codigo:
titulo/prioridade/urgencia/observacao_encerramento de CHAMADO reintegrados por
serem previsoes preservadas do desenho anterior. O DER passa a 131 campos;
nenhuma coluna criada no banco. Classes mantem descarte, dashboards, prioridade
e MaintenanceRecord (1 OS -> N registros), sem detalhar campos ainda indefinidos.

- Repositorio: vittal-inventaris, nao o repositorio existente na pasta pai.
- Branch: codex/correcoes-revisao.
- HEAD: ac43ba2e8d2f9e84935c6cde6fa728e546eddc8c, checkpoint do pacote 1.
- Alteracoes de produto anteriores a esta consolidacao: app/extensions.py,
  app/transactions.py, app/session.py e tests/test_bulk_transaction_ownership.py.
  Os dois ultimos ainda nao rastreados. Sao a entrega P1 B, nao edicoes documentais.
- OS e migration ja constam do repositorio nesse checkpoint. A fotografia de
  2026-10-22 que dizia OS local na main continua historica, nao estado atual.
- Sem troca de branch, commit, push, alteracao de banco ou de codigo nesta etapa.

## Requisito, implementacao e evidencia

Os caminhos abaixo sao relativos a raiz do repositorio. Evidencias em local
nao acompanham clones/GitHub; sua ausencia limita a verificabilidade externa.

| Area | Implementacao observada | Evidencia disponivel e qualificacao |
| --- | --- | --- |
| Bootstrap e persistencia | app/__init__.py, extensions.py, config/, migrations/versions/ | Dez migrations presentes; QA do Bloco 9 registrou upgrade/downgrade/upgrade e check em PostgreSQL exclusivo |
| Usuarios/auth | auth_service.py, usuario_service.py, usuario_repository.py, auth/usuario controllers, commands/auth_commands.py, security/ | Testes versionados de usuarios/auth, historico do Bloco 1 e suite QA; nao equivale a configuracao de producao segura |
| Laboratorios/estacoes | InventoryService, Laboratory/Workstation, repositories/controllers/templates correspondentes | Testes versionados e roteiros locais dos blocos 2/3; posicionamento automatico em quatro colunas observado |
| Ativos | ITAssetMixin, ComputerCase, Monitor e respectivas migrations | Testes de service/fluxo dos blocos 4/5; edicao tecnica existe, manutencao granular nao |
| Alocacao | Modelos de alocacao e vinculo atual na Workstation; InventoryService | Suite e roteiros do Bloco 6; Reviewer encontrou concorrencia e sobrescrita historica, ainda abertos |
| Classificacao | ProblemTypeService/model/repository, controller e seed CLI | Bloco 7; faixas/imutabilidade no codigo e testes; nao faz parte da entrada publica do chamado |
| Chamados | TicketService, Ticket/TicketHistory, controllers publico/interno | Bloco 8 e testes; Reviewer aponta contexto contraditorio e exposicao publica a revisar |
| OS | ServiceOrderService/model/repository, controller, templates e c1d2e3f4a5b6 | Bloco 9 e QA real; fluxo sequencial verificado, integracao concorrente reprovada |
| Dashboard | controller/template de permissao; dashboards/__init__.py placeholder | Verifica acesso, nao entrega indicadores Dash/Plotly/Pandas |
| Google/GLPI | Sem integracao real | Objetivo Google e avaliacao GLPI nao sao funcionalidade implementada |
| Historico tecnico granular | Sem MaintenanceRecord/model/migration | Direcao 1 OS -> N registros planejada; upgrades, descarte, componentes e lote nao concluidos |

## Registros de avaliacao

| Origem | Resultado registrado | Limite |
| --- | --- | --- |
| QA do Bloco 9, 2026-10-22 | 205 testes passaram; adicionais 204 aprovados/10 falhas/7 observacoes; navegador 29/33; REPROVADA | Versao c72be7e mais working tree da epoca; falhas incluem repeticoes, nao dez defeitos distintos |
| Reviewer dos blocos 1-9 | 19 achados: 12 defeitos, seis melhorias necessarias, uma sugestao opcional | Cobertura desigual, nao exaustiva; parte dos experimentos sem logs brutos preservados |
| QA do pacote 1, 2026-10-26 | 224 testes, 144 provas principais e 78 cenarios HTTP aprovados; lacuna bulk identificada | Oito vazamentos originais corrigidos; contrato amplo REPROVADO nessa versao |
| DEV do P1 B, 2026-10-26 | Compilacao de 90 fontes; 103 testes novos; suite PostgreSQL 327 sem falhas/erros/skips | Resultado DEV, nao validacao independente; entrega sobre ac43ba2 mais working tree |
| Preparacao QA do P1 B | Manifesto conferido; scripts preparados; capture_result.json com manifest_matches=true | Nao executou a nova matriz/regressoes; sem parecer funcional novo. Relatorio antigo nao julga a correcao atual |

Fontes locais: qa_block9_20261022/relatorio.md e matrix.md;
code_review_20261022/relatorio.md; qa_package1_20261026/relatorio.md;
dev_qa_p1_01_20261026/relatorio.md;
qa_bulk_20261026/run_f753cde535/capture_result.json.
Acervo: qa_preservacao_20261023/README.md e lacunas.md. A preservacao de arquivos
e hashes nao e reexecucao funcional nem recupera evidencias que nunca existiram.

## Correcao corrente e dependencias

Mantem-se a ordem de 13 pacotes do progresso. Identificadores CR/B9/Q preservam
a autoria dos relatorios; nao foram inventados novos defeitos nem recontadas
manifestacoes. P1 B e alias aprovado de QA-P1-01, nao do B9-02 original.

| Pacote | Origem da revisao/QA | Estado/dependencia |
| --- | --- | --- |
| 1 - Rejeicao sem efeitos | CR-06 / B9-02; P1 B adicional | Escopo original aceito com ressalva; complemento DEV entregue, QA/revisao pendentes |
| 2 - Configuracao segura | CR-01 | Pendente; producao insegura deve ser tratada antes de exposicao real |
| 3 - Alocacao consistente | CR-02; investigacao Q-06 pertinente | Pendente; concorrencia e diagnostico previo de dados |
| 4 - Ciclo OS/chamado | CR-03/04, B9-01, Q-01/Q-03 | Pendente; precedencia administrativa/elegibilidade exigem decisao |
| 5 - Historico de alocacao | CR-08/12; ressalva QA de integridade | Pendente; preservar autoria/contexto e revisar retencao; modelagem aprovada antes de migration |
| 6 - Contexto historico OS | Q-02 do QA | Pendente; nao se resolve apenas corrigindo historico de alocacao |
| 7 - Contexto do chamado | CR-07 | Pendente; coerencia de referencias, depende da protecao transacional |
| 8 - Validacao de ativos | CR-05/10 | Pendente; erros controlados, faixas e limites justificados |
| 9 - Entradas de controle | CR-09/11, B9-03 | Pendente; filtros e booleanos estritos, sem regressao de formularios |
| 10 - Autorizacao/interface | CR-14/18, B9-04, Q-05 pertinente | Pendente; distinguir backend protegido de navegacao incoerente |
| 11 - Consulta publica | CR-13 | Pendente; politica de exposicao/identidade antes de implementar |
| 12 - Consultas eficientes | CR-15 | Pendente; depois de estabilizar contratos, medir consultas e paginar |
| 13 - Selecao OS | CR-19 e ressalva QA de IDs/idioma | Pendente; ergonomia depois das regras de alvo e acesso |

CR-16 (regressoes) e CR-17 (documentacao) sao transversais, nao achados esquecidos
ou pacotes extras. Q sao questoes/ressalvas de politica, nao todos bugs provados.
Esta consolidacao contribui para CR-17, sem declara-lo encerrado pelo proprio autor.
O aceite integral do Bloco 9 permanece pendente; Bloco 10 nao foi iniciado.

## Conciliacao documental para revisao independente

| Divergencia | Interpretacao vigente / acao pendente |
| --- | --- |
| Dominio independente de Flask versus models ORM | Texto arquitetural esclarecido: modelagem/persistencia combinadas, sem alegar dominio puro |
| Coordenador herda tecnico nos casos de uso | Decisao posterior restringe escrita tecnica/OS; ajustar representacao sem ampliar permissoes |
| Professor com Cadastrar conta | Cadastro web restrito a coordenador; futuro Google ainda precisa de especificacao |
| CHAMADO com dois escopos/CONCLUIDO | Codigo tem quatro escopos e RESOLVIDO; conferir nomes/nullable/constraints com migrations, sem migration silenciosa |
| DER USUARIO id_usuario/data_criacao | Codigo usa id/created_at/updated_at; registrar correspondencia, nao renomear persistencia por aparencia |
| Prioridade, titulo, urgencia, GLPI em CHAMADO | Previsoes nao implementadas; rotular futuro ou separar da visao implementada, sem apagar requisitos por ausencia no codigo |
| ManutencaoRegistro previsto so em textos | Nao desenhar como implementado; detalhes do Bloco 10 permanecem abertos |
| HistoricoChamadoService no checklist/diagrama | Comportamento existe em TicketService/ServiceOrderService; extracao nao e requisito automatico |
| Monitor/DisplayConnection e ITAssetMixin | Reconciliar nomes conceituais, campos concretos e enum, sem tabela abstrata inventada |
| Mapa e movimento nos checklists | Lista/navegacao nao e mapa final; desvincular+vincular nao e comando unico. Preservar caixas e conferir criterio |
| INSPECAO versus proposta PREDITIVA | Implementado INSPECAO; decisao/migration ainda abertas |

Reviewer deve distinguir diagrama de requisitos/conceitual de diagrama da
implementacao e modelo relacional fisico. Nao trocar finalidade silenciosamente.
Os sete diagramas atuais ficaram intactos nesta consolidacao. A copia em
historico preserva seu estado anterior; atualizacao grafica sera tarefa separada.

## Uso no relatorio tecnico do TCC

Relacionar problema/objetivo, regra aprovada, escolha arquitetural, implementacao,
verificacao e limitacao. Prioridades novas nao devem ser atribuidas ao inicio do
projeto. Justificativa historica desconhecida continua desconhecida. Nao usar
numeros de testes como prova de cobertura total, seguranca ou desempenho em producao.
Indicadores gerenciais precisam de definicoes e evidencias proprias quando entregues.

## Marco estrutural e integração inicial — 2026-11-15

A base de configurações/coletas e atendimentos está implementada em sete tabelas
novas, com migrations versionadas e verificações em PostgreSQL dedicado. A
integração inicial lê configuração confirmada/histórico e restringe a edição
administrativa dos gabinetes com versão. QA final da entrega: 21 testes focais
(incluídos nos 431 integrais), 23 verificações complementares e smoke sobre
schema Alembic aprovados; revisão independente sem achados acionáveis. Versões
e evidências locais são identificadas por hashes, pois HEAD isolado não inclui
o trabalho local. Aceite registrado pela regra QA/Reviewer definida em15/11.

Esse marco não representa o modelo funcional inteiro: regras/ações de serviço,
novo ciclo operacional de OS/chamado, entrada JSON, aprovação/comparação, fonte
estruturada e seleção de observações ainda pertencem às etapas seguintes.
Cadastro/resumos legados continuam no caminho sem versão até corte coordenado;
banco de trabalho não foi resetado. Diagramas continuam incluindo o previsto.
O fechamento técnico da etapa10 reúne evidências e pendências, sem transformar
essas previsões em funcionalidades entregues ou exigir novo ciclo de testes
somente por mudança de numeração.

Fechamento técnico da etapa10 consolidado em15/11/2026 numa entrega documental,
com pareceres finais favoráveis deQA/Reviewer sobre cobertura e rastreabilidade.
O inventário estático e a diferença para o modelo final foram conferidos; as
pendências funcionais das etapas11–14 continuam explícitas. Não houve reexecução
de testes ou banco apenas para o fechamento. A primeira entrega da etapa11 foi
encaminhada aoDEV para implementar resolução técnica explícita de chamado,
independência frente ao encerramento/cancelamento daOS e proteção do histórico;
a existência desse encaminhamento não significa funcionalidade já entregue.

## Marco posterior: etapa11 e recebimento12.1 — 2026-11-17

11.1 (chamado independente), 11.2 (serviços/classificação) e 11.3 (atendimentos
REGISTRO) receberam aceite no respectivo recorte após pareceres QA/03; registros
privados de versões e correções permanecem nas triagens/checklists locais.
Isso não certifica coleta/OS automática, fonte/evidência ou todos os blocos antigos.

12.1 recebeu aceite em17/11 na versão e9e0de73 dos18arquivos, conjunto195fontes
1f989f88, com QA favorável e revisão estática03 favorável. Três defeitos numéricos
da versão inicial foram corrigidos e revalidados: erro de conversão extrema,
limite consistente no roundtrip e zero decimal compatível com JSONB/hash.
QA concentrou execução dirigida; 03 não repetiu testes nesta rodada, conforme
orientação humana posterior. Pareceres/versão em qa_r121_numeric_20261117/ e
reviewer_r121_numeric_20261117/ sob local/, sem publicação de dados privados.

Entregue: view-alvo validada, recibo/tentativas, reenvio/conflito, consultas e
tratamento condicional de Secure Boot indisponível. Não entregue por esse marco:
cadastro pendente/confirmado12.2, processamento/comparação13, evidência/fonte14
ou conexão real17. JSONs nativos do colega não são automaticamente a view-alvo;
pedidos/limites de produtor continuam registrados. Integração futura agora tem
premissa localTelemetry/SQLite/MQTT, interface ao Inventaris ainda não fechada;
PostgreSQL Inventaris preservado. Nenhum reset de trabalho ou implantação ocorreu.

## Cadastro inicial12.2 aceito — 2026-11-17

12.2 recebeu aceite na versão17arquivos514cdb22/runtime2010dc7c80f após QA
funcional favorável e revisão estática03 final favorável da mesma implementação.
Dois defeitos originais corrigidos: identidadeORM do gabinete com novasFKs
compostas e comprimento de série após normalizaçãoUnicode. Provas originais
desfavoráveis preservadas; aprovação natural e caminhos antes bloqueados foram
de fato executados pelo QA na nova versão. DEV/03 não executaram testes.

Entregues cadastro pendente, base fixa elegível/visível, manuais/fonte inicial,
confirmação/recusa e preservação/associação de esperas. Modelo do gabinete e
consumidores dos resumos foram cortados de forma coordenada; migration tem
preflight de gabinete vazio, sem backfill ou reset automático. Banco de trabalho
não foi alterado. Pareceres privados: qa_r122_fix_20261117/relatorio.md e
reviewer_r122_fix_20261117/relatorio.md sob local/.

Etapa12 concluída somente no recorte JSON/cadastro inicial. Esperas não foram
aplicadas como configurações posteriores; comparação/processamento/OS automática
continuam13, evidência/fonte14 e integração real17. Não é aceite integral de
Bloco12/produção ou fechamento de CR04/R03 restante. Próximo plano depende de
avaliação/autorização humana antes de envioDEV.
