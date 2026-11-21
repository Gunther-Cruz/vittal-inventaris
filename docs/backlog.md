# Backlog do VITTAL Inventaris

Este backlog registra o andamento macro do projeto. Ele nao substitui os documentos tecnicos do TCC nem o checklist local de trabalho.

## Acompanhamento em 19/11/2026

A ordem vigente está na seção de fechamento dos checklists locais e nas decisões vigentes. Já foram entregues recortes operacionais das etapas 10–16. Busca/seletores e histórico da etapa 15 receberam QA favorável e aguardam aceite. Depois, há uma primeira validação integrada operacional na etapa 20, triagem de pendências, indicadores da etapa 19 e validação complementar. A demonstração usa JSON e senha local. Integração real com o Telemetry e ativação institucional do Google seguem adiadas.

## Fotografia histórica de 2026-11-12

Desenho aceito pelo responsavel na 6.7, conforme
local/analise_json_20261109/pacote_aceite_6_7.md. Etapas 7/8 prepararam a primeira
entrega, com revisao documental 03/05; a etapa 9 conferiu dependencias dessa
fatia, sem encerrar defeitos gerais dos blocos anteriores. Etapa 10 em execucao:
retirada de data de compra de gabinete/monitor implementada com migration
5534c6651748 e QA independente aprovado; revisao 03 e aceite da fatia pendentes.
O modelo novo completo ainda precisa de implementacao e verificacao.

Contratos de atendimentos/associacao/evidencia estao decididos em
B10.01/B11.03/08/B13.08. B11.01-02 conservam a conciliacao semantica dos campos
e comparacao; B13.01 conserva o catalogo definitivo de servicos/pares/escopos.
B11.04-07 e B0.09 integrais permanecem abertos; evidencia parcial nao os encerra.
OSs agrupam pecas compativeis e separam SO, BIOS/firmware e fonte por servico.
Unica fila: checklists B/F, sem reiniciar planejamento das etapas ja percorridas.

## Historico do caminho - 2026-11-10

A fotografia abaixo antecede o aceite 6.7 e a primeira entrega; termos como
proximo passo e proposta sao historicos, qualificados pelo acompanhamento acima.

Fonte da ordem detalhada: secao Sequencia unica de execucao de
local/checklist_tcc.md. Dados dos dez grupos de atributos e servicos que o
tecnico pode registrar foram aprovados. O levantamento da etapa 3 identificou
impactos em tipos, OS, chamado, permissoes, gabinete e telas, sem implementar.
Na etapa 4, comparadores e destino OS/aviso foram aprovados: diferenca real em
CPU/placa/RAM/discos/BIOS/firmware/SO gera OS automatica conjunta por gabinete;
kernel/boot/Secure Boot/video/audio/rede/USB atualizam historico e notificam.
Na etapa 5, comparadores passaram a obrigatorios/nao nulos; OS automatica pode
nascer sem tecnico/tipo, exigidos validos para finalizar. Correspondencia por
gabinete e componente/servico, evidencia principal por coletado_em, recusa do
cadastro inicial e JSON permanente foram aprovados. Na etapa 6, a base tecnica
6.1 foi reunida e a proposta 6.2 recebeu parecer e cinco esclarecimentos do
responsavel. Eles fecham protecao contra proposta ultrapassada, aplicacao apenas
do conjunto controlado, registros por alvo realmente atendido, evidencia usada
na conclusao da OS e acoes/componentes estruturados por servico. O proximo passo
e detalhar classes e banco na 6.3 e aprovar B11.03, sem presumir tabelas.
Dados atuais do Inventaris sao descartaveis por decisao de 2026-11-10; a etapa
6.3 podera zerar somente a base concreta verificada do Inventaris. Depois,
conciliar modulos/Blocos 0-9 e planejar schema vazio, preparar fatias DEV,
corrigir dependencias e implementar gabinete/servicos/JSON; completar consulta,
telas e descarte, conectar Firebase e entregar Google, indicadores, validacao
e Docker. B21 acompanha apos modelo/orientacoes.

A ordem substitui formulacoes anteriores sem alterar IDs, evidencias ou direitos.
Selecao de comparadores, obrigatoriedade, efeito automatico e regras de vinculo
aprovados; contratos de persistencia e migrations seguem abertos. Codigo,
funcionalidades, migrations versionadas e evidencias historicas permanecem.
QA recomeça pelos fluxos do Bloco 1 e acompanha cada fatia. Patrimonio vem do
Telemetry; fabricante/modelo do gabinete sao manuais e fora da view.
Descarte simples de componente continua proposta B14.06. O relatorio da etapa 3
esta em local/analise_json_20261109/etapa3_impactos_os.md; nao conclui B11.04.
Docker local e entrega atual; servidor institucional futuro. Sem corte de outras
capacidades ou promessa de prazo. Detalhes/partes/pacotes seguem referencias por
criterio nos dois checklists, sem filas adicionais. Quadros abaixo sao historico.

## Estado e dependencias em 2026-10-26

Referencia: [decisoes vigentes](decisoes-vigentes.md) e
[estado/evidencias](estado-e-rastreabilidade.md). A prioridade do inventario
nao remove chamados/OSs existentes. Nao iniciar uma frente por estar listada.

| Frente | Estado consolidado | Dependencia |
| --- | --- | --- |
| Revisao/correcoes | Atualizacao em 2026-10-28: P1 B e complemento condicional P3 aprovados no escopo QA; P2 aprovado com ressalvas | Revisao agrupada dos pacotes 1-3 e aceite; pacote 4 nao iniciado |
| Inventario/estrutura/usuarios | Codigo e testes existentes; achados de consistencia/validacao ainda abertos | Resolver pacotes pertinentes sem reescrita geral |
| Chamados/OS | Implementados, inclusive integracao de status | Corrigir concorrencia e demais achados; sem aceite integral do Bloco 9 |
| Historico tecnico/Bloco 10 | Direcao 1 OS -> N registros preservada; nao implementado | Regras de alvos, classificacao por item, componentes e contexto historico |
| Frontend/mapas | Navegacao/listas e matriz de quatro colunas existentes | Refinamento visual e ergonomia; backend apenas conforme necessidade |
| Importacao JSON | Pendente | Contrato completo e validacoes do inventario estabilizadas |
| Indicadores reais | Pendente; dashboard atual so valida acesso | Definir perguntas gerenciais, formulas, filtros e evidencias |
| Google institucional | Objetivo vigente, nao implementado | Identidade, provisionamento, perfis, dominios e ambiente |
| GLPI | Opcional/em avaliacao | Decisao de utilidade antes de integrar |

## Registro historico: estado do desenvolvimento em 2026-10-22

Atualizacao vigente: os servicos por alvo e tres comportamentos foram aprovados.
Detalhamento da ordem em 20 passos no checklist operacional, sem renumerar blocos.
Proximo trabalho: impacto em leitura no codigo, depois comparacao/complementacao
e classes/banco. Uma OS por peca foi substituida por OS automatica conjunta
para diferencas controladas e revisao integral de coleta; fonte
aplicada ao finalizar OS propria; chamado resolvido explicitamente pelo tecnico.
Nenhuma implementacao realizada por essa decisao.

A tabela abaixo e uma fotografia anterior, nao o status Git atual.

O [processo vigente](processo-desenvolvimento.md) separa Tech Lead, DEV, Reviewer,
QA e aceite pelo responsavel. A prioridade atual e inventario utilizavel,
historico, dashboards e Google institucional, preservando manutencao e OS.

| Frente | Estado observado | Proxima dependencia |
| --- | --- | --- |
| Usuarios, estrutura fisica e inventario | Implementados, com testes e relatos historicos | Revisao independente e refinamentos priorizados |
| Alocacao de ativos | Vinculo/desvinculo e historico implementados | Preservar invariantes e verificar concorrencia |
| Tipos de problema | Commit `77c03fe` | Preservar separacao da abertura publica de chamado |
| Chamados | Commit `c72be7e` | Reconciliar documentacao e evidencias de QA |
| OS / Bloco 9 | Implementacao local na main, nao commitada na fotografia | Revisao, triagem e aceite; nao recriar o modulo |
| Historico tecnico / Bloco 10 | Discussao e decisao 1 OS -> N registros; sem implementacao | Fechar regras de alvo, lote, componentes, classificacao e modelagem |
| Mapa e uso do inventario | Navegacao basica; frontend final pendente | Definir fluxo visual e eventual importacao JSON |
| Dashboards | Somente tela de permissao | Definir perguntas gerenciais, indicadores e dados |
| Google institucional | Objetivo vigente, nao implementado | Definir identidade, provisionamento, perfis e ambiente |
| GLPI | Integracao em avaliacao, sem implementacao | Decidir utilidade e escopo antes de integrar |

Esta atualizacao documental nao incluiu execucao de suite ou validacao do banco.
Evidencias anteriores e divergencias estao em `local/panorama-desenvolvimento.md`.
A proxima frente sera escolhida apos validacao do Bloco 9, revisao geral e triagem.

## Registro anterior: entregas da base

- Criar documentacao tecnica base.
- Criar Dockerfile e docker-compose.
- Criar bootstrap Flask.
- Configurar PostgreSQL como banco principal do projeto.
- Configurar SQLAlchemy.
- Configurar Alembic/Flask-Migrate.
- Criar migration real da tabela `usuario`.
- Implementar autenticacao por sessao.
- Implementar protecao CSRF.
- Implementar controle de acesso por perfil.
- Implementar criacao do primeiro coordenador por CLI.
- Implementar criacao web de usuarios por coordenador.
- Implementar testes automatizados do modulo de autenticacao e usuarios.

## Registro anterior: sequencia prevista apos bootstrap

Esta lista preserva o planejamento da epoca. Itens de inventario ja foram
implementados; nao e a ordem vigente. Consultar a tabela de estado acima.

1. Revisar DER completo antes de novos models.
2. Implementar models iniciais do inventario conforme DER e Diagrama de Classes.
3. Gerar migrations dos models de inventario.
4. Criar repositories e services de inventario.
5. Criar controllers e telas iniciais do inventario.
6. Implementar importacao JSON quando o contrato real estiver confirmado.
7. Implementar integracao GLPI somente apos persistencia local estar consolidada.
8. Implementar dashboards e relatorios em etapa propria.

## Registro anterior: limites da etapa de bootstrap

Microservicos, React e JWT continuam fora do direcionamento. A restricao abaixo
a models era condicao da etapa inicial, nao proibicao atual dos modulos existentes.

- Microservicos.
- React.
- JWT.
- Integracao real com GLPI.
- Models de laboratorio, estacao, gabinete, monitor e manutencao antes da validacao do DER completo.
