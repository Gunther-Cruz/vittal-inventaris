# Figuras do desenho aceito 6.7 — versão 2026-11-13

Pacote gráfico do 00, solicitado pelo responsável no chat 06 para o capítulo 3.
Representa o **modelo de destino aceito**, com decisões posteriores de separação
de OSs por serviço. Conferência documental e visual realizada pelo 00;
**revisão técnica independente das novas figuras pendente**. Não é aceite da
implementação nem inspeção de um banco instalado. Textos e justificativas do TCC
continuam com o 06. As figuras de outubro permanecem nos caminhos anteriores.

## Imagens e fontes

Cada figura possui fonte editável `.puml` em `fontes/` e exportações `.svg` e
`.png` em `imagens/`. Preferir SVG para consulta/ampliação; para o LaTeX, PNG.
Usar o geral como mapa/consulta e os recortes no corpo do capítulo. Não reduzir
o inventário completo de 251 atributos a uma única página de texto: o detalhe
perde legibilidade nessa escala. Conferir a escala na composição final do TCC.

| Figura | Fonte | PNG | SVG |
| --- | --- | --- | --- |
| DER geral: 18 tabelas | [PUML](fontes/DER_01_Geral.puml) | [PNG](imagens/DER_01_Geral.png) | [SVG](imagens/DER_01_Geral.svg) |
| Recepção, cadastro e decisão | [PUML](fontes/DER_02_Cadastro_Coletas.puml) | [PNG](imagens/DER_02_Cadastro_Coletas.png) | [SVG](imagens/DER_02_Cadastro_Coletas.svg) |
| Gabinete e configuração | [PUML](fontes/DER_03_Gabinete_Configuracao.puml) | [PNG](imagens/DER_03_Gabinete_Configuracao.png) | [SVG](imagens/DER_03_Gabinete_Configuracao.svg) |
| Serviços e atendimentos | [PUML](fontes/DER_04_OS_Atendimentos.puml) | [PNG](imagens/DER_04_OS_Atendimentos.png) | [SVG](imagens/DER_04_OS_Atendimentos.svg) |
| Evidências | [PUML](fontes/DER_05_Evidencias.puml) | [PNG](imagens/DER_05_Evidencias.png) | [SVG](imagens/DER_05_Evidencias.svg) |
| Chamados e eventos | [PUML](fontes/DER_06_Chamados.puml) | [PNG](imagens/DER_06_Chamados.png) | [SVG](imagens/DER_06_Chamados.svg) |
| Localização e alocação | [PUML](fontes/DER_07_Localizacao.puml) | [PNG](imagens/DER_07_Localizacao.png) | [SVG](imagens/DER_07_Localizacao.svg) |
| Contexto e FKs compostas | [PUML](fontes/DER_08_Integridade_Composta.puml) | [PNG](imagens/DER_08_Integridade_Composta.png) | [SVG](imagens/DER_08_Integridade_Composta.svg) |
| Classes de domínio: atributos de destino | [PUML](fontes/Classes_01_Dominio_Completo.puml) | [PNG](imagens/Classes_01_Dominio_Completo.png) | [SVG](imagens/Classes_01_Dominio_Completo.svg) |
| Classes, operações e mixin | [PUML](fontes/Classes_02_Operacoes.puml) | [PNG](imagens/Classes_02_Operacoes.png) | [SVG](imagens/Classes_02_Operacoes.svg) |
| Casos de uso: público | [PUML](fontes/UC_01_Publico.puml) | [PNG](imagens/UC_01_Publico.png) | [SVG](imagens/UC_01_Publico.svg) |
| Casos de uso: professor | [PUML](fontes/UC_02_Professor.puml) | [PNG](imagens/UC_02_Professor.png) | [SVG](imagens/UC_02_Professor.svg) |
| Casos de uso: coordenador | [PUML](fontes/UC_03_Coordenador.puml) | [PNG](imagens/UC_03_Coordenador.png) | [SVG](imagens/UC_03_Coordenador.svg) |
| Casos de uso: técnico/operação | [PUML](fontes/UC_04_Tecnico_Operacao.puml) | [PNG](imagens/UC_04_Tecnico_Operacao.png) | [SVG](imagens/UC_04_Tecnico_Operacao.svg) |
| Casos de uso: técnico/coleta | [PUML](fontes/UC_05_Tecnico_Coleta.puml) | [PNG](imagens/UC_05_Tecnico_Coleta.png) | [SVG](imagens/UC_05_Tecnico_Coleta.svg) |
| Cadastro por coleta | [PUML](fontes/Fluxo_01_Cadastro.puml) | [PNG](imagens/Fluxo_01_Cadastro.png) | [SVG](imagens/Fluxo_01_Cadastro.svg) |
| Revisão da configuração | [PUML](fontes/Fluxo_02_Revisao.puml) | [PNG](imagens/Fluxo_02_Revisao.png) | [SVG](imagens/Fluxo_02_Revisao.svg) |
| Associação e conclusão de OS | [PUML](fontes/Fluxo_03_Associacao_OS.puml) | [PNG](imagens/Fluxo_03_Associacao_OS.png) | [SVG](imagens/Fluxo_03_Associacao_OS.svg) |

## Como interpretar

- DER/classes: cinza indica estrutura existente a adaptar; azul, ORM parcial
  já presente com fluxo futuro; laranja, tabela ainda prevista; branco, estrutura
  existente reaproveitada. Existência no código não comprova migration aplicada,
  funcionamento de services ou aceite de QA.
- O geral agrupa os papéis de FK por par de tabelas para permitir consulta do
  conjunto. Os recortes mostram os papéis separadamente, com cardinalidades por
  FK, nulabilidade e atributos de destino. As FKs para tabelas externas ao
  recorte permanecem identificadas nas colunas; consultar o geral e a matriz.
- [Matriz de relações](matriz_relacoes.tsv): 70 papéis de FK documentados por
  coluna. Tuplas compostas de integridade são adicionais à apresentação por
  coluna; o recorte 08 mostra as principais de contexto e conclusão. O catálogo
  físico R2 continua sendo fonte das demais tuplas/índices/CHECKs.
- `?` significa coluna SQL anulável, não campo livre em qualquer fase. Os
  CHECKs condicionais e a validação no serviço continuam necessários. Uma FK
  não demonstra por si aprovação, compatibilidade, identidade física de peça
  ou data posterior à intervenção. IDs internos de JSONB não têm FK declarativa.
- ITAssetMixin aparece somente como abstração de código. Seus atributos são
  materializados em gabinete/monitor; não há tabela `ativo_ti` ou estoque de peças.
- OSs de peças podem agrupar CPU/RAM/discos/placa. SO e BIOS/firmware possuem
  serviços/OSs próprios, e fonte permanece própria. Aprovação controlada da
  coleta é integral; cada OS finaliza separadamente. Principal de acompanhamento
  é diferente da evidência específica usada na conclusão.
- Ator técnico não se confunde com coordenador; indicadores exigem permissão
  adicional para técnico/professor. Autocadastro de professor não foi desenhado
  como aprovado. Aluno/visitante não é usuário persistido.

## Versão, fontes e qualificações para o texto

Base aceita em 12/11/2026: pacote_aceite_6_7.md; desenho físico 6.3 e dicionário;
classes/operações 6.4; matriz 6.5 de atributos/JSONB; percurso/roteiro 6.6;
matriz de serviços; revisão dos atributos das demais tabelas; decisões vigentes.
Todos esses arquivos estão sob `local/analise_json_20261109/`, exceto a revisão
das demais tabelas em `local/` e o catálogo em `docs/`. [Manifesto](manifesto.json)
fixa caminhos e SHA-256 dos insumos efetivamente lidos, incluindo models/guards.

Qualificações encontradas, sem resolver por alteração de regra:

1. Os diagramas de outubro contêm data de compra, resumos antigos e previsões
   de descarte/campos de chamado. São históricos para esta remodelagem. Os 18
   objetos aqui são o recorte aceito 6.7; descarte e outros requisitos que têm
   decisão própria no backlog não são cancelados pela ausência nesta figura.
2. A matriz atual contém 251 atributos/13 retiradas. Há rodapés históricos no
   desenho físico citando 252/12, anteriores à retirada da data do monitor.
   Usado o conteúdo atual da matriz e a decisão posterior, sem somar snapshots.
3. As quatro classes de coleta/configuração já estão no código da 10.3/10.4;
   na consolidação técnica consultada em 13/11 as provas Alembic constavam
   pendentes. Seus fluxos/services novos continuam previstos; não descrevê-los
   como operacionais por haver modelos ORM. O estado pode avançar após esta versão.
4. Sete novas tabelas do desenho aceito não significam sete já implementadas.
   Atendimento, evidência e histórico de classificação permanecem previstos na
   leitura usada. Fonte obrigatória e retirada dos resumos técnicos ainda têm
   condições de corte/transição no plano 10.2.
5. O catálogo definitivo de pares/escopos dos tipos, B13.01, e a conciliação
   semântica dos atributos, B11.01-02, permanecem abertos. As figuras não criam
   valores de domínio para preencher essas lacunas.
6. O fluxo atual de chamado/OS ainda tem efeitos automáticos antigos no código.
   A resolução independente foi desenhada como destino aprovado. Guard de
   atividade não é uniforme em todas as funções existentes; os novos atos
   exigem técnico ativo. Casos de uso representam capacidades e requisitos,
   sem certificar que as falhas antigas foram corrigidas.

Verificações deste pacote: geração a partir das 18 tabelas/251 atributos,
alvos das 70 FKs por coluna existentes no dicionário, sintaxe PlantUML,
renderização PNG/SVG e inspeção gráfica. Sem execução de banco/testes funcionais.
Não conclui B11.04/B21.01-02 ou concede aprovação técnica independente.

Reprodução: script em `local/diagramas_6_7_20261113/gerar_figuras.py` e PlantUML
da instalação existente do VS Code. Imagens e fontes anteriores não alteradas.
