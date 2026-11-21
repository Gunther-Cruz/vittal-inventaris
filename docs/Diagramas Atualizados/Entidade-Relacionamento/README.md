# Entidade-Relacionamento - revisao de 2026-10-28

DER de apresentacao: 12 entidades, 131 campos e 27 relacionamentos. A base
implementada tem 11 tabelas, 118 colunas e 24 FKs; DESCARTE_ATIVO acrescenta
a previsao aprovada de nove campos e tres relacionamentos do modelo anterior.
Quatro campos previstos de CHAMADO (titulo, prioridade, urgencia e
observacao_encerramento) foram reintegrados ao geral e ao detalhe na revisao
das classes: falta de implementacao nao cancela o desenho pretendido. A figura
representa o projeto previsto, nao um espelho exclusivo do banco. Esses campos
e a tabela de descarte ainda nao foram implementados; a inspecao fisica abaixo
permanece referente apenas as 11 tabelas e 118 colunas existentes.
Fontes em fontes/; PNGs e SVGs em imagens/. Visual mantido: tabelas, campos,
PK/FK, nulabilidade, unicidade e cardinalidades, sem notas ou cores de planejamento.

## Imagens para a apresentacao

| Recorte | Fonte | Exportacoes |
| --- | --- | --- |
| DER completo | [PUML](fontes/DER_VITTAL_Inventaris.puml) | [PNG](imagens/DER_VITTAL_Inventaris.png) / [SVG](imagens/DER_VITTAL_Inventaris.svg) |
| Gabinete | [PUML](fontes/DER_Gabinete.puml) | [PNG](imagens/DER_Gabinete.png) / [SVG](imagens/DER_Gabinete.svg) |
| Chamado e historico | [PUML](fontes/DER_Chamado.puml) | [PNG](imagens/DER_Chamado.png) / [SVG](imagens/DER_Chamado.svg) |
| Laboratorio e estacao juntos | [PUML](fontes/DER_Laboratorio_Estacao.puml) | [PNG](imagens/DER_Laboratorio_Estacao.png) / [SVG](imagens/DER_Laboratorio_Estacao.svg) |

Os detalhes reproduzem as mesmas definicoes de tabela do geral; exibem somente
as relacoes cujas duas tabelas estao presentes no recorte. Gabinete e close-up
da tabela completa, nao gabinete simplificado. OS permanece no geral e no
sistema; apenas deixou de ter slide de detalhe. Sua retirada do produto nao foi
decidida. Preferir SVG para ampliar; o geral e panoramico, nao para ler todos
os campos na projecao. Escala final no PPTX ainda nao verificada.

## Fontes e limites

Conferidos os models de app/domain/models/, migrations/versions/ e metadados do
PostgreSQL local no container vittal_inventaris_postgres. A consulta usou
BEGIN READ ONLY, catalogos de schema e ROLLBACK, sem ler registros de usuarios
ou ativos, executar DDL/DML ou aplicar migrations. A tentativa inicial de
listar containers teve acesso negado no sandbox; consulta autorizada subsequente
permitiu a inspecao. A conexao configurada da aplicacao nao foi validada por
esse acesso ao container.

Banco observado: c1d2e3f4a5b6. Head Alembic disponivel no working tree:
d2e3f4a5b6c7 (migration ainda nao rastreada no Git nesta revisao). As 118 colunas
coincidem em nomes, tipos, nulabilidade, limites de texto e precisao numerica;
as 24 FKs coincidem. O banco local ainda NAO possui os quatro indices parciais
de alocacao declarados nos models/migration posterior. Nao se declara o banco
atualizado. Nenhuma migration foi aplicada para produzir os diagramas.

A estrutura de colunas e relacoes e igual nessas duas revisoes; a ultima
acrescenta indices e diagnosticos. Os indices parciais nao aparecem como
UNIQUE global nas colunas: cada ativo/estacao so e unico onde data_fim IS NULL,
e o historico encerrado pode repetir esses valores. O par
(id_laboratorio, codigo_estacao) e a unicidade composta UQ1; seus campos
nao sao unicos individualmente. UNIQUE nos demais campos inclui indices unicos
equivalentes, nao apenas constraints com nome. TIMESTAMPTZ abrevia
TIMESTAMP WITH TIME ZONE; enums atuais sao persistidos como VARCHAR.

Nas 11 tabelas implementadas, cardinalidades refletem FK/nullable/unique fisicos, nao substituem validacoes
dos services. Por exemplo, id_laboratorio de chamado e nullable no schema,
ainda que fluxos publicos exijam contexto; nao criar NOT NULL documental ficticio.
A escolha de escopo/alvo nao foi transformada em CHECK inexistente. Este DER
nao prova ausencia dos defeitos ja identificados de contexto ou ciclo OS/chamado.

## Diferencas relevantes da versao anterior

- Usuario usa id, created_at e updated_at, como no schema, nao os nomes antigos.
- Gabinete preserva os 20 campos efetivos, incluindo os herdados do ITAssetMixin.
  Nao ha tabela ativo_ti; monitor permanece separado.
- Chamado usa protocolo, escopo, status, solicitante e quatro referencias de
  contexto. Titulo, prioridade, urgencia e observacao_encerramento continuam
  previstos no projeto e aparecem na imagem; nao ha classificacao de problema
  no chamado. Somente a ausencia de implementacao havia motivado sua retirada,
  corrigida nesta conciliacao com o escopo a entregar.
- Historico de chamado usa tipo_evento, descricao e id_usuario_criador.
- Tipo de problema usa codigo INT, nome e escopo, com timestamps.
- OS inclui id_estacao e classificacao por id_tipo_problema; chamado pode
  originar varias OSs, sem obrigar que uma OS tenha chamado.
- GLPI nao consta do schema nem da solucao vigente. Por decisao do responsavel
  apos a comparacao independente, DESCARTE_ATIVO voltou ao geral com os nove
  campos e tres relacoes do desenho anterior, sem criar tabela/model/migration.
  Os vinculos USUARIO-CHAMADO recebem os rotulos criador e responsavel.
- UPGRADE_GABINETE fica fora desta imagem, mas sua implementacao continua
  pendente no checklist e nos refinamentos. Registro granular de manutencao
  tambem nao foi implementado. A figura nao e mais exclusivamente fisica:
  combina a base atual com descarte e os campos futuros de chamado. O conceito
  de registro individual de manutencao continua no projeto de classes; campos
  ainda indefinidos nao foram inventados para criar tabela completa neste DER.

[Acervo anterior](../../historico/diagramas-anteriores-2026-10-28/README.md)
intacto e com hashes conferidos. O arquivo DER_VITTAL_Inventaris.puml da raiz
de docs tornou-se um redirecionamento PlantUML para a nova fonte unica,
preservando referencias antigas sem manter dois modelos ativos.
Evidencia tecnica local: local/analise_apresentacao_20261028/der-conferencia.json.
Esse arquivo ignorado pelo Git contem metadados, nao senhas ou dados de pessoas.

## Reproducao

Executar na raiz do repositorio; ajustar o JAR se a extensao estiver em outra versao:

~~~powershell
$jar = 'C:/Users/gunth/.vscode/extensions/jebbs.plantuml-2.18.1/plantuml.jar'
$fontes = 'docs/Diagramas Atualizados/Entidade-Relacionamento/fontes'
java -jar $jar -charset UTF-8 -checkonly $fontes
java -jar $jar -charset UTF-8 -tpng -o '../imagens' $fontes
java -jar $jar -charset UTF-8 -tsvg -o '../imagens' $fontes
~~~

Validacao documental: sintaxe, exportacoes, igualdade dos campos nos recortes,
comparacao de metadados e inspecao visual. Nao houve suite funcional, alteracao
de codigo, escrita no banco, edicao de PPTX, commit ou push. Revisao independente
da alteracao de descarte/rotulos permanece pendente; a revisao anterior conferiu
a base de 11 tabelas e apontou a finalidade da figura e os papeis dos vinculos.
Nao equivale a aceite do sistema.
