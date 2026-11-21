# Casos de Uso - revisao de 2026-10-28

Escopo: visao geral e quatro recortes por ator, mantendo a sequencia dos slides
6 a 10. Diagramas em portugues; aliases PlantUML nao sao contratos da aplicacao.
Fontes em fontes/; exportacoes PNG e SVG em imagens/. Preferir SVG quando o
editor da apresentacao aceitar, pois permite ampliar sem perda.

## Arquivos para os slides

| Slide | Diagrama | Fonte | Imagem |
| --- | --- | --- | --- |
| 6 | Geral | [PUML](fontes/Caso_Uso_VITTAL_Inventaris_GERAL.puml) | [PNG](imagens/Caso_Uso_VITTAL_Inventaris_GERAL.png) / [SVG](imagens/Caso_Uso_VITTAL_Inventaris_GERAL.svg) |
| 7 | Aluno / visitante | [PUML](fontes/Caso_Uso_VITTAL_Inventaris_ALUNO.puml) | [PNG](imagens/Caso_Uso_VITTAL_Inventaris_ALUNO.png) / [SVG](imagens/Caso_Uso_VITTAL_Inventaris_ALUNO.svg) |
| 8 | Professor | [PUML](fontes/Caso_Uso_VITTAL_Inventaris_PROFESSOR.puml) | [PNG](imagens/Caso_Uso_VITTAL_Inventaris_PROFESSOR.png) / [SVG](imagens/Caso_Uso_VITTAL_Inventaris_PROFESSOR.svg) |
| 9 | Tecnico | [PUML](fontes/Caso_Uso_VITTAL_Inventaris_TECNICO.puml) | [PNG](imagens/Caso_Uso_VITTAL_Inventaris_TECNICO.png) / [SVG](imagens/Caso_Uso_VITTAL_Inventaris_TECNICO.svg) |
| 10 | Coordenador | [PUML](fontes/Caso_Uso_VITTAL_Inventaris_COORDENADOR.puml) | [PNG](imagens/Caso_Uso_VITTAL_Inventaris_COORDENADOR.png) / [SVG](imagens/Caso_Uso_VITTAL_Inventaris_COORDENADOR.svg) |

## Leitura e limites

Os diagramas apresentam objetivos funcionais em nivel sintetico para exposicao
oral, nao um caso por endpoint. Por escolha do responsavel, nao ha cores de
planejamento, estereotipos de estado, notas laterais, enums ou legendas nas
imagens. Isso nao significa que todas as funcionalidades estejam implementadas.
O estado de entrega permanece no catalogo de decisoes, na matriz de
rastreabilidade e no cronograma da apresentacao, a ser atualizado separadamente.

Cadastrar-se corresponde a solicitar a propria conta de professor, nao a
gerenciar terceiros. Autocadastro, login Google, historicos ampliados e
indicadores ainda nao estao implementados. A sessao atual usa email/senha;
a tela de dashboard existente apenas valida acesso. Professor e tecnico
dependem de permissao adicional de dashboard; coordenador acessa por perfil.
Nao se decidiu entre aprovacao e liberacao automatica do autocadastro.

Os quatro atores aparecem sem heranca entre si. As associacoes visiveis
destacam as responsabilidades de cada perfil; funcoes publicas tambem podem
ser usadas pelos demais atores, sem repetir todas as linhas nos recortes.
Associacoes nao representam sequencia temporal. Nao se usam include/extend
para representar navegacao ou generalizacao para conceder operacoes tecnicas.

Gerenciar cadastro de estacoes significa administrar posicoes fisicas; nao
movimentar computadores. Gerenciar inventario, exclusivo do tecnico, agrupa
consulta, cadastro, edicao cadastral, vinculo/desvinculo e historico de alocacoes.
Coordenador consulta inventario e OS, sem movimentar ativos ou executar OS.
Gerenciar ordens de servico abrange criacao, conducao, finalizacao e cancelamento;
nao comprova manutencao granular por equipamento ou OS multiativo implementados.
Acompanhar chamados preserva a diferenca de acesso: professor acompanha seus
contextos previstos, sem fila tecnica; coordenador consulta a fila e possui a
excecao administrativa de status documentada na politica, sem assumir chamado.

## Rastreabilidade das correcoes

| Assunto | Referencia conferida | Representacao |
| --- | --- | --- |
| Acesso publico | app/controllers/public_controller.py, public_ticket_controller.py e templates/public/workstations.html | Consulta de contexto ativo, abertura nos quatro escopos e protocolo; aluno nao persistido |
| Sessao | app/controllers/auth_controller.py, services/auth_service.py | Fazer login sintetiza o acesso; logout existe, mas nao e elipse separada; Google nao e implementado |
| Usuarios | app/controllers/usuario_controller.py, services/usuario_service.py e security/permissions.py | Coordenador gerencia contas/perfis/status e permissao dashboard; primeiro coordenador por CLI |
| Autocadastro | Decisao do responsavel em 2026-10-28; local/refinamentos_futuros.md | Cadastrar-se consta do escopo funcional, sem rotulo visual; implementacao, verificacao institucional e modo de aprovacao pendentes |
| Estrutura fisica | laboratory_controller.py, workstation_controller.py e permissions.py | Professor consulta; tecnico/coordenador gerenciam |
| Ativos e alocacoes | computer_case_controller.py, monitor_controller.py, asset_allocation_controller.py e InventoryService | Tecnico cadastra/edita/movimenta; coordenador consulta; status nao e edicao livre |
| Tipos de problema | problem_type_controller.py e permissions.py | Tecnico/coordenador gerenciam; nao integra formulario publico do chamado |
| Chamados | ticket_controller.py, TicketService e permissions.py | Tecnico assume; coordenador altera status por excecao; professor sem fila interna |
| OS | service_order_controller.py e ServiceOrderService | Tecnico cria/executa; coordenador consulta; alvo inclui estacao |
| Dashboard | dashboard_controller.py, template dashboard/index.html e permissions.py | Tela atual com permissao adicional para professor/tecnico e acesso por perfil para coordenador |
| Historicos ampliados e intervencoes | decisoes-vigentes.md e estado-e-rastreabilidade.md | Planejados; nao confundir com historico de alocacao ou descricao textual da OS |

GLPI nao integra esta visao: retirada da integracao aprovada em 2026-10-28.
O estudo como tecnologia semelhante permanece separado.

## Validacao e reproducao

PlantUML 1.2024.3 da extensao local jebbs.plantuml-2.18.1; Java 21.
Sem servico externo de renderizacao. Executar na raiz do repositorio, ajustando
o caminho do JAR ao ambiente:

~~~powershell
$jar = 'C:/Users/gunth/.vscode/extensions/jebbs.plantuml-2.18.1/plantuml.jar'
$fontes = 'docs/Diagramas Atualizados/Casos de Uso/fontes'
java -jar $jar -charset UTF-8 -checkonly $fontes
java -jar $jar -charset UTF-8 -tpng -o '../imagens' $fontes
java -jar $jar -charset UTF-8 -tsvg -o '../imagens' $fontes
~~~

Sintaxe, renderizacao e inspecao visual nao substituem QA funcional.
Nao houve execucao da suite, escrita em banco, alteracao de codigo ou de PPTX.
Revisao independente pelo Code Reviewer e aceite do responsavel pendentes.

Resultados da versao sintetica: cinco fontes passaram no checkonly; cinco PNGs
e cinco SVGs substituidos e os cinco PNGs inspecionados. Acervo preservado e
links locais conferidos novamente. git diff --check sem erros de whitespace.
A visao geral e panoramica; para explicar detalhes na projecao usar os recortes
por ator e SVG. A insercao e o tamanho final no slide ainda serao conferidos.
