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

GLPI permanece opcional/em avaliacao, conforme o historico local dos ativos.
Se adotado, continua auxiliar, isolado em `app/integrations/`, com PostgreSQL
como fonte de verdade e persistencia local antes de sincronizacao.

## Responsabilidades dos chats

| Papel | Responsabilidade | Limite |
| --- | --- | --- |
| 01 - Tech Lead / Arquiteto | Necessidades, regras com o responsavel, arquitetura, dependencias, sequencia, tarefas com aceite, triagem e consolidacao documental | Pode analisar codigo; nao substitui implementacao, revisao independente ou QA |
| 02 - Software Engineer / DEV | Implementar tarefas encaminhadas, manter convencoes, verificar, testar quando necessario e relatar resultados/limitacoes | Chat criado, ainda nao acionado para o pacote 1; nao redefine produto nem aprova sozinho sua entrega; commit somente quando solicitado, envio ao GitHub somente se tambem solicitado |
| 03 - Code Reviewer | Revisar independentemente correcao, organizacao, responsabilidades, persistencia, seguranca, testes e regressoes | Na revisao geral do codigo existente, avaliar e recomendar sem modificar codigo; justificar refatoracoes por beneficio e risco |
| 04 - QA / Validacao | Validar comportamento contra criterios de aceite e produzir evidencias | Separar aprovado, falhou, bloqueado e nao executado; leitura de codigo nao comprova funcionamento |
| Auditor de Arquitetura | Comparar implementacao, diagramas e decisoes quando necessario | Encaminhar divergencias ao Tech Lead sem presumir qual fonte esta errada |
| Ajudante Tecnico | Duvidas, comandos, explicacoes e diagnosticos pontuais | Mudancas de arquitetura, regra ou escopo voltam ao Tech Lead |
| Responsavel pelo projeto | Definir objetivos, prioridades, regras, mudancas de escopo e aceite | Escolhe o proximo trabalho com o Tech Lead apos conhecer os resultados |

Os nomes com numeracao identificam papeis. Os chats 01, 02, 03 e 04 existem no
aplicativo; a existencia do chat 02 nao significa que o pacote 1 tenha comecado.
Este documento define responsabilidades, mas nao aciona nem contata os chats.

## Fluxo de trabalho e handoff

1. O responsavel e o Tech Lead esclarecem o objetivo, as regras e as dependencias.
2. O Tech Lead prepara tarefa implementavel: contexto, fontes, decisoes aprovadas,
   limites, arquivos/modulos provaveis, criterios observaveis e verificacoes.
3. O DEV confere Git e instrucoes, implementa o escopo autorizado e devolve diff,
   testes/comandos/resultados, decisoes locais e limitacoes. Impedimentos de dominio,
   arquitetura ou escopo voltam ao Tech Lead antes de uma mudanca relevante.
4. Nos pacotes de correcao, o QA testa a entrega do DEV e depois o Reviewer
   revisa o codigo e considera o resultado do QA, sempre identificando a mesma
   versao. Sao evidencias complementares. Ajuste de codigo posterior exige
   revalidacao pertinente antes de manter uma aprovacao anterior.
5. O Tech Lead faz a triagem: defeito a corrigir, melhoria necessaria para o TCC,
   sugestao opcional ou decisao que depende do responsavel.
6. Correcoes viram tarefas para o DEV; Reviewer/QA reavaliam o que foi afetado.
   O responsavel decide o aceite. Commit e push dependem de pedido expresso.

Cada pacote de correcao percorre Tech Lead -> DEV -> QA -> Code Reviewer ->
Tech Lead/responsavel. O Tech Lead entrega os prompts na conversa para
encaminhamento. Defeitos ou regras indefinidas retornam para triagem e nova tarefa;
o proximo pacote com dependencia comeca depois do aceite do anterior. Sugestao
opcional nao bloqueia por si o pacote, mas sua decisao deve ficar registrada.

Sequencia de validacao definida pelo responsavel em 2026-10-22: primeiro QA
do Bloco 9; depois revisao independente do codigo existente, inclusive arquivos
nao rastreados. Resultados voltam ao Tech Lead para triagem; correcoes necessarias
vao ao DEV e retornam para verificacao. O aceite final e do responsavel. Essa
sequencia substitui a recomendacao inicial de iniciar pelo Reviewer.

O QA pode concluir sua bateria e aprovar o comportamento observado, mas isso nao
significa encerramento definitivo do bloco antes da revisao/triagem. Falhas
bloqueantes encontradas pelo QA podem gerar correcao antes da revisao geral.
Bloco 10 permanece pendente, com decisoes preservadas, sem inicio automatico.

Todo handoff deve informar branch, commit, estado local, escopo, evidencias e
limites. Como varios chats podem compartilhar a mesma pasta, conferir novamente
o estado antes de atuar; nao descartar trabalho alheio nem assumir que HEAD inclui
arquivos locais. O responsavel encaminha os textos entre chats, salvo autorizacao
expressa para comunicacao por ferramenta.

O Tech Lead prepara e entrega na conversa os prompts completos destinados a QA,
DEV e Code Reviewer, para o responsavel encaminhar. Nao basta indicar o proximo
chat: cada encaminhamento deve trazer objetivo, contexto, limites, criterios e
formato de retorno. Prompts nao devem ser armazenados nos documentos do projeto.

## Registros e material para o TCC

- `README.md`: entrada e panorama resumido.
- `docs/backlog.md`: andamento macro e caminhos de continuidade.
- Documentos tecnicos e `.puml` em `docs/`: arquitetura e modelagem, incluindo
  conceitos futuros; presenca no diagrama nao prova implementacao.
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

## Obrigacao documental de todos os chats

O processo anterior de acompanhar checklists e registrar o desenvolvimento
permanece obrigatorio. A separacao dos chats nao o substitui nem o enfraquece.

1. Antes de atuar, ler as secoes pertinentes de `local/progresso_codex.md`,
   `local/checklist_tcc.md`, `local/checklist_funcional.md` e das fontes tecnicas.
   Identificar quais itens/criterios a tarefa cobre; nao trabalhar so pelo prompt.
2. Registrar no progresso decisoes especificas aprovadas com valor para explicar
   o projeto no TCC: regra/arquitetura escolhida, justificativa conhecida, impacto
   e eventual substituicao de decisao anterior. Perguntas, explicacoes pontuais,
   alternativas ainda em discussao e cada nova mensagem nao geram entrada automatica.
3. Registrar entregas, revisoes e validacoes em marcos relevantes, consolidando
   resultado, versao, evidencia e limitacoes. Referenciar relatorios detalhados,
   sem copiar repetidamente seus conteudos. Preservar informacoes tecnicas unicas
   e datas reais; organizar planos correntes em uma unica secao quando necessarios.
4. Reavaliar os dois checklists: marcar somente criterios realmente satisfeitos;
   item de implementacao nao equivale a validacao funcional. Se nao houver mudanca,
   informar isso. Se um resultado anterior for contradito, registrar a evidencia
   e o motivo da revisao, preservando o historico no progresso.
5. Registrar pendencias adiadas em `local/refinamentos_futuros.md` ou no item ja
   existente, sem duplicar tarefas. Atualizar documento/diagrama pertinente quando
   uma decisao aprovada exigir, dentro da autorizacao da tarefa.

Tech Lead registra decisoes e triagem; DEV registra implementacao/verificacoes;
QA registra resultados e evidencias; Reviewer/Auditor registram achados e limites.
O Ajudante Tecnico encaminha conclusoes relevantes ao Tech Lead para consolidacao.
Todos devem citar os itens de checklist impactados em seu retorno.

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
