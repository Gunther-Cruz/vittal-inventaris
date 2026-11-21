# Processo de Desenvolvimento - VITTAL Inventaris

## Vigencia e continuidade

Organizacao definida pelo responsavel pelo projeto em 2026-10-22.
Esta data identifica a reorganizacao, nao a data das implementacoes anteriores.
Preservar o trabalho existente, inclusive alteracoes locais, diagramas, decisoes
e evidencias.

Esta referencia define o processo vigente. Instrucoes antigas que atribuiam ao
mesmo chat planejamento e implementacao passam a ser lidas como historicas.
As regras tecnicas de `codex_instrucoes.md` e os documentos de dominio continuam
aplicaveis. Divergencias devem ser investigadas, nao resolvidas silenciosamente
em favor do codigo ou do diagrama.

O [indice documental](README.md) identifica referencias vigentes e historicas.
O [catalogo de decisoes](decisoes-vigentes.md) e a
[matriz de rastreabilidade](estado-e-rastreabilidade.md) sintetizam o contexto;
nao substituem checklists, evidencias nem a confirmacao da versao da tarefa.

## Direcionamento vigente

O responsavel definiu como prioridades: inventario utilizavel para
o Pavilhao 10, historico rastreavel dos equipamentos, dashboards gerenciais uteis,
login Google com conta institucional e continuidade da manutencao e das OSs.
Priorizar inventario nao autoriza excluir OSs nem abandonar entregas anteriores.

Inventario, historico e indicadores ja constavam em `arquitetura.md`. Google
constava como possibilidade futura em `avaliacao-arquitetural.md`; passa agora a
ser objetivo explicito, ainda sujeito a especificacao e implementacao. Nao foi
localizado registro anterior que formalizasse exatamente esta ordem de prioridades.
Nao se atribui retrospectivamente essa decisao a uma data desconhecida.

Em 2026-10-28 o responsavel retirou GLPI da integracao planejada. Continua como
objeto de estudo comparativo para o TCC; o desenho anterior fica preservado em
`decisoes-glpi.md`. Nao remover automaticamente codigo, campos ou migrations.

## Responsabilidades dos chats

| Papel | Responsabilidade | Limite |
| --- | --- | --- |
| 01 - Tech Lead / Arquiteto | Necessidades, regras com o responsavel, arquitetura, dependencias, sequencia, tarefas com aceite, triagem e consolidacao documental | Pode analisar codigo; nao substitui implementacao, revisao independente ou QA |
| 02 - Software Engineer / DEV | Implementar tarefas encaminhadas, conferir estaticamente o diff e entregar fontes/riscos/cenarios sugeridos | Desde 17/11/2026 nao executa testes, probes ou migrations de validacao; nao redefine produto nem aceita sozinho a entrega; Git remoto exige autorizacao |
| 03 - Code Reviewer | Revisar estaticamente codigo, engenharia de software, responsabilidades, persistencia, seguranca e coerencia com arquitetura/decisoes | Desde 17/11/2026 nao executa testes/produto/probes; encaminha ao QA os cenarios que precisem de execucao e considera suas evidencias |
| 04 - QA / Validacao | Planejar/preparar e executar testes e sondagens contra criterios de aceite, produzindo evidencias identificadas | Unico executor de validacao desde 17/11/2026; separar aprovado, falhou, bloqueado e nao executado; leitura de codigo nao comprova funcionamento |
| Auditor de Arquitetura | Comparar implementacao, diagramas e decisoes quando necessario | Encaminhar divergencias ao Tech Lead sem presumir qual fonte esta errada |
| Ajudante Tecnico | Duvidas, comandos, explicacoes e diagnosticos pontuais | Mudancas de arquitetura, regra ou escopo voltam ao Tech Lead |
| Responsavel pelo projeto | Definir objetivos, prioridades, regras, mudancas de escopo e aceite | Escolhe o proximo trabalho com o Tech Lead apos conhecer os resultados |

Os nomes com numeracao identificam papeis. Os chats 01, 02, 03 e 04 existem no
aplicativo; a existencia de um chat nao inicia automaticamente uma tarefa.
Este documento define responsabilidades, mas nao aciona nem contata os chats.

## Fluxo de trabalho e handoff

1. O responsavel e o Tech Lead esclarecem o objetivo, as regras e as dependencias.
2. O Tech Lead prepara tarefa implementavel: contexto, fontes, decisoes aprovadas,
   limites, arquivos/modulos provaveis, criterios observaveis e verificacoes.
3. O DEV confere Git e instrucoes, implementa o escopo autorizado e devolve diff,
   fontes, decisoes locais, riscos/cenarios sugeridos e limitacoes, sem executar
   testes (regra posterior de 17/11/2026). Impedimentos de dominio,
   arquitetura ou escopo voltam ao Tech Lead antes de uma mudanca relevante.
4. Nos pacotes de correcao, o QA testa a entrega do DEV e depois o Reviewer
   revisa o codigo e considera o resultado do QA, sempre identificando a mesma
   versao. Sao evidencias complementares. Ajuste de codigo posterior exige
   revalidacao pertinente antes de manter uma aprovacao anterior.
5. O Tech Lead faz a triagem: defeito a corrigir, melhoria necessaria para o TCC,
   sugestao opcional ou decisao que depende do responsavel.
6. Correcoes viram tarefas para o DEV; Reviewer/QA reavaliam o que foi afetado.
   Pela regra do responsavel de2026-11-15, QA e Reviewer liberando a mesma
   entrega autorizada, sem erros/correcoes obrigatorias pendentes, o TL registra
   o aceite e prossegue sem nova confirmacao humana. Commit e push continuam
   dependendo de pedido expresso.

Cada pacote de correcao percorre Tech Lead -> DEV -> QA -> Code Reviewer ->
Tech Lead/responsavel. O Tech Lead entrega os prompts na conversa para
encaminhamento. Defeitos ou regras indefinidas retornam para triagem e nova tarefa;
o proximo pacote com dependencia comeca depois do aceite do anterior. Sugestao
opcional nao bloqueia por si o pacote, mas sua decisao deve ficar registrada.

Registro historico da sequencia definida pelo responsavel em 2026-10-22: primeiro QA
do Bloco 9; depois revisao independente do codigo existente, inclusive arquivos
nao rastreados. Resultados voltam ao Tech Lead para triagem; correcoes necessarias
vao ao DEV e retornam para verificacao. O aceite final e do responsavel. Essa
sequencia substitui a recomendacao inicial de iniciar pelo Reviewer.

O QA pode concluir sua bateria e aprovar o comportamento observado, mas isso nao
significa encerramento definitivo do bloco antes da revisao/triagem. Falhas
bloqueantes encontradas pelo QA podem gerar correcao antes da revisao geral.
Bloco 10 permanece pendente, com decisoes preservadas, sem inicio automatico.

Em 2026-10-26 ja existem resultados de QA/Reviewer daquela revisao e entregas
DEV do pacote 1. O acompanhamento atual esta na matriz de rastreabilidade;
nao repetir a sequencia inicial como se as avaliacoes nunca tivessem ocorrido.

Todo handoff deve informar branch, commit, estado local, escopo, evidencias e
limites. Como varios chats podem compartilhar a mesma pasta, conferir novamente
o estado antes de atuar; nao descartar trabalho alheio nem assumir que HEAD inclui
arquivos locais. O responsavel encaminha os textos entre chats, salvo autorizacao
expressa para comunicacao por ferramenta.

O Tech Lead prepara e entrega na conversa os prompts completos destinados a QA,
DEV e Code Reviewer, para o responsavel encaminhar. Nao basta indicar o proximo
chat: cada encaminhamento deve trazer objetivo, contexto, limites, criterios e
formato de retorno. Prompts nao devem ser armazenados nos documentos do projeto.

## Acompanhamento unico - decisao consolidada em 2026-11-04

A fila operacional passa a ser exclusivamente os Blocos 0-21 nos dois checklists
locais. Partes da remodelagem e pacotes de correcao permanecem identificadores
de origem/evidencia por criterio, sem ordens independentes de execucao. Esta
regra substitui a leitura da sequencia por pacotes acima como fila paralela;
preservam-se papeis, QA, revisao, aceite e dependencias de integridade/seguranca.

Cada tarefa seleciona IDs B e cenarios F, origem CR/B9/Q/Parte, dependencia,
versao, verificacao e resultado. Cobertura parcial nao encerra pacote completo.
Novas capacidades podem satisfazer criterios antigos (inclusive B10); conferir
por ID antes de planejar trabalho restante. Nenhuma aprovacao nasce da organizacao.

Parte 6 da conversa tecnica e completude antes de codar (B11.04/B21.01-03),
nao substituto da validacao integrada posterior B19. Conexao Firebase B12.12-14
vem apos desenvolvimento/verificacao do processamento JSON. Conferencias de
codigo durante as definicoes antecipam conflitos com OS/permissoes existentes.
Revisao agrupada/aceite dos escopos 1-3 sao R0.02-03; achados dos antigos
pacotes 4-13 entram nos criterios dos blocos consumidores antes de implementa-los.

## Entrega local e redacao por bloco - 2026-11-06

Entrega operacional atual: Docker/PostgreSQL na maquina do responsavel, sem
condicionar demonstracao ao servidor institucional, que permanece futuro.
Janela informada: 11 dias para primeira versao do texto ao orientador, buscando
aplicacao demonstravel. Nao autoriza cortar escopo nem dispensar correcoes dependentes.

Priorizar definicoes B11/B13 e aproveitar implementacao nova nos criterios antigos
efetivamente atendidos. Revisao de completude antecede DEV; verificacao da base
atual e B0.09, distinta da cadeia final B0.06/B19.02. Propostas de troca manual e
descarte de componente permanecem decisao, sem implementacao por esta conciliacao.
Apos modelo aprovado e orientacoes humanas, responsavel criara chat de redacao.
B21.11 inicia escrita com evidencias existentes; B21.06-07 acompanham cada entrega,
sem esperar software final. B21.12 confere demonstracao e primeira versao enviada;
QA funcional, aceite humano e revisao academica continuam estados distintos.

## Ordem de trabalho aprovada - 2026-11-09

Atualizacao de acompanhamento em 2026-11-12: desenho aceito na 6.7;
planejamento 7/8 e conferencia 9 realizados para a primeira fatia, retirada
das datas de compra. A etapa 10 esta em execucao, com essa fatia implementada
e QA aprovado, ainda pendente de revisao 03 e aceite humano. Dependencias
futuras seguem conferidas antes do consumidor; nao presumir todos os defeitos
antigos corrigidos. B11.04-07 integrais continuam abertos. Os paragrafos
seguintes preservam a orientacao anterior ao aceite; a previsao de criar o 05
e fechar B11.03 ja foi cumprida e nao e tarefa atual. Fonte:
local/analise_json_20261109/pacote_aceite_6_7.md e checklists B/F.

A decisao posterior de 2026-11-10 declarou descartaveis os dados atuais do
Inventaris. Etapa 6.1 reuniu a base tecnica; etapa 6.2 propoe registros e
vinculos; o Reviewer emitiu parecer e o responsavel respondeu a cinco
esclarecimentos, incorporados a proposta 6.2 sem aprovar tabelas. O Tech Lead
criara o chat 05 — Especialista em Banco de Dados ao chegar a 6.3, apos
avaliar a 6.2,
conforme autorizacao do responsavel. O reset
autorizado fica para esse momento e somente depois de identificar/verificar
instancia/base/volume do Inventaris, sem atingir Telemetry/outras bases.
Codigo, funcionalidades, migrations versionadas e evidencias permanecem.
Etapa 7 concilia modulos e plano de criacao/recriacao de schema; etapa 10
verifica estrutura nova em banco vazio. QA recomeça fluxos desde Bloco 1,
alem de testar cada fatia e a regressao integrada. Nao ha reset executado
nem schema aprovado por esta atualizacao.

A sequencia operacional vigente e a secao Sequencia unica de execucao de
local/checklist_tcc.md. Os dados do gabinete e os servicos por alvo ja foram
aprovados. O levantamento de impactos no codigo da etapa 3 esta registrado
em local/analise_json_20261109/etapa3_impactos_os.md; B11.04 integral continua
aberto. Etapas 4 e 5 fecharam comparadores obrigatorios, destinos OS/aviso,
OS automatica inicialmente sem tecnico/tipo, vinculo/evidencia principal,
recusa inicial e JSON permanente. O proximo trabalho e B11.03, classes e banco
juntos, com contratos tecnicos e preservacao do codigo/fluxos existentes. Depois seguem
conciliacao dos Blocos 0-9, correcoes dependentes e entregas
de gabinete/servicos/JSON, consulta/telas/descarte, Firebase, Google,
indicadores e validacao Docker. B21 acompanha entregas apos modelo/orientacoes.
Essa ordem detalha e substitui formulacoes anteriores sem criar fila adicional.
Nuances de CPU, software, BIOS/firmware, RAM/discos e OS sao examinadas no
criterio afetado, sem presumir politica unica ou que todos os problemas sejam conhecidos.
Revalidacao ocorre por mudanca; novos casos ficam no criterio afetado. Alteracao
de comportamento/escopo requer responsavel. Nao inverter a ordem silenciosamente.

## Registros e material para o TCC

- `README.md`: entrada e panorama resumido.
- `docs/backlog.md`: andamento macro e caminhos de continuidade.
- Documentos tecnicos e `.puml` em `docs/`: arquitetura e modelagem, incluindo
  conceitos futuros; presenca no diagrama nao prova implementacao.
- `docs/historico/`: copias substituidas/preservadas, com origem e data de captura;
  nao carregar como instrucoes atuais. Evitar duplicar a documentacao vigente.
- `local/progresso_codex.md`: sintese tecnica util a escrita do TCC, com decisoes
  aprovadas e justificativas, implementacoes relevantes, resultados consolidados
  de validacao e limitacoes. Nao e diario de perguntas ou transcricao de conversas.
- `local/checklist_tcc.md`: checklist operacional; `local/checklist_funcional.md`:
  checklist de comportamento. Marcacoes anteriores sao registros historicos,
  nao substituem evidencias da revisao atual.
- `local/refinamentos_futuros.md`: melhorias e pendencias explicitamente adiadas,
  com qualificacao antes de reutilizar orientacoes de blocos antigos. Defeitos
  da revisao e pacotes do trabalho corrente ficam no progresso e nos relatorios
  correspondentes, sem duplicar seu planejamento neste arquivo de refinamentos.
- `local/`: registros tecnicos, relatorios e evidencias locais; permanece ignorado no Git.

A documentacao tecnica registra requisitos, decisoes, implementacao, verificacoes
e pendencias do desenvolvimento. Nao deve narrar intervalos de trabalho nem
alternancias entre ferramentas ou chats. Datas e resultados reais permanecem
preservados; nao inferir execucao continua nem inventar evidencias. Diretrizes de
colaboracao pertencem a este guia; prompts operacionais sao entregues na conversa.

Para cada entrega, relacionar requisito/decisao, implementacao (arquivo/commit),
verificacao (comando, ambiente, resultado) e limite. Separar explicitamente:
decidido, planejado, implementado, verificado e aceito. Um teste relatado em um
registro antigo nao deve aparecer como executado novamente; screenshots ou
scripts existentes, isoladamente, nao comprovam aprovacao integral.

Datas/justificativas historicas desconhecidas devem permanecer desconhecidas.
Preservar os registros locais e avaliar com o responsavel sua copia de seguranca
para a escrita do TCC; nao publicar `local/` nem dados de QA no GitHub.

## Responsabilidade documental e rastreabilidade

Delimitacao do responsavel em 2026-10-27: a obrigacao de fornecer rastreabilidade
continua para todos, mas a edicao da documentacao consolidada e centralizada
no Tech Lead. Isso substitui orientacoes anteriores que mandavam DEV/QA marcar
checklists ou atualizar diretamente progresso, docs e diagramas ao entregar.
Nao desfazer os registros anteriores ou a documentacao do pacote 3 por esta regra.

DEV implementa, testa e produz seu relatorio/evidencias, indicando impactos
documentais e itens de checklist. QA produz seu relatorio/evidencias. Ambos
podem manter scripts e registros proprios da avaliacao, sem editar o conteudo
consolidado do projeto. Comentarios/docstrings do codigo nao sao proibidos.
Tech Lead analisa entrega e retorno QA e atualiza README/docs, diagramas,
progresso, refinamentos e checklists conforme resultado real. Pode registrar
falha, ressalva ou reprovacao; nao e necessario aprovar para documentar.
Reviewer/Auditor apontam divergencias e recomendacoes; edicao por outro papel
exige tarefa documental especifica autorizada, nao permissao generica de codar.

O processo anterior de acompanhar checklists e registrar o desenvolvimento
permanece obrigatorio. A separacao dos chats nao o substitui nem o enfraquece.

1. Antes de atuar, ler as secoes pertinentes de `local/progresso_codex.md`,
   `local/checklist_tcc.md`, `local/checklist_funcional.md` e das fontes tecnicas.
   Identificar quais itens/criterios a tarefa cobre; nao trabalhar so pelo prompt.
2. Tech Lead registra no progresso decisoes especificas aprovadas com valor para explicar
   o projeto no TCC: regra/arquitetura escolhida, justificativa conhecida, impacto
   e eventual substituicao de decisao anterior. Perguntas, explicacoes pontuais,
   alternativas ainda em discussao e cada nova mensagem nao geram entrada automatica.
3. Tech Lead registra entregas, revisoes e validacoes em marcos relevantes, consolidando
   resultado, versao, evidencia e limitacoes. Referenciar relatorios detalhados,
   sem copiar repetidamente seus conteudos. Preservar informacoes tecnicas unicas
   e datas reais; organizar planos correntes em uma unica secao quando necessarios.
4. Tech Lead reavalia os dois checklists: marca somente criterios realmente satisfeitos;
   item de implementacao nao equivale a validacao funcional. Se nao houver mudanca,
   informar isso. Se um resultado anterior for contradito, registrar a evidencia
   e o motivo da revisao, preservando o historico no progresso.
5. Tech Lead registra pendencias adiadas em `local/refinamentos_futuros.md` ou no item ja
   existente, sem duplicar tarefas. Atualizar documento/diagrama pertinente quando
   uma decisao aprovada exigir, dentro da autorizacao da tarefa.

Tech Lead consolida decisoes, triagem, evolucao tecnica e diagramas; DEV relata
implementacao/verificacoes em sua entrega; QA registra resultados e evidencias
proprios; Reviewer/Auditor relatam achados e limites.
O Ajudante Tecnico encaminha conclusoes relevantes ao Tech Lead para consolidacao.
Todos devem citar os itens de checklist impactados em seu retorno.

Atualizar referencias vigentes quando uma decisao aprovada as modificar, com
fonte e substituicao explicitas. Nao duplicar cada dialogo em varios arquivos.
P1 B e a denominacao atual de QA-P1-01; preservar o identificador antigo nos
relatorios originais e manter correspondencia ao citar evidencias.

Quando uma tarefa proibir qualquer edicao, como a revisao independente inicial,
o chat entrega o registro no relatorio e aponta quais documentos/itens precisam
ser atualizados. O Tech Lead consolida esse retorno nos arquivos ao recebe-lo.
Nao violar a restricao de leitura para cumprir a regra documental, nem deixar a
consolidacao sem responsavel. `local/` continua fora do Git/GitHub.

## Formato dos retornos

DEV: objetivo atendido, arquivos alterados, criterios atendidos, testes executados
e resultados, limitacoes e decisoes locais. Sem testes: identificar o que nao foi
executado, a razao e como validar. Nao afirmar aceite em nome do responsavel.

Reviewer: achado identificado, categoria (defeito, melhoria necessaria, sugestao
opcional), prioridade justificada, arquivo/linha, cenario, evidencia, impacto e
recomendacao. Hipoteses e itens nao revisados devem ficar separados dos achados.

QA: criterio, pre-condicoes/dados, ambiente e revisao, passos/comandos, esperado,
observado, evidencia e resultado (aprovado/falhou/bloqueado/nao executado).

Tech Lead: triagem fundamentada dos retornos, impacto no produto/TCC, tarefa
proposta e decisoes que precisam do responsavel, sem converter recomendacao em
implementacao automaticamente.

## Regra vigente de aceite de entregas — 2026-11-15

O responsável determinou que não é necessária uma confirmação humana a cada
entrega do escopo autorizado. QA e Code Reviewer concluindo seus pareceres
favoráveis na mesma versão, sem erros ou correções obrigatórias pendentes,
o Tech Lead consolida as evidências, registra o aceite e segue a ordem aprovada.

Erros retornam ao DEV, com revalidação proporcional. Relatório parcial, teste
DEV verde ou revisão somente do plano não satisfazem os dois pareceres finais.
Sugestão opcional sem defeito demonstrado mantém o tratamento já previsto na
triagem; não se transforma por si em bloqueio. Implementação, execução de testes,
revisão independente e aceite continuam estados distintos e rastreáveis.

Esta regra substitui a exigência anterior de solicitar aceite humano novamente
após liberação técnica do mesmo escopo. Decisões novas de comportamento, regras,
prioridades ou ampliação de escopo continuam com o responsável. A política não
amplia autorização de comunicação, commit/push, publicação ou operações de banco.

## Seleção proporcional de testes — 2026-11-15

Após pedido do responsável para revisar o custo das validações, a auditoria QA
identificou custo relevante de reconstrução do schema nas fixtures e sobreposição
de varreduras completas DEV/QA. Não demonstrou testes de negócio dispensáveis.
O Tech Lead adota seleção por diff e risco: durante desenvolvimento, executar
focais e regressões afetadas; suíte integral final quando houver impacto amplo
em modelos, fixtures, contratos compartilhados ou integração. QA executa seus
próprios casos e regressão dirigida, sem segunda integral automática só para
repetir a lista do DEV. Independência não se reduz a ler o relatório do DEV.

Ampliar a seleção, inclusive para integral, por alteração global de sessão,
segurança ou fixture, indício transversal ou validação integrada justificada.
Toda seleção identifica versão, comandos, critérios cobertos e limites. Falha
requer captura e diagnóstico focal com hipótese explícita; repetição verde não
estabelece causa nem correção. Não repetir integral por rotina até ficar verde.

Migration/model/enum/constraint/transição alterados exigem prova Alembic real
em PostgreSQL dedicado, com ciclo e negativos pertinentes. Sem alteração de DDL,
smoke dos consumidores no schema migrado pode bastar, sem repetir todos os ciclos
históricos. Mudanças em travas, escritores ou transações exigem disputas afetadas.
Preservar CSRF, permissões, asserts, isolamento e commits/leitores independentes.
Otimização de fixtures/runner é tarefa separada, não autorização para desabilitar
testes, trocar PostgreSQL por SQLite ou usar rollback externo universal.

Aplicação inicial: 11.2 mantém uma integral final DEV pelo impacto estrutural;
QA seleciona critérios novos e regressões relacionadas na versão entregue.
Evidência privada da auditoria: local/qa_custo_testes_20261115/relatorio.md.

## Execução de testes concentrada no QA — 2026-11-17

O responsável alterou a divisão após avaliar o custo de validações repetidas:
DEV implementa, Code Reviewer revisa estaticamente engenharia e arquitetura,
QA prepara/executa testes e sondagens. Esta decisão substitui a parte da regra
de 15/11 que ainda previa suíte final DEV ou probes independentes do Reviewer.
Os critérios de seleção por diff/risco, limites e rastreabilidade permanecem.

DEV e Reviewer podem conferir arquivos, diff, hashes e código estaticamente;
não executam aplicação, scripts de reprodução, HTTP, banco/migrations de teste
ou suítes para validar comportamento. Reviewer encaminha ao QA o cenário,
invariante e resultado esperado quando precisar de prova executada; distingue
risco identificado por leitura de defeito reproduzido pelo QA. Tech Lead consolida
e orienta arquitetura; revisão independente pode avaliar sua coerência sem
transferir ao Reviewer a definição de regras novas.

QA aproveita resultados próprios já concluídos na mesma versão e executa o que
for necessário para o diff/riscos restantes. Não repetir toda suíte ou rodadas
antigas por retomada; alteração posterior exige seleção pertinente. Um teste
positivo vale para versão/cenário/ambiente identificado, não garante ausência
de defeito futuro. Não apagar/desabilitar testes nem relaxar controles para
reduzir custo. Scripts/baterias anteriores preservados como evidência histórica.

Após interrupção, conferir o que realmente foi entregue, fonte executada e
recursos próprios antes de retomar. A 12.1 corrigida já estava entregue pelo DEV;
QA/03 retomam somente validação/revisão pendentes. Aceite continua exigindo
QA e Reviewer favoráveis na mesma versão, não execução duplicada entre papéis.
