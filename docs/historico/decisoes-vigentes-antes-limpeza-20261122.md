# Decisoes vigentes e assuntos em aberto

Consolidacao em 2026-10-26. As datas abaixo sao apenas as confirmadas nas fontes;
nao se inventa data original para decisoes dos blocos. Este catalogo resume regras
e remete as fontes, sem substituir historico ou relatorios por nova evidencia.
Ver [estados de leitura](README.md) e [rastreabilidade](estado-e-rastreabilidade.md).

## Cinco esclarecimentos da 6.2 para a 6.3 — 2026-11-10

Fonte: respostas expressas do responsavel aos cinco esclarecimentos 6.2-R01-05
do Reviewer. Decisoes incorporadas ao desenho conceitual; nao aprovam tabelas
nem implementacao. Comparacao documental detalhada em
local/analise_json_20261109/esclarecimentos_6_3_conferencia.md.

1. Proposta conserva coleta de origem e estado controlado usado na comparacao.
   Nova coleta com alteracoes relevantes informa ao tecnico que ha informacao
   mais recente; antes de aprovar proposta antiga, ele confere a atualizacao.
   Aprovar nao pode sobrescrever confirmacao posterior; conferir isso ao salvar,
   nao apenas na abertura da tela. Chegada de temperatura/cache/detalhes historicos
   nao exige nova aprovacao nem invalida revisao so por haver coleta mais recente.
2. Aprovacao integral aplica SOMENTE conjunto controlado da proposta. Nao
   substituir cadastro completo por copia antiga: preservar atualizacoes de
   kernel/USB e outros grupos automaticos, fonte pelo fluxo da sua OS e edicoes
   administrativas de serie/lote/observacao. Essas mudancas independentes nao
   exigem repetir revisao da proposta controlada. Outra confirmacao controlada
   posterior nao pode ser desfeita por proposta ultrapassada. Sem selecao manual
   campo a campo ou editor JSON; separacao de responsabilidades garantida pelo sistema.
3. OS geral tem contexto/servico e pode reunir atendimentos individualizados.
   Tecnico seleciona equipamentos realmente atendidos e registra por equipamento
   servico/resultado, responsavel, data e contexto. Inspecionado sem problema e
   resultado valido. Mudanca posterior de local nao altera atendimento antigo.
   Servico so de infraestrutura dispensa equipamento inventado. Registro por alvo
   nao muda configuracao nem aloca ativos; coleta/fonte/alocacao seguem fluxos proprios.
4. Finalizacao de OS que exige evidencia guarda coleta ESPECIFICA utilizada e
   decisao de aprovacao correspondente. Validar aprovada, mesmo gabinete, servico
   correspondente e coletado_em posterior a intervencao. Distinguir evidencia da
   conclusao da principal enquanto aberta. Coletas futuras permanecem historico,
   sem substituir evidencia da conclusao, reabrir ou alterar encerramento automaticamente.
5. Tipo de servico define comportamento e acoes/componentes permitidos; uma OS
   tem um tipo e varias acoes compativeis (CPU+RAM sem tipo combinado). Tela oferece
   combinacoes compativeis; backend valida antes de salvar, inclusive formulario
   manipulado. Observacao complementa, nao substitui identificacao estruturada das
   acoes. Conservar identidade/codigo do servico quando definido e exigencias do
   atendimento independentemente de renomeacao/troca de classificacao. OS automatica
   pode aguardar tipo, mas nao virar limpeza para dispensar evidencia. Tipo valido/
   compativel exigido ao finalizar. Fonte em OS separada; manutencao corretiva/
   preventiva/inspecao continua complementar. Ajuste legitimo guarda previsto,
   executado e justificativa; correcao de classificacao exige procedimento explicito
   e rastreavel, cujo desenho tecnico sera proposto na 6.3. Uma coleta aprovada pode
   comprovar CPU e RAM juntas sem finalizar OS automaticamente. Chamado independente.

Essas protecoes de propostas/coletas nao reabrem CR-04/B9.07/F9.07 de alteracao
concorrente de OS terminal, que continua em espera. Nada foi implementado/testado
por esta consolidacao; banco nao acessado. Desenho fisico/classes e escolhas de
persistencia ainda pertencem a 6.3.

## Decisao posterior sobre dados atuais — 2026-11-10

Fonte: local/analise_json_20261109/etapa6_1_base_tecnica.md. O responsavel
declarou descartaveis os dados atuais do banco do Inventaris e autorizou zera-lo
quando o especialista entrar na etapa 6.3. Isso substitui a exigencia anterior
de copiar/converter registros atuais e preservar OSs/tipos persistidos durante
a remodelagem. Nao autoriza reset antecipado, exclusao de migrations versionadas,
codigo, funcionalidades ou evidencias historicas. Antes de zerar, identificar e
verificar instancia/base/volume concretos do Inventaris, sem atingir Telemetry
ou outras bases. Nenhum reset foi executado nesta coordenacao.

Classes, armazenamento e schema ainda dependem de B11.03. A proposta de
registros/vinculos em local/analise_json_20261109/etapa6_2_registros_e_vinculos.md
nao aprova tabelas. Etapa 7 verifica contratos e modulos existentes e planeja
criacao/recriacao do schema; etapa 10 valida estrutura nova em banco vazio.
QA volta aos fluxos desde Bloco 1, alem das verificacoes por fatia e integradas.

## Decisoes posteriores da etapa 5 — 2026-11-10

Fonte: local/analise_json_20261109/matriz_campos_gabinete.md, secoes Regra
posterior dos comparadores e Etapa 5. Esta secao substitui formulacoes antigas
de tecnico/tipo obrigatorios na ABERTURA de OS automatica, comparadores opcionais,
espera apos recusa e importacao JSON limitada ao cadastro.

- OS automatica nasce sem tecnico responsavel e pode nascer sem tipo de servico.
  Tecnico assume e classifica com tipo valido/compativel antes de finalizar; relato
  e evidencia aprovada exigidos. Nao criar tipo generico "Alteracao detectada pela
  coleta", usuario ficticio nem permitir que ausencia/troca do tipo burle evidencia.
  O codigo atual exige ambos na criacao; classes/banco/migracao serao definidos
  na etapa 6. Indicadores distinguem alteracoes
  de CPU/RAM etc. mesmo quando uma OS abrange varias pecas.
- OS aberta correspondente por gabinete e componente/servico recebe nova
  evidencia, sem exigir modelo planejado e sem duplicar por reenvio. Limpeza nao
  absorve diferenca de CPU. Coleta valida relacionada mais recente por coletado_em
  e evidencia principal; anteriores ficam no historico. Retorno ao valor
  cadastrado nao fecha/cancela OS automaticamente. Aprovacao da evidencia e
  finalizacao continuam a cargo do tecnico.
- Recusa do cadastro inicial encerra a solicitacao, preservando coleta-base e
  esperas nao processadas. Reenvio nao reabre; nova execucao/ID pode iniciar outra.
- Arquivo JSON serve a cadastro E atualizacao durante desenvolvimento e permanece
  alternativa depois do Firebase, com as mesmas validacoes, conflitos, atraso e
  idempotencia, mesmo sem link na navegacao da demonstracao. Envio offline de
  arquivo ao Firebase por outro computador e responsabilidade do Telemetry; nao
  cria upload Inventaris para Firebase.
- TODO atributo escolhido como comparador e obrigatorio/nao nulo na nova coleta,
  inclusive os de registros opcionais efetivamente reportados. Ausente/null em
  registro reportado invalida a coleta inteira, com erro por campo/grupo e sem
  aplicacao parcial. Lista opcional vazia nao inventa dispositivo. Legado com
  desconhecido nos registros/evidencias historicos, sem autorizar novas coletas
  incompletas nem exigir conversao dos dados atuais descartaveis.
  Detalhes historicos, como cache CPU, podem aparecer/mudar por coleta, sem edicao
  ou aprovacao individual e sem OS por essa variacao. Testes e diagnosticos
  mantem suas regras opcionais.

B12.01 teve suas duas decisoes de produto fechadas. O proximo marco e etapa 6,
classes e banco juntos, com contratos tecnicos e preservacao do legado.

## Correcao expressa da etapa 4 — 2026-11-09

Fonte: secao Etapa 4 de local/analise_json_20261109/matriz_campos_gabinete.md.
Esta decisao posterior substitui qualquer leitura abaixo de OS apenas opcional
para diferenca real em grupo controlado. Diferenca nos comparadores aprovados
de CPU, placa-mae, RAM, discos, BIOS, firmware de disco ou SO gera OS
AUTOMATICAMENTE para o gabinete; varias diferencas podem compor uma unica OS,
inclusive quando ha apenas uma peca alterada. Tecnico tambem pode abrir OS antes
do servico e aguardar coleta. Reuso/agrupamento com OS existente, repeticao de
evidencia e tratamento de desconhecidos continuam B11.08/B13.08; nao inventar
autor ou tipo de servico para a abertura automatica.

Kernel, modo de boot, estado de Secure Boot e fabricante/modelo de video, audio,
rede e USB atualizam por coleta valida/elegivel, preservam historico e notificam
sem OS automatica ou aprovacao especifica. Coleta atrasada permanece so historico;
indisponivel/desconhecido nao demonstra mudanca. Medicoes, SMART, testes e demais
atributos recebidos ficam como historico por coleta, sem edicao manual ou OS por
variacao isolada. Programas/aplicativos instalados estao fora do escopo atual;
SO, kernel e drivers permanecem.

Patrimonio e digitado no Telemetry pelo operador e recebido no envelope; nao e
digitado no cadastro Inventaris. Fabricante/modelo do gabinete sao exclusivamente
manuais e obrigatorios na confirmacao, fora da view. Serie/lote/observacao sao
opcionais e editaveis/apagaveis pelo tecnico; apagar grava null. Fonte usa OS
propria: potencia e digitada como inteiro positivo, e a tela mostra W. Nao
executar reset por esta mudanca documental; a decisao posterior sobre dados
atuais consta no inicio deste catalogo.

Comparadores aprovados: CPU fabricante/modelo com padronizacao conservadora de
caixa, espacos e hifen sem perder numeros/sufixos; placa fabricante/modelo;
BIOS fabricante/versao/data; RAM slot/capacidade/fabricante/modelo/frequencia;
discos fabricante/modelo/capacidade/tipo e quantidade de equivalentes (interface
fora; identificador local nao e identidade fisica); firmware versao por disco;
SO identificador/versao; kernel versao; boot modo; Secure Boot estado conhecido;
video/audio/rede/USB fabricante/modelo. Campos opcionais nao se tornam
obrigatorios so por integrarem comparacao. A lista nao inclui outros atributos
por sugestao. Nenhum produto, migration ou teste foi entregue por esta decisao.

## Arquitetura e produto

| Assunto | Decisao vigente | Origem e justificativa conhecida |
| --- | --- | --- |
| Produto | Inventario e manutencao de computadores em instituicao publica de ensino, foco no Pavilhao 10 do IFRS; apoio a decisao | README e objetivo arquitetural original; nao e helpdesk generico nem monitoramento em tempo real |
| Prioridades | Inventario utilizavel, historico rastreavel, dashboards uteis e Google institucional, preservando chamados/OSs | Direcionamento do responsavel registrado no processo em 2026-10-22; nao cancela entregas anteriores |
| Arquitetura | Monolito modular em camadas, uma aplicacao Flask; templates HTML/CSS/JS | arquitetura.md e progresso, Bloco 1; sem microservicos ou React nesta fase |
| Dominio/persistencia | Models tambem sao modelos ORM; enums e mixin representam conceitos compartilhados | Progresso, secoes 5.2 e AtivoTI; evitar duplicacao de entidades/mapeamentos sem necessidade |
| Banco | PostgreSQL e fonte de verdade; acesso sincrono via SQLAlchemy; schema por Alembic/Flask-Migrate | Arquitetura, avaliacao e migrations; nao se decidiu migrar para async |
| Nomes | Codigo Python novo em ingles; contratos/valores persistidos e nomes relacionais existentes preservados | Decisao do Bloco 2, reafirmada em codex_instrucoes.md; Bloco 1 em portugues nao sera renomeado implicitamente |
| Integracao | GLPI retirado da integracao planejada; permanece objeto de estudo comparativo | Decisao expressa do responsavel em 2026-10-28 substitui avaliacao dos blocos 4/5; sem remover codigo, campos ou migrations nesta tarefa |

A implementacao nao e declarada DDD completo, Clean Architecture pura, arquitetura
hexagonal ou API REST completa. Separacao de responsabilidades, Service Layer,
repositories, app factory, blueprints e autorizacao centralizada sao mecanismos
concretos, nao certificacao integral de SOLID ou ausencia de acoplamento.

Diretriz documental de 2026-10-28: diagramas da apresentacao descrevem o projeto
previsto, nao apenas a implementacao existente. Nao retirar elementos ainda
validos por falta de codigo/tabela; distinguir seu estado nos Markdown, nao por
notas extensas nas imagens. GLPI e upgrade tem exclusoes graficas expressas;
upgrade continua pendente, descarte consta do projeto. Nenhuma imagem equivale
a declaracao de implementacao ou aceite integral.

## Identidade e acesso

- Perfis persistidos: PROFESSOR, TECNICO e COORDENADOR. Aluno e ator publico,
  nao usuario persistido. Fonte: Bloco 1, enums e regra institucional.
- Primeiro coordenador por CLI; criacao web e gestao administrativa de usuarios
  restritas ao coordenador na implementacao atual. Em 2026-10-28, autocadastro
  do professor voltou como capacidade planejada, sem alterar o codigo: verificar
  identidade/elegibilidade institucional, rejeitar aluno automaticamente e
  decidir entre liberacao automatica e aprovacao pelo coordenador. Solicitar a
  propria conta nao concede gestao de contas de terceiros. Dominios e forma de
  distinguir o vinculo precisam ser confirmados; email digitado nao e prova.
- Autenticacao atual por sessao, com hash de senha, Flask-Login e CSRF; nao JWT.
  Google institucional e objetivo planejado, nao autenticacao implementada.
- Email institucional usa validacao basica de `@ifrs.edu.br`; isso nao define
  automaticamente a politica final de provisionamento Google.
- Coordenador nao pode desativar a propria conta. Protecao do ultimo coordenador
  e outras regras administrativas adicionais ainda requerem decisao.

### Politica de acesso por capacidade

Fonte: decisoes dos blocos 1 a 9, confrontadas com permissions.py/controllers.
Esta tabela expressa a politica, nao uma nova bateria de permissoes aprovada.

| Capacidade | Publico | Professor | Tecnico | Coordenador |
| --- | --- | --- | --- | --- |
| Laboratorios/estacoes ativos no fluxo publico | Consulta basica | Consulta basica | Consulta basica | Consulta basica |
| Laboratorios/estacoes internos | Nao | Consulta | Gerencia | Gerencia |
| Usuarios pela web | Nao | Nao | Nao | Gerencia |
| Inventario tecnico de gabinete/monitor | Nao | Nao | Consulta e cadastro/edicao permitidos pelo fluxo atual | Consulta |
| Vinculo/desvinculo de ativos | Nao | Nao | Executa | Consulta |
| Tipos de problema | Nao | Nao | Gerencia | Gerencia |
| Abrir chamado/consultar protocolo publico | Sim | Sim | Sim | Sim |
| Fila interna de chamados | Nao | Nao | Consulta/assume | Consulta e excecao administrativa de status |
| OS interna | Nao | Nao | Cria e executa | Consulta |
| Dashboard atual de permissao | Nao | Mediante permissao adicional | Mediante permissao adicional | Acesso por perfil |

Usuario inativo nao deve ter acesso autenticado. Alguns helpers ainda nao testam
atividade diretamente; user_loader e rotas oferecem protecoes existentes, mas
fronteiras fora de HTTP continuam achado de revisao, nao garantia completa.
Nao interpretar coordenador como superclasse operacional de tecnico.

## Estrutura fisica e ativos

- Pavilhao e atributo de laboratorio, sem entidade propria. Estacao e posicao
  fisica fixa dentro de um laboratorio; gabinete e monitor sao ativos moveis.
- Codigo de estacao e unico por laboratorio, nao global. Posicoes sao calculadas
  automaticamente em matriz de quatro colunas; o usuario nao informa X/Y.
- Laboratorios/estacoes sao desativados logicamente; inativos nao aparecem na
  navegacao publica. Politica completa de efeitos sobre dependentes requer revisao.
- Python usa `id` nos objetos, com mapeamento explicito das colunas relacionais;
  a recomendacao antiga de nomes Python identicos ao DER foi substituida.
- `ITAssetMixin` materializa AtivoTI no codigo. ComputerCase e Monitor herdam os
  campos comuns, sem tabela ativo_ti. Fonte: decisao apos Bloco 4; reduz duplicacao
  sem impor heranca relacional e joins adicionais.
- `DisplayConnection`: HDMI, VGA, DISPLAYPORT, DVI, USB_C, OUTRA. Campo Python
  `display_connection`, coluna `tipo_conexao`. Fonte: Bloco 5.

### Ciclo operacional e movimentacao

Fonte: Bloco 6 e correcoes pos-QA; regras de OS futuras nao estao concluidas.

1. Cadastro de ativo novo nao exige OS e inicia em FUNCIONAL_DESALOCADO.
2. Vinculo exige ativo FUNCIONAL_DESALOCADO e posicao livre do mesmo tipo;
   passa para EM_FUNCIONAMENTO, registra vinculo atual e alocacao.
3. Desvinculo exige motivo e fecha a alocacao. Destinos admitidos:
   FUNCIONAL_DESALOCADO, EM_MANUTENCAO ou DESATIVADO.
4. Ativo funcional sem estacao nao pode estar EM_FUNCIONAMENTO.
5. Status nao pode ser alterado livremente por cadastro/edicao/listagem, mesmo
   sem vinculo. A permissao administrativa temporaria foi substituida.
6. Movimentar entre estacoes hoje significa desvincular e depois vincular, em
   duas operacoes explicitas. Nao ha substituicao automatica nem movimento unico.
7. EM_MANUTENCAO no desvinculo admite retirada para avaliacao antes de OS formal.
8. Alteracoes tecnicas reais/upgrades devem ter rastreabilidade por OS futura;
   edicao tecnica atual ainda existe. Delimitar correcao cadastral versus manutencao
   e pendencia, nao declarar esse fechamento implementado.

Unicidade concorrente e preservacao integral de autoria/historico ainda possuem
achados abertos. As regras acima sao invariantes pretendidas, nao prova de que
o banco e todos os caminhos ja as garantem.

## Classificacao, chamados e ordens de servico

- ProblemType e classificacao tecnica de manutencao, nao pergunta obrigatoria
  ao solicitante. Faixas: 1000-1999 laboratorio, 2000-2999 estacao,
  3000-3999 gabinete, 4000-4999 monitor. Fonte: Bloco 7.
- Tecnico/coordenador criam classificacoes e editam nome/descricao. Codigo e
  escopo ficam imutaveis; ativacao/desativacao e operacao separada.
- Ticket e conceito unico com quatro escopos. A abertura publica exige nome,
  email institucional e descricao; autenticado usa seus dados. Nao recebe
  ProblemType. Protocolo curto no formato VIT-26-8F3K2. Fonte: Bloco 8.
- Status atual do chamado: ABERTO, EM_ATENDIMENTO, RESOLVIDO, CANCELADO.
  Prioridade/SLA nao foram implementados; prioridade especial de professor nao
  e regra executavel atual. Consulta publica e exposicao de dados exigem revisao.
- Tecnico assume chamado; alteracao manual de status e excecao de coordenador.
  Evolucao tecnica normal ocorre via OS. Fonte: decisoes dos blocos 8/9.
- OS e unica, com um alvo principal: laboratorio, estacao, gabinete ou monitor.
  Pode ser avulsa ou vinculada a chamado; chamado pode originar varias OSs.
  Inclusao de estacao/id_estacao foi aprovada antes da migration do Bloco 9.
- ProblemType da OS deve estar ativo e ter escopo compativel com o alvo principal.
  Finalizar exige diagnostico e servico executado; OS terminal nao deve ser editada.
- No codigo atual, criar OS vinculada leva chamado a EM_ATENDIMENTO; finalizar
  a ultima ativa pode resolve-lo e cancelar a ultima ativa pode reabri-lo.
  Esse comportamento foi substituido pela decisao de 2026-11-09: a resolucao
  passa a ser acao explicita do tecnico, mesmo com OS pendente; finalizar ou
  cancelar OS nao resolve/reabre chamado por si. Adaptacao e QA estao abertos
  em B9.05/F9.05, alem do defeito concorrente B9.07.
- Tipos de manutencao implementados: CORRETIVA, PREVENTIVA, INSPECAO.
  Substituir INSPECAO por PREDITIVA foi discutido, sem contrato reconciliado.

## Transacoes: decisao delimitada

Em 2026-10-25 aprovou-se A+B: validar antes de mutar objetos rastreados e
delimitar admissao/rollback dos oito caminhos do pacote 1, preservando commits
dos repositories. Fontes: progresso, decisao transacional e entrega DEV.
Nao e composicao geral de casos de uso nem Unit of Work uniforme.

P1 B e o nome vigente do achado historicamente chamado QA-P1-01: tres APIs
Session.bulk_* deixavam trabalho anterior invisivel a protecao. A decisao posterior
de 2026-10-26 substituiu seu adiamento por permitir e rastrear essas APIs.
TrackedSession foi entregue no working tree e testada pelo DEV; o QA posterior
aprovou o escopo delimitado P1 B (local/qa_p1b_20261026). Revisao agrupada e
aceite final sao distintos e permanecem pendentes. Nao rebatizar relatorios
nem reescrever hashes.

A alternativa C, coordenar uniformemente transacoes fora dos repositories,
continua adiada para necessidade concreta de composicao. Escritas diretas por
Connection/driver estao fora do contrato atual. Lote nao vazio sem SQL efetivo
e tratado conservadoramente como tentativa de escrita ate terminar a raiz.

## Configuracao segura e implantacao institucional

Decisao do responsavel em 2026-10-27: seguir com a opcao B do pacote 2
(CR-01), mantendo o monolito em camadas. Implementacao/QA ainda pendentes.

O pacote 2 deve entregar configuracao central validada: ambientes conhecidos
e selecao explicita, sem fallback de valor invalido para desenvolvimento;
segredo proprio obrigatorio em producao, rejeitando valores ausentes ou de
exemplo; debug protegido; cookies de sessao seguros em producao; leitura e
precedencia das variaveis definidas antes das extensoes; encaminhamento
explicito das variaveis necessarias ao container. Preservar desenvolvimento
local e testes sem apresentar suas facilidades como configuracao de producao.

Para a entrega atual, prevalece Docker local conforme decisao de 2026-11-06.
O destino institucional FUTURO previsto e um computador como servidor, provavelmente
Linux. Distribuicao, recursos, rede, acesso externo, dominio, certificados e
responsabilidade operacional ainda sao desconhecidos. Nao fixar essas escolhas
na implementacao do pacote 2 nem substituir o monolito por outra arquitetura.

Implantacao institucional fica adiada em local/refinamentos_futuros.md, sem
criar outro pacote na sequencia dos 13. Inclui levantamento do ambiente,
servidor WSGI/proxy/HTTPS, rede e portas, privilegios, segredos reais, backups
com restauracao, operacao e validacao no destino. Nao e apenas preencher
informacoes da maquina depois: essas atividades precisam ser executadas e
verificadas antes do uso real. O servidor de desenvolvimento atual nao se
torna adequado a producao por concluir o pacote 2.

Aceite do pacote 2 comprovara a preparacao e rejeicao de configuracoes inseguras
no escopo testado, nao prontidao institucional. Nenhuma implementacao,
implantacao ou verificacao foi realizada por este registro de decisao.

## Pacote 3: unicidade das alocacoes abertas

Em 2026-10-27 o responsavel escolheu a opcao A para CR-02: restricoes de
unicidade no PostgreSQL, com tratamento controlado de conflito e rollback
integral da tentativa rejeitada. A justificativa foi a baixa concorrencia
esperada e a preferencia por uma correcao de menor complexidade. Nao e
estimativa medida nem ausencia de risco concorrente.

Prever nova migration e quatro indices unicos parciais para data_fim IS NULL:
por gabinete e por estacao em alocacao_gabinete_estacao; por monitor e por
estacao em alocacao_monitor_estacao. Historicos encerrados continuam admitidos.
Nao foram escolhidos bloqueios explicitos FOR UPDATE (opcao B), versionamento
otimista (C), alteracao global de isolamento ou refatoracao Unit of Work.

Antes da migration, diagnosticar conflitos existentes; nao apagar, encerrar ou
reescrever historicos automaticamente. Indices nao garantem sozinhos coerencia
entre vinculo atual, status e historico. Testar a transacao completa e reportar
limites adicionais sem ampliar a estrategia silenciosamente.

O responsavel autorizou o encaminhamento direto DEV -> QA -> Tech Lead para
esta entrega, depois da implementacao/verificacao e da validacao independente,
respectivamente. Revisao agrupada dos pacotes 1-3 e aceite permanecem separados.
Esta entrada registra decisao, nao implementacao ou resultado de testes.

### Complemento aprovado: retirada condicional

Apos o QA confirmar perda de vinculo por retirada obsoleta, o responsavel
aprovou o complemento de atualizacao condicional, sem bloqueios explicitos
FOR UPDATE ou versionamento global. Identidade da alocacao esperada, ainda
aberta, condiciona seu encerramento; limpeza do slot e status do ativo sao
tambem condicionais, na mesma transacao. Zero linhas alteradas gera conflito
e rollback, sem retry automatico sobre uma nova alocacao. Isso protege tambem
retirada e realocacao do mesmo ativo com outra identidade (ABA).

Consolidacao em 2026-10-28: complemento implementado e aprovado pelo QA no
escopo testado (local/qa_package3_conditional_20261027/run_0a357671). Nao e
apenas a opcao A original nem uma garantia universal; preservam-se os indices
e a reprovacao historica anterior. Nao houve nova migration no complemento.
Revisao agrupada dos pacotes 1-3 e aceite do responsavel continuam pendentes.

## Nucleo cadastral e fonte manual - 2026-11-09

Responsavel confirmou patrimonio obrigatorio vindo do Telemetry. Decisao posterior
da etapa 4: fabricante/modelo do gabinete exclusivamente manuais, obrigatorios
na confirmacao e fora da view; serie/lote/observacao opcionais e apagaveis para null.
Data de compra retirada do novo cadastro de gabinete conforme decisao anterior.
Responsavel definiu modelo da fonte e potencia nominal em watts OBRIGATORIOS
para confirmar cadastro; bivolt OPCIONAL, permitindo nao informado.
Nao confundir potencia nominal com consumo medido. Campo desconhecido nao e zero
watts nem 'nao bivolt'; representacao de tensao/valores desconhecidos a definir.
Obrigatoriedade da fonte definida nesta conversa; regras de validacao e
representacao de bivolt/desconhecido serao especificadas sem valor inventado.

Confronto historico dos 28 exemplos atuais com ComputerCase/ITAssetMixin: nao ha campos de
serial do gabinete, lote, observacao administrativa ou modelo/potencia/bivolt da
fonte. diagnostico.fontes_coleta descreve ferramentas de coleta, nao fonte eletrica.
Fabricante/modelo aparecem nos JSONs antigos, mas foram excluidos da view por
decisao posterior; patrimonio esta preenchido no
metadado. ID/status sao do Inventaris; localizacao vem de alocacao. Fora dados
tecnicos por componente ainda a analisar, nao foi identificado outro campo manual
necessario no nucleo cadastral ja discutido. Nao adicionar atributos especulativos.
Dados manuais ficam no Inventaris e nao exigem extensao da view pelo colega.

## Fronteiras do coletor e registro de componentes - 2026-11-09

Responsavel definiu excluir laboratorio e posicao/numero_maquina da view entregue
ao Inventaris. Telemetry pode executar em outra sala: localizacao institucional
vem do vinculo gabinete -> estacao -> laboratorio e do historico de alocacao.
Patrimonio permanece necessario. Decisao nao exige apagar esses campos do programa
ou relatorios nativos do colega; so delimita entrada da integracao.

Video, audio e USB devem permanecer como detalhes historicos consultaveis do
gabinete. Componentes descrevem configuracao e historico por periodo/troca/motivo,
sem gestao de ativos patrimoniais individuais nem estoque de pecas. Registro em
classe/tabela nao implica ativo autonomo; estrutura tecnica ainda nao aprovada.
Contar modulos instalados para composicao nao cria estoque. Rastrear descarte
quando confirmado e diferente de concluir descarte por retirada; exemplo humano
orienta B14.06, sem escolher tabela/atributos ou afirmar implementacao.

Revisao completa de fronteiras em local/analise_json_20261109/revisao_fronteiras.md.
Metadados operacionais do coletor (machine_id_planejado, transporte, flags Firebase
etc.) serao selecionados por utilidade; nao aprovados integralmente so por terem
destino na arvore. Nao remover outros campos sem analise/decisao. Dados tecnicos
observados nao substituem autoria/aprovacao/status/alocacao do Inventaris.

## Arvore geral aprovada antes dos componentes - 2026-11-09

Responsavel aprovou nesta conversa a estrutura geral: raiz com versao_formato,
id_coleta, patrimonio, coletado_em, origem e perfil; metadados complementares;
dados com configuracao, telemetria, testes e diagnostico. Contexto/resultado ficam
associados ao teste. Essa aprovacao amplia o envelope inicial de dois blocos;
nao aprova subcampos internos, algoritmo, classes ou tabelas. A versao do contrato
continua 1 em definicao pre-implementacao; schema do produtor nao e essa versao.

Conferidos 14 grupos e 196 caminhos terminais/vazios dos 28 exemplos atuais:
local/analise_json_20261109/destinos_arvore.md e destinos_arvore.json registram destino
de analise para cada caminho. Nenhum grupo sem destino; subcampos sao candidatos,
a selecionar e qualificar por atributo em B11.01. Baterias vazias nao permitem
inventar atributos. Metadados/seguranca sao contexto/declaracoes, nao configuracao
da peca; fontes/falhas entram em diagnostico. Testes sao distintos de medicoes
sem teste. Essa distribuicao nao implica tabelas correspondentes.

Proximo: definir nucleo cadastral do gabinete com origem de cada informacao,
campos manuais e obrigatorios, depois componentes. Fabricante/modelo recebidos
exigem conferencia; patrimonio identifica ativo, id_coleta identifica execucao;
laboratorio/numero_maquina sao excluidos da view por decisao posterior desta data. Dados
tecnicos resumidos existentes e novo modelo terao conciliacao B11.04/06.

## Cobertura integral, dados manuais e contexto de testes - 2026-11-09

Diretriz humana: percorrer todos os dados dos 28 exemplos atuais e comparar com
as necessidades do gabinete; usar o material real como base da view do colega.
Nao ampliar coleta por especulacao. B11.01 usa inventario de cobertura em
local/analise_json_20261109/cobertura_atributos.md: cada caminho deve receber
uma destinacao justificada antes do fechamento da matriz, sem nova fila/checklist.
Nao concluir modelagem geral a partir de CPU apenas.

Decisoes de cadastro: Telemetry pede patrimonio; Inventaris pode exigir dados
adicionais antes da confirmacao. Numero de serie e manual/opcional; fonte manual sera detalhada em modelo, watts
e informacao de bivolt conforme a decisao posterior acima. Modelo/potencia sao obrigatorios e bivolt opcional conforme decisao posterior acima.
Lote permanece como dado manual. Data de compra sera retirada do novo cadastro/
modelo de GABINETE por decisao expressa do responsavel; nenhuma coluna ou dado
foi apagado. Campo atual purchase_date/data_compra e compartilhado por ITAssetMixin:
impacto em Monitor e preservacao do legado precisam de revisao B11.04/06, sem
estender a retirada ao monitor por inferencia.

Lista central de pedidos e esclarecimentos: `local/analise_json_20261109/pedidos_telemetry.md`
(documento local privado, em elaboracao; nao significa envio ao colega).

Lacunas a levar em relatorio tecnico ao colega depois da analise: origem e perfil
explicitos conforme envelope combinado; incluir pedido de quantidade total de
slots de RAM da placa-mae, que o responsavel informou que solicitara ao colega.
Acrescimo aprovado em 2026-11-09: incluir o tipo de socket da placa-mae na
configuracao, opcional e com valor null enquanto desconhecido. Solicitar ao
colega sua coleta e inclusao na view do Telemetry. Os exemplos atuais nao
informam esse tipo; processador.soquetes representa quantidade, nao o encaixe.
Nao deduzir o tipo de socket automaticamente pelo modelo da CPU. Nome/caminho
definitivo do novo campo e disponibilidade no coletor ainda serao combinados.
Nome/caminho do campo, disponibilidade e tratamento quando desconhecido ainda
serao acertados; nao inferir obrigatoriedade de importacao dessa solicitacao. Nos 28 exemplos nao existe esse total: ha
memoria.modulos[].slot, que identifica modulos/posicoes reportados. Nao inferir
quantidade total da placa pelo numero de modulos, nem obrigar coletor a fornecer
fonte/lote/serial por serem candidatos a preenchimento humano. Nao enviada mensagem
ao colega nesta tarefa; primeiro consolidar lacunas necessarias, sem excessos.

RAM — selecao e organizacao dos dados fechadas pelo responsavel em 2026-11-09:
manter por modulo slot, fabricante, modelo, capacidade em bytes, descricao,
frequencia recebida em Hz e largura em bits. Quantidade de modulos e capacidade
instalada sao calculadas a partir dos modulos, sem inventar composicao a partir
de um total. Preservar separadamente memoria reconhecida/disponivel pelo SO e
swap total/livre, bem como parametros, condicoes, resultados, metricas e
diagnostico dos testes recebidos. Temperaturas nos testes nao comprovam
temperatura dos modulos sem identificacao de sua origem. Fechamento de conteudo,
nao de tipos/obrigatoriedade, regras de OS, classes, tabelas ou implementacao.

RAM — apresentacao da frequencia (decisao de 2026-11-09): converter o valor
recebido em Hz para exibicao em MHz, com uma casa decimal e virgula decimal na
interface em portugues. Exemplo: 1333000000 Hz aparece como 1333,0 MHz
(divisao por 1000000). Preservar o valor original recebido; a formatacao nao
altera a evidencia nem resolve a interpretacao de frequencia fisica versus
taxa efetiva de transferencia. Regra de apresentacao definida, nao implementada.

Armazenamento — selecao e organizacao dos dados fechadas pelo responsavel em
2026-11-09: manter por dispositivo fabricante informado, modelo, tipo, interface,
capacidade em bytes, firmware e rotacao; preservar por coleta identificador local
e estado de somente leitura. Manter resumo SMART, atributos ATA, detalhes NVMe,
sensores, codigos de saida das ferramentas, parametros/resultados/erros dos
testes de leitura e disponibilidade/motivo de nao coleta. Fabricante e apresentado
como recebido, inclusive valores como ATA: nao corrigir, inferir ou substituir
automaticamente por outra marca a partir do modelo. Para SSD, exibir rotacao
como "Nao se aplica", preservando o valor original recebido. Identificador local
como sda nao constitui identidade fisica permanente do dispositivo. Este marco
fecha conteudo e organizacao; regras de atualizacao, OS e comparacao ficam para
detalhamento posterior, assim como classes, tabelas e implementacao.

Sistema operacional, software e boot — conteudo e esqueleto aprovados pelo
responsavel em 2026-11-09: preservar por coleta nome completo, identificador e
versao do SO observado, kernel, arquitetura do sistema, modo de inicializacao e
disponibilidade/estado/codigo de saida da consulta de Secure Boot. Resultado
indisponivel ou vazio nao comprova Secure Boot desativado. O responsavel atribui
ao Telemetry o fornecimento correto da informacao do SO; a coleta por pendrive
pode descrever o ambiente executado, sem comprovar o SO instalado no disco.
Tratar esse limite com o produtor, preservando origem e contexto da coleta.
Efeitos de mudancas de SO no inventario e seu fluxo de OS ficam para a etapa
de regras. As amostras nao fornecem lista de programas instalados; drivers
observados permanecem nos respectivos grupos de dispositivos para analise.
Fechamento de conteudo e organizacao, sem escolha de classes ou tabelas.

Baterias — exclusao do escopo inicial por decisao do responsavel em 2026-11-09:
os computadores atendidos inicialmente sao alimentados por fonte. Retirar o
grupo baterias do esqueleto da integracao e solicitar sua omissao na view do
Telemetry destinada ao Inventaris, sem lista vazia obrigatoria. Pedido registrado
em local/analise_json_20261109/pedidos_telemetry.md. Preservar as amostras e seu
inventario historico; a decisao nao exige retirar recursos do programa do colega.

Video, audio, rede e USB — selecao de conteudo e organizacao aprovadas pelo
responsavel em 2026-11-09: manter listas de dispositivos observados com
fabricante, modelo, descricao, versao informada e driver quando fornecidos.
Rede preserva nome/estado/MTU/velocidade/duplex da interface, dados do hardware,
drivers nas duas origens atuais e indicador de coleta de enderecos. Driver fica
no grupo do dispositivo; campo versao nao e automaticamente versao do driver.
USB inclui controladores, hubs e dispositivos conectados; nao equivale a numero
de portas ou lista exclusiva de perifericos externos. Preservar contexto e
historico por coleta, sem promover dispositivos a ativos patrimoniais autonomos.

Revisao de obrigatoriedade, tipos, unidades, sensores e testes iniciada por
solicitacao humana nesta conversa: matriz central em
local/analise_json_20261109/matriz_campos_gabinete.md. Contem campos manuais,
calculados, envelope e os 196 caminhos de origem; distingue obrigacao de entrada
de exigencia para confirmar cadastro. Propostas da matriz aguardam decisao por
campo; nao tornam todos os dados recebidos obrigatorios nem aprovam um schema.

Parte 1 de 10 — identificacao/contexto: responsavel aprovou nesta conversa
manter versao_formato, id_coleta, patrimonio, coletado_em com fuso, origem e
perfil obrigatorios, e versao do coletor opcional. Dispensar identificacao do
schema original na view, bem como dados_reais, identificado_automaticamente,
machine_id_planejado, transporte_solicitado, firebase_usado,
identificadores_unicos_sanitizados, disco_diagnosticado_escrito e
servico_habilitado_pelo_runner. Detalhes operacionais permanecem para consulta
no Telemetry. Decisao limitada a parte 1; nao define obrigatoriedade dos demais
atributos tecnicos nem altera os campos de diagnostico dos testes.

Parte 2 de 10 — dados gerais e fonte: responsavel aprovou nesta conversa a
tabela apresentada: ID gerado pelo Inventaris; patrimonio obrigatorio vindo do
Telemetry, como texto preservando zeros; fabricante/modelo do gabinete
obrigatorios na confirmacao e exclusivamente manuais; a sugestao recebida nos
exemplos antigos foi excluida da view por decisao posterior. Versao do equipamento opcional, texto
recebido. Serie, lote e observacao manuais/opcionais; lote preserva vinculo com
cadastro existente. Modelo da fonte obrigatorio como texto; potencia nominal
obrigatoria como inteiro positivo em watts; ambos manuais. Bivolt manual/opcional:
true para sim, false para nao e null para desconhecido. Textos opcionais sem
informacao representados por null. Exigencia de confirmacao nao exige dado
manual preenchido no JSON; modelo de placa nao confirma modelo de gabinete.

Edicao posterior aprovada nesta mesma etapa: permitir ao tecnico editar ou apagar
para null numero de serie, lote e observacao de gabinete ja cadastrado. Prever isso nas tarefas
de implementacao de cadastro/edicao e verificacao de permissoes no backend.
Outros campos editaveis serao definidos especificamente; esta decisao nao
autoriza edicao direta de configuracao tecnica, fonte ou patrimonio nem altera
as regras de OS. Rastreabilidade dessas edicoes sera detalhada na etapa de
historico; funcionalidade nao implementada por este registro.

Parte 3 de 10 — CPU: responsavel aprovou a tabela de obrigatoriedade/tipos
apresentada nesta conversa. Fabricante/modelo obrigatorios; no cadastro inicial
o tecnico pode completa-los para confirmar a CPU. Em coleta posterior, ausencia
de fabricante ou modelo gera erro e impede aplicar a coleta. Coletado obrigatorio
como booleano. Demais atributos complementares opcionais e anulaveis, sem copiar
dados da CPU anterior. Arquitetura/virtualizacao/lista de processadores online e
caches preservados como texto; caches incluem capacidade e instancias recebidas.
Soquetes, nucleos por soquete, threads por nucleo e processadores logicos como
inteiros positivos; familia/modelo numerico/stepping como inteiros nao negativos.
Nucleos totais calculados com topologia suficiente, senao null; threads totais
obtidas da contagem logica, evitando duplicar exibicao no resumo. Frequencias
minima/maxima decimais em MHz, uma casa decimal na tela; BogoMIPS decimal.
Leitura de temperatura exige identificador original de sensor e valor decimal
em graus Celsius; lista vazia quando sem leituras disponiveis. Testes de CPU
permanecem para parte 9. Normalizacao de modelos, complementacao e efeitos de
OS ainda serao detalhados na etapa propria.

Parte 4 de 10 — placa-mae/BIOS: responsavel aprovou a tabela apresentada nesta
conversa. Fabricante/modelo da placa obrigatorios: tecnico pode completar no
cadastro inicial; coleta posterior sem esses dados gera erro e nao e aplicada.
Revisao da placa, socket, fabricante/versao da BIOS como textos opcionais/null;
total de slots de RAM inteiro positivo opcional/null. Data da BIOS opcional,
destinada a data, preservando texto original ate confirmar formato com produtor,
sem adivinhar dia/mes. Cada leitura exige identificador original e temperatura
decimal em graus Celsius; sem leituras, lista vazia. Nao inferir componente
fisico medido pela posicao do sensor no relatorio. Efeitos de troca/atualizacao
permanecem para OS/historico; pedidos de socket/slots ja registrados.

Parte 5 de 10 — RAM: responsavel aprovou a tabela apresentada nesta conversa.
Por modulo, slot como texto e capacidade como inteiro positivo em bytes
obrigatorios; fabricante/modelo/descricao textos opcionais/null, frequencia
inteiro positivo em Hz opcional/null, largura inteiro positivo em bits
opcional/null. Lista de pelo menos um modulo obrigatoria para confirmar a
configuracao; tecnico informa composicao real no cadastro inicial se ausente,
sem deduzir pecas do total. Coleta posterior com lista indisponivel/vazia ou
modulo sem slot/capacidade gera erro e nao e aplicada. Quantidade e capacidade
totais calculadas somente com dados completos; senao null, sem apresentar soma
parcial como total confirmado. Modulos iguais em slots distintos preservados.
Memoria total reconhecida pelo SO opcional/null como inteiro positivo em bytes;
disponivel e swap total/livre opcionais/null como inteiros nao negativos em bytes.
Capacidades exibidas em GiB, bytes originais preservados; zero de swap e valor
real, nao desconhecido. Frequencia em MHz com uma casa decimal conforme aprovado.
Comparacao de trocas fica para historico/OS; testes para parte 9.

Parte 6 de 10 — armazenamento: responsavel aprovou a tabela apresentada nesta
conversa. Modelo/tipo/capacidade obrigatorios por dispositivo; capacidade inteiro
positivo em bytes. Identificador local texto obrigatorio por dispositivo na
coleta, sem identidade fisica permanente. Fabricante/interface/firmware textos
opcionais/null; rotacao inteiro nao negativo em RPM opcional/null; somente
leitura booleano opcional/null. Fabricante como recebido; capacidade na tela em
GB decimais; SSD exibe rotacao Nao se aplica e HDD desconhecido Nao informado.
Lista com pelo menos um dispositivo necessaria para confirmar configuracao;
tecnico completa modelo/tipo/capacidade reais no cadastro inicial se preciso.
Coleta posterior com lista indisponivel/vazia, dispositivo sem identificador
local ou sem modelo/tipo/capacidade gera erro e nao e aplicada, sem concluir
retirada de discos. Coletado booleano obrigatorio; motivo textual obrigatorio
se nao coletado, anulavel quando coletado.
SMART geral opcional/null: resultado booleano; temperatura decimal Celsius;
horas ligado numero nao negativo em horas; ciclos inteiro nao negativo; codigo
de saida inteiro. Atributo ATA reportado exige ID inteiro positivo; nome texto,
valor normalizado/pior/limiar/raw inteiros nao negativos e falhou_agora booleano
opcionais/null; raw preservado, sem conversao automatica. Detalhes NVMe todos
opcionais/null: alerta critico inteiro original; reserva/limiar percentuais;
percentual utilizado nao negativo sem limite automatico de 100; contadores
inteiros nao negativos; tempo ocupado nao negativo com unidade a confirmar;
horas em horas e temperatura original com unidade a confirmar. Cada leitura
adicional exige identificador original e temperatura decimal Celsius. SMART
indisponivel nao equivale a reprovado. Testes de leitura ficam para parte 9 e
correspondencia/trocas para historico e OS.

Parte 7 de 10 — sistema operacional/boot: apos esclarecimento e concordancia
do responsavel para seguir, manter opcionais/anulaveis nome/identificador/versao
do SO observado, kernel, arquitetura e modo de boot como textos; disponibilidade
da consulta de Secure Boot booleana, estado textual ativado/desativado e codigo
de saida inteiro. Desconhecido representado por null; estado vazio/nao interpretado
preserva original e e apresentado como desconhecido. Ausencia desses dados nao
impede receber coleta; consulta indisponivel nao significa Secure Boot desativado.
Preservar origem/contexto. Primeira coleta pelo pendrive pode nao informar SO
instalado; agente posterior pode revelar SO ja existente. Se houver OS de revisao,
tecnico pode justificar essa confirmacao sem registrar troca/instalacao ficticia.
Gatilho da OS, encerramento e efeito no inventario serao detalhados na etapa
propria; nao aplicar automaticamente uma politica de alteracao a partir deste caso.

Parte 8 de 10 — video/audio/rede/USB: responsavel aprovou os atributos como
opcionais/anulaveis; ausencia nao bloqueia coleta. Por dispositivo de video,
audio ou USB, fabricante/modelo/descricao/versao/driver como textos recebidos,
preservando zeros de versao e sem chama-la automaticamente versao do driver.
Rede: interface/estado/duplex/driver como textos; MTU inteiro positivo em bytes;
velocidade numero nao negativo em Mbps; hardware com fabricante/modelo/descricao/
versao/driver textuais; enderecos_coletados booleano. Preservar drivers nas duas
origens e velocidade observada sem inferir capacidade nominal. Dados ausentes
null e tela Nao informado; nenhum dispositivo reportado como lista vazia,
preservando ocorrencias semelhantes. USB preserva controladores/hubs/conectados,
inclusive pendrive da coleta. Distinguir lista vazia de consulta falha na parte 10.

Parte 9 de 10 — testes: responsavel aprovou a proposta revisada, com TODOS os
atributos de testes opcionais/anulaveis, inclusive autorizacao, execucao,
aprovacao, motivos, erros, nome do stressor e codigos de saida. Essa proposta
substitui as exigencias condicionais sugeridas anteriormente na conversa, que
nao haviam sido aprovadas. Ausencia de teste ou resultado nao bloqueia coleta.
CPU/RAM: autorizacao/execucao/aprovacao/protecao/processos remanescentes booleanos;
workers inteiro positivo; carga/percentual de memoria numeros de 0 a 100;
temperaturas/limites decimais Celsius; motivos textuais; codigos inteiros.
RAM: falhas/contagens/operacoes Bogo inteiros nao negativos, memoria disponivel
inteiro nao negativo em bytes, duracao configurada texto recebido, tempos/taxas
numeros nao negativos nas unidades recebidas (segundos e operacoes/s), stressor
texto e observacoes lista de textos. Discos: modo e bloco textuais (unidade do
bloco a esclarecer), quantidade de blocos/bytes solicitados inteiros positivos,
duracao e taxa numeros nao negativos em segundos/MiB por segundo; codigo inteiro
e erro textual. Todos opcionais/null, sem exigir execucao de testes pelo perfil
ou origem da coleta. Bloco nao informado ausente ou null; listas desconhecidas
null e listas informadas sem itens []. False significa negativo declarado;
null indica desconhecido, nao executado exige execucao false. Interrupcao,
reprovacao ou falha de ferramenta nao muda automaticamente status operacional;
efeitos de revisao/OS serao definidos na etapa propria.

Parte 10 de 10 — diagnostico geral: responsavel aprovou todos os sete atributos
opcionais/null. Alertas kernel: coletado booleano, erro texto, mensagens
sanitizadas lista de textos e quantidade inteiro nao negativo. lshw: coletado
booleano, codigo de saida inteiro e quantidade de nos inteiro nao negativo.
False indica consulta explicitamente nao realizada; null desconhecido. Lista
conhecida sem mensagens [], lista desconhecida null; zero e quantidade real.
Erro ausente nao comprova sucesso. Ausencia de diagnostico nao bloqueia coleta
nem falha de ferramenta muda status operacional; requisitos essenciais dos
componentes aprovados nas etapas anteriores permanecem.

Integracao Firebase — delimitacao expressa do responsavel nesta conversa:
conexao real ainda nao estabelecida; desenvolver e validar processamento via
JSON primeiro, na ordem aprovada. Nao antecipar atributos/vinculos tecnicos
especulativos de Firebase na modelagem atual do gabinete. Patrimonio continua
sendo a chave de associacao de negocio acordada; eventual referencia tecnica
adicional do Firebase permanece indefinida. Quando integrar (B12.12-14), avaliar
necessidade real de novos atributos, ajustes em entidades e migrations, incluindo
essas adaptacoes no escopo dessa etapa e preservando dados e fluxos JSON.
Esta delimitacao nao afirma que tais alteracoes serao necessarias nem autoriza
executar migrations agora. Nao condicionar fechamento atual a dados de conexao
que ainda nao foram definidos.

Complemento das dez partes — responsavel aprovou em conjunto as propostas de
unidades/interpretacao/apresentacao desta conversa, como base revisavel; detalhadas
em local/analise_json_20261109/matriz_campos_gabinete.md, secao Complemento aprovado.
Inclui tolerancia temporal de 5 minutos, data BIOS desejada AAAA-MM-DD, bloco de
leitura desejado inteiro em bytes na view e precisao de exibicao das medicoes.
Confirmacoes tecnicas do produtor permanecem pendentes, sem inferir unidades ou
origens de sensores a partir desta aprovacao. Ajustes futuros, inclusive em
persistencia/migrations se necessarios, sao admitidos no fluxo de desenvolvimento;
nenhuma migration ou alteracao de codigo executada por este registro.

## Servicos que o tecnico pode registrar — aprovacao dos oito topicos

Responsavel aprovou expressamente os oito topicos da proposta nesta conversa.
Esta secao qualifica/supera propostas anteriores conflitantes de OS por peca,
edicao de configuracao observavel pela OS e fechamento automatico do chamado.
Reaproveitar ProblemType como tipos de servico: codigo, escopo, ativo e vinculos
historicos preservados. Criar os novos servicos e desativar tipos antigos para
novas selecoes, sem renomear o passado. Tipo tem comportamento controlado,
preservado na OS criada; nome alterado nao modifica regras retroativamente.
Manter CORRETIVA/PREVENTIVA/INSPECAO como classificacao complementar existente.

| Alvo | Servico aprovado | Comportamento |
| --- | --- | --- |
| Gabinete | Limpeza do gabinete | Registro |
| Gabinete | Diagnostico e inspecao do gabinete | Registro |
| Gabinete | Alteracao de pecas do gabinete | Coleta aprovada |
| Gabinete | Troca de fonte de alimentacao | Fonte |
| Gabinete | Alteracao de sistema e software observado | Coleta aprovada |
| Gabinete | Atualizacao de BIOS ou firmware observado | Coleta aprovada |
| Gabinete | Ajuste ou reparo sem mudanca de configuracao observavel | Registro |
| Estacao | Reparo eletrico da estacao | Registro |
| Estacao | Reparo do ponto de rede | Registro |
| Estacao | Reparo ou substituicao de periferico | Registro |
| Estacao | Organizacao de conexoes da estacao | Registro |
| Estacao | Substituicao ou realocacao de ativos da estacao | Registro; alocacao pelo fluxo proprio |
| Estacao | Inspecao da estacao | Registro |
| Laboratorio | Reparo da infraestrutura eletrica | Registro |
| Laboratorio | Reparo da infraestrutura de rede | Registro |
| Laboratorio | Manutencao ou substituicao de equipamento de uso coletivo | Registro |
| Laboratorio | Organizacao do laboratorio | Registro |
| Laboratorio | Inspecao geral do laboratorio | Registro |
| Monitor | Limpeza do monitor | Registro |
| Monitor | Diagnostico e inspecao do monitor | Registro |
| Monitor | Reparo do monitor | Registro |
| Monitor | Ajuste de imagem ou conexoes | Registro |

Registro finaliza pelo tecnico com relato. Fonte finaliza aplicando dados e
historico juntos. Coleta aprovada atualiza configuracao observavel e fornece
evidencia correspondente/posterior ao servico; depois tecnico finaliza OS
manualmente, com bloqueio no backend se evidencia exigida faltar. Uma OS tem
um tipo e pode reunir acoes compativeis (CPU e RAM); fonte em OS separada.
Escopo pode ser ajustado com motivo e preservacao do anterior. Coleta e revista
integralmente, sem editor JSON ou uma OS por peca. A decisao posterior da etapa 4
exige OS automatica conjunta para diferenca real nos grupos controlados. Dispositivos/sensores
e campos observados opcionais nao viram mudancas patrimoniais por ausencia.

Resolucao de chamado e acao explicita do tecnico com solucao registrada, mesmo
com OS de reparo pendente. Finalizar/cancelar OS nao resolve/reabre chamado por
si. OS pode ter alvo efetivamente atendido diferente do alvo original do chamado,
preservando ambos. Substituir gabinete/monitor usa alocacao propria, sem efeito
automatico por texto da OS. OS ampla registra apenas equipamentos efetivamente
atendidos; nao altera todos os gabinetes do laboratorio. Projetor citado no
atendimento nao cria novo modulo patrimonial. Descarte continua B14.

Ordem detalhada vigente centralizada em local/checklist_tcc.md, secao Sequencia
unica de execucao: impactos levantados na etapa 3; concluir comparacao/modelo,
conciliar base, corrigir dependencias, implementar por entregas com JSON,
completar historico/interface/descarte, Firebase, Google/indicadores e validacao.
Nenhum codigo, migration ou teste funcional alterado/executado nesta aprovacao.

## Levantamento de impactos da OS — etapa 3, 2026-11-09

Fonte: local/analise_json_20261109/etapa3_impactos_os.md, relatorio do Tech Lead.
O levantamento em leitura identificou adaptacoes em ProblemType, ServiceOrder,
TicketService, InventoryService, repositories e telas. Nao conclui B11.04 nem
implementa as novas regras. O responsavel confirmou que o tecnico informa data
e hora da intervencao com fuso; a coleta aprovada selecionada deve ser do mesmo
gabinete e ter coletado_em posterior a esse instante. O sistema confere a
correspondencia com o servico; o contrato tecnico dessa correspondencia sera
fechado em B13.08. Ajuste de escopo preserva previsao anterior, executado e
justificativa. OS ampla registra somente alvos efetivamente atendidos.

Este era o requisito de 2026-11-09 de preservar tipos/OSs antigos e definir
transicao das OSs abertas em B11.03. A decisao posterior de 2026-11-10 acima
dispensou preservar esses dados persistidos, mantendo codigo e funcionalidades.
O responsavel permitiu refazer telas e a apresentacao do historico. Telas
provisorias podem apoiar QA; a interface minima acompanha cada entrega e a
apresentacao final permanece B17. Nenhuma aprovacao ou teste de produto decorre
deste levantamento.

## Revisao aprovada do fluxo de OS e coleta — B11.08/B13.01/08

Decisao expressa do responsavel apos avaliacao da alternativa de revisao de
coletas. Substitui a direcao anterior de OS automatica por peca, proposta
editavel de configuracao observavel na OS e aplicacao dessa configuracao pela
confirmacao manual do servico. Demais regras de entrada/historico permanecem
conforme seus escopos. Documentos e criterios que descrevem o fluxo anterior
precisam ser conciliados antes da entrega DEV; nao representam implementacao.

- Coleta tem proposta integral aprovada ou recusada pelo tecnico. Aprovacao
  altera a configuracao observavel do gabinete, preservando o anterior.
- OS de alteracao observavel registra o servico planejado/executado e pode
  abranger CPU e RAM, por exemplo, na mesma OS. A decisao posterior da etapa 4
  exige abertura automatica conjunta quando ha diferenca real nos comparadores
  controlados, inclusive se so uma peca mudou.
- Coleta aprovada correspondente ao servico e acrescentada como evidencia.
  Somente depois dessa confirmacao o tecnico pode finalizar manualmente a OS.
  Aprovar coleta nao fecha automaticamente OS ou chamado. Sem evidencia
  aprovada, nao permitir finalizacao bem-sucedida desse atendimento.
- Esclarecimento posterior do responsavel: chamado pode ser resolvido por
  outra solucao, como substituir o gabinete da estacao, enquanto a OS de reparo
  do gabinete retirado permanece aberta. Pendencia de evidencia da OS nao impede
  por si essa resolucao. Reprovar coleta nao fecha a OS nem resolve chamado;
  tampouco deve desfazer resolucao independente ja registrada. Efeitos automaticos
  OS/chamado do codigo atual precisam de revisao B9, sem presumir equivalencia
  entre atendimento de uma OS e resolucao do problema relatado.
- Fonte tem fluxo de OS separado da alteracao observavel: nao misturar fonte e
  RAM na mesma OS. Finalizacao manual da OS de fonte aplica seus dados manuais
  com historico; momento de aplicacao definido como finalizacao.
- Limpeza/registro simples finaliza pelo tecnico sem exigir coleta.
- Tipos de fluxo de negocio definidos acima ainda precisam de encaixe na
  classificacao atual (CORRETIVA/PREVENTIVA/INSPECAO); nao ha novo enum implementado.
- Responsavel descartou a opcao INCOMPLETA. Coleta reprovada deixa OS pendente;
  cancelamento com motivo continua possivel. Alternativa mencionada de fechar
  como outra ainda nao define novo estado/resultado e requer esclarecimento.
  Codigo possui ABERTA, EM_EXECUCAO, AGUARDANDO_MANUTENCAO, FINALIZADA e CANCELADA.
- Responsavel aprovou conferir evidencia correspondente ao escopo, usar data
  de realizacao da coleta posterior a intervencao e proteger finalizacao no
  backend. Tambem esclareceu que tecnico pode ajustar escopo: se RAM prevista
  nao for necessaria, registrar essa conclusao na OS. Preservacao da proposta
  anterior/justificativa e validacao do escopo final precisam de detalhamento;
  coleta comprova observacao, nao explica sozinha por que um servico foi dispensado.
- Associacao de evidencia, marco temporal e correspondencia com o escopo da
  OS ainda serao detalhados; nao vincular coleta arbitraria por ordem de chegada.

Questao arquitetural em aberto: configuracao/caracteristicas, telemetria, contexto
ou parametros do teste e estado/resultado do diagnostico precisam ser examinados
em todos os grupos. Contexto e resultado nao devem desaparecer por forcar tudo
em configuracao versus telemetria. A arvore geral com testes e diagnostico foi aprovada posteriormente nesta data;
subcampos e tabelas continuam abertos conforme secao acima.
Rever tambem nao executado, indisponivel, falha e observacao parcial. Aprovar regra
por atributo/grupo na etapa da OS, sem generalizar CPU para software ou firmware.

## Ordem anterior e nuances a resolver - 2026-11-09

O responsavel havia aprovado as nove etapas do checklist operacional:
definir B11 e regras de OS/coleta; revisar 0-9; corrigir dependencias; implementar
11/10/13; B12 por JSON; completar 14/15/17; Firebase; 16/18; validacao 19/20.
B21 acompanha entregas apos modelagem e orientacoes. A ordem detalhada posterior
na secao Sequencia unica de execucao do checklist operacional a substitui sem
alterar os blocos. Essa aprovacao era de ORDEM,
nao aprova tabelas, algoritmo ou politicas pendentes. Novos casos serao examinados
na etapa pertinente; nao pressupor que os exemplos esgotam os problemas.

Pontos de analise nos criterios existentes B11.01-02/08 e B13.01/08:
- CPU manual: modelo informado por OS, outros campos desconhecidos, nenhuma
  medicao antiga atribuida a nova peca. Proposta mais recente permite complementar
  somente campos desconhecidos previamente autorizados quando modelo corresponder,
  preservando origem, sem sobrescrever confirmados. Comparacao/normalizacao depende
  do JSON atual; preservar sufixos que distinguem modelos. Correspondencia nao prova
  identidade fisica. Ainda proposta, sem lista de campos/algoritmo aprovados.
- Software: proposta anterior de OS apenas apos coleta foi substituida em parte:
  diferenca real de identificador/versao do SO gera OS automaticamente, e tecnico
  tambem pode abrir OS previa; kernel, boot e Secure Boot atualizam e notificam
  sem OS automatica. Programas instalados estao fora do escopo atual. Detalhes
  de correspondencia e desconhecidos continuam B11.08/B13.08.
- BIOS/firmware: fechar politica propria de observado/confirmado/OS/complementacao;
  nao herdar automaticamente regra de CPU nem de software.
- RAM/discos: varias ocorrencias, correspondencia, adicao/retirada/substituicao e
  dados incompletos precisam da matriz e do JSON, sem identidades inventadas.
- OS: criacao/autor/classificacao, evidencias, edicao da proposta, efeitos de
  aprovar/reprovar e manutencao de terminalidade devem ser conferidos no codigo.

Esses pontos pertencem ao fechamento da modelagem e ao desenvolvimento/testes
conforme ordem; detalhes novos sao ligados aos criterios B/F, sem nova fila.
Caso que altere comportamento/escopo retorna ao responsavel; detalhe tecnico dentro
do aprovado e tratado na tarefa. Nao fechar criterio por simples discussao.

## Entrega demonstravel e fechamento tecnico - 2026-11-06

Decisoes humanas encaminhadas pela Coordenacao: janela informada de 11 dias para
primeira versao do texto ao orientador, buscando aplicacao demonstravel na mesma
janela. Destino desta entrega e maquina do responsavel com Docker/PostgreSQL.
Servidor institucional nao e condicao; implantacao permanece futura. Isso substitui
o destino institucional dos criterios B20 anteriores, sem cancelar o estudo futuro.
Prazo nao certifica viabilidade nem autoriza cortes de outras capacidades.

Prioridade e fechar modelagem do gabinete e ligacao com OS, implementar/testar
fatias e adaptar/revalidar os blocos existentes. Correcoes dependentes entram na
fatia afetada; sem reescrita arquitetural geral. B11.04 e a revisao antes de codar;
plano de schema/banco vazio e B0.09, teste FINAL e B0.06/B19.02. B11.06 nao depende da entrega final.

Apos modelo aprovado, responsavel criara chat de redacao com formato/orientacoes.
B21.11 inicia texto aproveitando blocos existentes; cada entrega alimenta B21.06-07.
B21.12 confere software demonstravel B19/B20 + envio da primeira versao do texto,
sem confundir teste funcional com aceite de todo TCC. Nao criar chat por este registro.

### Registro historico de propostas, qualificado pelas decisoes posteriores

As propostas abaixo registram a origem das discussoes. A aprovacao posterior
dos servicos e da revisao integral da coleta substitui OS automatica por peca,
aplicacao de configuracao observavel pela finalizacao da OS e dependencia de
igualdade literal do nome. Permanecem abertos somente correspondencia,
complementacao, historico, destino de componentes e contratos tecnicos indicados
em B11.02/08, B13.08 e B14.06.

- Upgrade pela OS atual: ServiceOrder possui alvo, tipo de manutencao, classificacao,
  tecnico, diagnostico e servico; MaintenanceType atual e CORRETIVA/PREVENTIVA/INSPECAO,
  sem UPGRADE. Finalizar hoje nao atualiza componentes de ComputerCase. Recomenda-se
  aproveitar OS/registro individual; a decisao sobre classificacao/tipo e B13.08,
  sem introduzir enum ou modulo por antecipacao.
- Troca manual antes de coleta: proposta de confirmar execucao pelo tecnico com
  gabinete, componente/posicao quando pertinente, modelo informado, antes/depois,
  autor/data/relato. Minimo exato depende de B11.01/08. Campos desconhecidos nao
  viram zero, nao copiam valores da peca antiga nem provam divergencia. Medicoes
  anteriores mantem a configuracao/periodo antigo; nova peca mostra sem coleta.
- Correspondencia posterior: texto de nome diferente nao prova troca. Normalizacao
  de grafia nao prova identidade fisica. Com uma CPU substituida, mostrar coleta
  posterior como candidata a conferir contra a execucao; ambiguidades exigem tecnico.
  Nao escolher disco/modulo por ordem de array nem criar catalogo/algoritmo sofisticado
  para esta entrega. Quais campos podem ser complementados e como confirmar a
  correspondencia (incluindo OS ja terminal) precisam de escolha em B11.08/B13.08.
  OS terminal nao reabre nem tem seu relato original reescrito por uma coleta.
- Configuracao observada e telemetria sao diferentes: modelo, nucleos/capacidades e
  caracteristicas nao sao automaticamente medicoes. Coleta pode preservar observacao,
  mas nao sobrescreve cadastro controlado sem politica de complementacao aprovada.
- Descarte simples de componente: proposta de registrar peca retirada e dados conhecidos,
  motivo, autor/data e referencia da ultima coleta com sua data/origem, sem estoque
  ou gestao complexa. Retirar/substituir nao significa descartar. Ultima temperatura
  nao e temperatura no descarte. Escopo/campos/tabela e obrigatoriedade dependem de
  B14.06; nao confundir com descarte de ativo B14.01-05 ja previsto. Aceitar/adiar
  exige responsavel, sem incluir BE nem excluir capacidade automaticamente.

Analise e exemplos em local/conciliacao_planejamento_20261106/analise_tecnica.md.
As duas escolhas de B12.01 foram fechadas pela etapa 5 posterior. Persistencia,
schema e contratos tecnicos continuam abertos; conversao dos dados atuais foi
dispensada pela decisao posterior. Nao recuperar
modelagem descartada. Unica fila continua nos checklists B/F, sem novo checklist.

## Historico da entrada de coletas - consolidacao em 2026-11-04

Esta secao preserva o contrato de entrada e a origem dos criterios. Os trechos
sobre OS por peca, proposta editavel da OS e seus efeitos na configuracao foram
substituidos pelas decisoes de 2026-11-09 acima. Atributos, obrigatoriedades e
unidades foram aprovados posteriormente nas dez partes; os pontos abertos abaixo
devem ser lidos apenas onde ainda nao receberam decisao posterior.

Fonte: decisoes humanas e relatorio da Parte 1 nesta conversa do Tech Lead,
reafirmados antes da unificacao autorizada pela Coordenacao. Sao regras de
comportamento; nao importacao implementada, schema aprovado ou resultado QA.
A tentativa descartada e suas amostras nao sao referencias desta definicao.

- Patrimonio textual obrigatorio e fornecido pelo Telemetry, preservando zeros;
  Inventaris verifica ausencia/vazio e busca exata. Conferencia fisica e do tecnico.
  Gabinete mantem identidade ao trocar pecas. Uma identificacao errada que corresponda
  a outro cadastro nao e detectada automaticamente pela busca patrimonial.
- Contrato-base: versao_formato=1, id_coleta, patrimonio, coletado_em com fuso,
  origem LIVE_USB/AGENTE, perfil PASSIVO/COM_CARGA e dados.configuracao/telemetria.
  Produtor informa origem/perfil; conteudos foi dispensado. Na data deste
  registro, atributos e unidades ainda aguardavam os JSONs atualizados; as dez
  partes foram aprovadas posteriormente e a comparacao continua B11.02/08.
- Primeira coleta recebida de patrimonio desconhecido gera solicitacao. Tecnico
  completa/confere dados e aprova ou desaprova com motivo; somente aprovacao cria
  cadastro definitivo. Patrimonio errado nao e editado: desaprovar e refazer coleta.
  Preservar coleta/decisao/motivo. Coletas seguintes aguardam essa aprovacao e so
  depois seguem processamento normal; nao escolher outra coleta-base. Novo ID
  recebido apos desaprovacao pode abrir solicitacao; reenvio nao abre outra.
- Mesmo ID/mesmo conteudo nao duplica registros ou OS; mesmo ID/conteudo diferente
  gera conflito, preserva primeiro e nao aplica segundo automaticamente. Identidade
  da execucao persiste em reenvios; escopo de unicidade/igualdade e contrato tecnico.
- Coleta compativel acrescenta telemetria. Divergente preserva leitura/medicoes
  pendentes e nao modifica inventario nem alimenta indicador dependente de
  configuracao confirmada enquanto pendente. A proposta original de uma OS por
  peca foi substituida: a coleta e revista integralmente e pode servir de
  evidencia a uma OS de alteracao com varias acoes compativeis. OS terminal
  permanece terminal.
- A proposta original de editar a configuracao pela OS foi substituida pela
  aprovacao/recusa da coleta integral. O tecnico registra conferencia e motivo;
  observacoes recebidas permanecem preservadas. A declaracao atribui
  responsabilidade, sem comprovar por si inspecao fisica.
- Ordem por coletado_em. Anterior a mais recente processada validamente entra
  somente no historico, sem inventario/OS; responsavel aceitou nao gerar OS para
  mudanca temporaria vista apenas em leitura atrasada. Data ausente/invalida gera
  erro, nao avanca marco. Empate de data com IDs diferentes preserva leituras e
  encaminha divergencia a revisao; futuro excessivo gera erro, tolerancia a definir.
- Comparacao usa atributos disponiveis com multiplicidade, sem prometer detectar
  troca entre pecas indistinguiveis. Slots/modelo/capacidade e confiabilidade serao
  analisados; registrar troca nao detectavel permanece responsabilidade tecnica.
- Desenvolver/testar processamento completo primeiro com JSON; Firebase sera
  conectado depois ao mesmo fluxo. Uso manual final e opcional e exigira patrimonio
  no arquivo. Limite anterior para iniciar cadastro esta registrado, mas a confirmacao
  desse limite apos ampliar o uso de JSON nos testes permanece aberta abaixo.
- Firebase consultado a cada cinco minutos, sem pagina aberta, em lotes ate esgotar
  novos registros; tamanho de lote, acesso, produto, retomada e eventual recibo sao
  escolhas de integracao. Versao do envelope e acordo entre projetos, nao copia de
  models ORM nem permissao para entrada gravar diretamente nas entidades.
- Cada coleta e atomica; invalida nao bloqueia outras. Falha temporaria permite
  nova busca; falha de gravacao desfaz tentativa. Tecnico acompanha situacoes e erro
  por campo/grupo. Sem editor JSON; corrigir origem e gerar nova coleta/ID.

### Pontos que estavam abertos em 2026-11-04, qualificados pela etapa 5

1. Destino das esperas apos recusa: fechado em 2026-11-10; preservar coletas sem
   processar, encerrar solicitacao, novo ID pode iniciar outra.
2. JSON manual final: fechado em 2026-11-10; cadastro e atualizacao durante
   desenvolvimento e alternativa permanente depois de Firebase.
3. Atributos, obrigatoriedades e unidades das dez partes ja foram aprovados;
   comparacao, complementacao e classes/banco continuam B11.02-03/08.
4. OS atual exige tecnico e classificacao; decisao posterior permite OS
   automatica inicialmente sem ambos, exigidos validos para finalizar. Modelar
   novo modelo sem criar usuarios ou tipo generico ficticios; a conversao de
   registros persistidos foi dispensada pela decisao posterior acima.
5. Retencao/apresentacao de dados e escolhas tecnicas de retomada, tempo e identidade
   permanecem a detalhar nos criterios B11/B12/B15, sem impor uma tabela por assunto.

Acompanhamento unico em local/checklist_tcc.md e local/checklist_funcional.md:
B11 atributos/modelo/completude; B12 entrada/espera/Firebase; B10/B13 manutencao e
revisao; B15/B17 consulta/telas; B19 integracao e aceite. Partes 1-6 e pacotes
sao origem dos criterios, nunca filas adicionais. Parte 6 e revisao antes de
implementar; validacao integrada posterior continua B19. A adaptacao pode cumprir
criterios B10: contabilizar por criterio para nao reimplementar manutencao depois.

## Planejado e ainda nao fechado

| Assunto | O que esta preservado | O que falta decidir ou executar |
| --- | --- | --- |
| Historico tecnico/Bloco 10 | Direcao aprovada: 1 OS -> N registros, com historico individual dos ativos atendidos | Modelagem, selecao em lote, laboratorio/estacao como registro, classificacao principal versus por item, contexto fisico historico |
| Componentes | Troca de RAM/CPU e atributos relacionados precisa atualizar inventario com rastreabilidade | Campos/grupos alteraveis, antes/depois, quando aplicar e atomicidade; resolucao de monitor nao e campo aprovado |
| Manutencao e status | Funcional sem estacao continua desalocado | Fluxo de conclusao, eventual realocacao, descarte e upgrades |
| Google | Login institucional e objetivo vigente | Identidade, dominios, provisionamento, ligacao com Usuario, perfis e convivencia com senha/CLI |
| Indicadores | Apoiar gestao com inventario e historico | Perguntas, formulas, denominadores, filtros e validacao de utilidade; sem indicadores reais ainda |
| Frontend/mapas | Fluxos publico/interno separados, navegacao atual preservada | Apresentacao visual e ergonomia; alterar backend apenas se requisito exigir |
| Importacao | JSON de gabinete continua futuro | Contrato executavel completo, validacao e tratamento de erros por lote |
| Outras frentes | Prioridade/SLA, anexos/notificacoes e perifericos nao iniciados | Escopo e ordem dependem do responsavel; GLPI foi retirado da integracao planejada em 2026-10-28 |

Nao sao escolhas novas desta consolidacao. Historico detalhado: progresso,
refinamentos e discussao local do Bloco 10; usar as qualificacoes, nao toda fala
ou sugestao antiga como aprovacao. Sem prazo ou percentual de conclusao presumido.

## Decisao posterior — OSs separadas por tipo de servico, 2026-11-12

O responsavel voltou atras na possibilidade de reunir alteracao de pecas,
sistema operacional e BIOS/firmware em uma mesma OS. A coleta deve verificar
tambem o que mudou alem das pecas e encaminhar cada grupo ao servico proprio.
CPU/placa/RAM/discos podem ficar juntos em Alteracao de pecas do gabinete;
mudanca de SO exige OS de sistema separada. BIOS/firmware seguem seu servico
aprovado proprio; fonte continua em OS separada e fora da deteccao Telemetry.

Exemplo: CPU+RAM+SO sem correspondentes abertos gera OS de pecas e OS de sistema,
nao uma OS por peca nem uma unica OS misturando tipos. Reusar atendimento aberto
correspondente do mesmo servico quando inequivoco; preservar regra de definicao
tecnica quando incerto. Uma nova coleta nao duplica OS da mesma situacao.
Automaticas continuam podendo nascer sem tecnico/tipo/categoria, com obrigacoes
preservadas e classificacao posterior compativel. Nao inventar tipo generico.

Aprovacao da coleta continua integral para configuracao controlada, sem edicao
de JSON ou aplicacao por relato de OS. A mesma coleta aprovada pode servir de
evidencia para mais de uma OS se cumprir cobertura/mesmo gabinete/data posterior
a intervencao de cada atendimento. Finalizacao manual independente por OS;
nao resolve/reabre chamado automaticamente. Kernel/boot/Secure Boot/video/audio/
rede/USB seguem atualizacao historica com aviso e sem OS automatica.

Esta decisao substitui a abertura conjunta entre tipos diferentes e a proposta
de permitir SO/BIOS/firmware como complementos no tipo de pecas, sem reabrir
CPU+RAM no mesmo tipo, comparadores, ampliacao rastreavel ou evidencia fixa.
Historico preservado em local/analise_json_20261109/historico/antes_separacao_os_por_servico_20261112/.
Nao implementa codigo, migration ou banco; nenhum teste funcional executado.

## Aceite da modelagem6.7 e revisao adicional — 2026-11-12

O responsavel declarou expressamente: "ok, dou meu aceite no 6.7". Aceito o
desenho discutido de gabinete/coletas/configuracoes/atendimentos/OS, com sete
tabelas novas, separacao das OSs por servico e demais decisoes posteriores.
Registro: local/analise_json_20261109/pacote_aceite_6_7.md. E aceite de desenho,
nao implementacao, teste funcional, QA, aceite final da aplicacao ou resetexecutado.

Na mesma instrucao, pediu documento atributo por atributo das demais tabelas
ainda nao revistas em detalhe nesta remodelagem, citando monitor e alocacoes,
e determinou revisar essas tabelas antes de avancar. Documento em
local/revisao_atributos_demais_tabelas_20261112.md, com seis tabelas existentes.
Etapa7 aguarda essa revisao humana adicional. Nenhuma mudanca dessas tabelas e
aprovada automaticamente pela listagem; decisoes posteriores podem ajustar o
desenho com rastreio. Nao acionar DEV, executar migrations/reset ou contatar
outros chats por esse aceite apenas.

## Retirada da data de compra do monitor e inicio da etapa7 — 2026-11-12

Responsavel aprovou retirar data_compra/purchase_date tambem do monitor, apos
ler o documento de atributos, e determinou seguir a etapa7. A retirada anterior
do gabinete permanece; agora nenhum dos dois modelos finais conserva o campo.
Isso substitui especificamente a orientacao de separar o campo do mixin para
preserva-lo emMonitor. Na futura entregaDEV, remover mapeamento doITAssetMixin,
leitura/escrita/formularios/testes dependentes e colunas por migration nova,
preservando revisoes historicas. Nao executar DROP isolado com ORM antigo.

Autorizado avancar a conciliacao tecnica; superada a espera pela revisao extra
antes da etapa7. Nao inferir aprovacao de novas alteracoes dos outros atributos
ou autorizar DEV/banco/reset/commit por essa mudanca documental. Plano em
local/analise_json_20261109/etapa7_conciliacao_e_migrations.md. Codigo atual ainda
possui o campo; retirada do desenho nao significa implementacao.

## Primeira entrega com migration — retorno ao plano revisado, 2026-11-12

Responsavel determinou retirar a proposta posterior de adiar a migration e
seguir a primeira fatia como revisada por03/05: remover data de compra de
gabinete/monitor no codigo, telas, testes e colunas por nova migration na mesma
entrega. A preocupacao de usar poucas migrations nao deve desviar a ordem
aprovada das etapas8,9,10 e seguintes. Nao deixar delta intencional dessas duas
colunas como alternativa dessa tarefa. Versoes/proposta anterior preservadas.

Etapa8 delimita a tarefa e criterios; etapa9 trata dependencias pertinentes;
etapa10 e implementacao peloDEV com verificacoes. Nao significa implementacao
peloTechLead, envio automatico a outros chats ou reset do banco atual.
Especificacao: local/analise_json_20261109/etapa8_primeira_entrega_data_compra.md.

## Aceite por liberação conjunta QA/Reviewer — 2026-11-15

O responsável definiu que a entrega no escopo autorizado recebe aceite quando
QA e Code Reviewer concluem favoravelmente sobre a mesma versão, sem erros ou
correções obrigatórias pendentes. Tech Lead consolida e registra sem pedir outra
confirmação humana. Erro impede aceite até correção e revalidação pertinentes.
Parecer parcial, teste DEV verde ou revisão só do escopo não são liberação final.

Substitui a exigência anterior de perguntar ao responsável após os dois
pareceres. Novas regras/prioridades e ampliação do escopo continuam dependentes
da decisão humana; demais limites de autorização permanecem. Aplicada à10.6:
QA e revisão finais já conferidos sem achados acionáveis, aceite registrado.

## Integração local Telemetry e novas amostras — 2026-11-16

O responsável forneceu cinco relatórios nativos recentes e pediu compará-los ao
modelo/pedidos, além de preparar o recebimento para instalação futura no IFRS.
Trouxe informação posterior do colega: no cenário local não usará Firebase;
servidor do Telemetry guarda relatórios em SQLite e há canal MQTT/TLS/cadastro
de máquinas. A interface desse servidor PARA o Inventaris ainda não foi definida.
Não inferir que MQTT usado entre computador e servidor também é nosso canal,
nem que SQLite é banco de rede ou substitui PostgreSQL do Inventaris.

O recebimento deve permanecer independente de transporte: importação manual e
adaptador futuro entregam JSON ao mesmo parser/validador/recibo/idempotência.
Não instalar/configurar PC institucional, ligar banco externo ou criar cliente
MQTT/SQLite nesta preparação. Endereço, porta e autenticação da integração futura
ficam configuráveis no adaptador; não fixar IP/porta em regra de negócio. Etapa17
passa a considerar o cenário local, com interface/autenticação/retomada a confirmar;
os registros anteriores de Firebase permanecem como planejamento substituído
nesse cenário, sem exclusão de história ou alegação de integração entregue.

As cinco amostras já incluem patrimônio textual, ID de sessão, timestamp com fuso,
origem live_usb e perfil com_carga em campos nativos; não comprovam entrega da
view final. Total de slots e socket continuam pedidos ausentes. Fabricante NVMe
ausente e Secure Boot indisponível/vazio exigem conciliação, sem inventar valores
ou relaxar comparadores por conveniência. Fabricante/modelo manual do gabinete e
fonte continuam sob regras de cadastro; não transferidos ao produtor por ausência.
Detalhes e evidências privadas: local/analise_telemetry_20261116/relatorio_comparacao.md.

## Secure Boot indisponível preservado — 2026-11-16

O responsável aprovou preservar no histórico a impossibilidade de consultar
Secure Boot, sem comparar esse resultado, alterar/apagar o último estado conhecido
ou notificar mudança por essa indisponibilidade. Pediu expressamente registrar
a regra nos pedidos ao Telemetry e manter Secure Boot na coleta/view.

View de consulta indisponível representa disponibilidade false e estado null,
com contexto/motivo/código quando disponíveis; não converter vazio ou consulta
indisponível em DESATIVADO. Estado conhecido continua ATIVADO/DESATIVADO e sujeito
à validação de comparador obrigatório quando reportado. Essa regra condicional
substitui a recusa da coleta apenas por ausência de estado nessa consulta
explicitamente indisponível, sem relaxar demais comparadores ou inventar valores.
Recepção registra a observação; processamento posterior preserva a referência
do último estado conhecido. Não é autorização para restaurar metadados operacionais
do grupo nativo seguranca ou afirmar que o produtor já implementou a view.

## Repriorizacao da entrega TCC — 18/11/2026

Decisao posterior do responsavel: a entrega funcional e o texto do TCC devem
poder ser concluidos com recebimento por JSON, independentemente de servidor ou
integracao real com VITTAL Telemetry. Etapa17 passa a opcional para esta entrega;
se nao couber, permanece desenvolvimento posterior. Nao e integracao implementada
nem permissao para afirmar sincronizacao automatica no texto/demonstracao. Se o
conector for incorporado antes da entrega, deve ser validado e refletido no texto.
Isso substitui exigencias antigas de manter integracao/Firebase obrigatorios no
recorte imediato; processamentoJSON, inventario e manutencao continuam no escopo.

Ordem de execucao depois13.3:14finalizacaoOS/fonte→16descarte→18autenticacao→
19indicadores→20validacao/apresentacao.15frontend emparalelo, sobre contratos
backend estaveis, com integracao e validacao antes da demonstracao;21texto tambem
emparalelo. Preservar numeros/IDs dos criterios para rastreabilidade. Backend de
descarte nao depende das telas finais. Usuario pretende criar chatfrontend;
esta decisao nao cria chat nem autoriza um frontend a redefinir regras/backend.

Google institucional continua preferencial, com viabilidade a conferir. Nao ha
dependencia tecnica dele em relacao aTelemetry. Politica efetiva doIF ainda nao
foi verificada; nao presumir bloqueio ou inventar justificativa institucional.
Codigo por email foi citado como alternativa possivel, ainda sem modelagem ou
aprovacao de substituicao. Mudar autenticacao exige decisao especifica de
comportamento/escopo, nao equivalencia de complexidade. Perfil/atividade e
permissoes do Inventaris permanecem obrigatorios qualquer que seja o login.

### Ajuste posterior do recorte da entrega

Em 18/11/2026, o responsavel adiou as etapas 17 (integracao Telemetry) e 18
(ativacao e validacao do login institucional) para depois do recorte principal.
O backend Google foi validado com provedor controlado e continua disponivel para
retomada, com aceite e prova real no IFRS pendentes. A entrega e a demonstracao
podem seguir com importacao JSON e senha local.

A ordem restante e concluir os indicadores da etapa 19 no backend, completar
as telas da etapa 15, validar e preparar a demonstracao na etapa 20, e fechar a
versao do texto do Bloco 21 para revisao do professor. O texto pode receber
as integracoes posteriormente, conforme as evidencias verificadas.

### Ordem de fechamento revisada em 19/11/2026

O responsável priorizou concluir as telas operacionais da etapa 15 e testar o
conjunto com o backend antes dos indicadores. O uso local da versão atual
pode começar de imediato. Após fechar a etapa 15, a primeira validação
integrada da etapa 20 cobre os fluxos operacionais em PostgreSQL descartável,
com JSON e senha local. Em seguida, triar as decisões em espera e corrigir os
bloqueios operacionais. Depois vêm indicadores da etapa 19 e pacote 4 de telas.
A rodada complementar cobre o painel e as regressões afetadas na versão final.

## Consulta pública de chamado por protocolo — 18/11/2026

O responsável aprovou a exibição de somente três campos na consulta pública por
protocolo: número do protocolo, situação e data de abertura. Nome, e-mail,
descrição, localização, identificadores dos equipamentos e detalhes do
atendimento ficam na área interna, conforme as permissões existentes.

No recorte público, o servidor entrega apenas os três campos aprovados. Essa
decisão cobre a consulta por protocolo (B8.07/F8.06). As demais superfícies da
política de acesso continuam no B15.01. Implementação e validação pendentes.

## Polimento operacional — retenção e histórico — 20/11/2026

O responsável aprovou o plano do pacote 1. O laboratório pode ser desativado e
seu cadastro deve ser preservado. A retirada de uso de estação sempre ocorre por
arquivamento, inclusive quando a estação nunca foi utilizada. A proteção contra
exclusão física também abrange gabinetes e monitores, inclusive sem histórico.
O descarte de gabinete e monitor segue o fluxo de descarte de ativos.

Cada entrada e retirada de gabinete ou monitor conserva autor, data, motivo,
observação e contexto do local à época, quando registrados. Informações de
eventos antigos que se perderam devem ser identificadas como ausentes.
As consultas históricas por local usam o contexto do atendimento, incluindo o
complemento registrado quando houver, e o período segue a data de conclusão ou,
na ausência dela, a data de registro. O histórico conserva a política de acesso
aprovada.

O descarte de componentes (B14.06/F14.05) foi adiado pelo responsável. Os
efeitos operacionais de arquivamento e desativação foram fechados no aceite do
pacote 2, abaixo. Implementação e validação do pacote 1 permanecem pendentes.

## Polimento operacional — chamado pelo mapa e aviso de coleta — 20/11/2026

Na abertura pública, o usuário entra no mapa de um laboratório e navega pelas
estações daquele laboratório. O chamado de estação usa a estação escolhida. O
chamado de gabinete ou monitor usa o equipamento vinculado naquela estação.
O formulário exibe o alvo fixado pela navegação. O chamado de laboratório pode
ser aberto no próprio mapa. A interface não oferece seletores independentes
para montar laboratório, estação e ativo.

O backend confere a coerência do contexto selecionado e o vínculo atual no
momento do envio. Se o equipamento mudou depois de abrir o formulário, o
sistema informa a mudança e devolve o usuário ao contexto de seleção, sem
trocar silenciosamente o alvo. Campos alheios ao escopo selecionado não alteram
o alvo persistido. Rastro: B8.06, B8.10 e F8.05.

Para mudanças de coleta que seguem apenas pelo histórico e aviso, o Tech Lead
definiu uma faixa informativa na área técnica, ao exibir o resultado do
processamento. A faixa resume os grupos que mudaram e direciona aos detalhes
da coleta. Mudanças da mesma coleta aparecem juntas. O histórico preserva os
detalhes. O aviso é interno à interface, sem envio de e-mail e sem criação de
OS por esses grupos. Rastro: B12.08. Implementação do ajuste e revalidação
ficam no polimento.

## Polimento operacional — aceite do plano do pacote 2 — 20/11/2026

Toda OS de gabinete ou monitor, aberta diretamente ou originada de chamado
(esclarecimento P-03 de 22/11/2026), exige, para concluir, um atendimento
registrado para o próprio ativo. Uma OS de laboratório ou estação
pode registrar serviço de infraestrutura sem associar equipamento. Quando
houver atendimento a equipamento, o histórico guarda o alvo e o local à época.

Para arquivar estação, retirar ou realocar primeiro os ativos nela vinculados.
Em laboratório inativo ou estação arquivada, bloquear novas alocações e novos
chamados naquele local. Preservar a retirada de ativos, a consulta ao histórico
e a conclusão de OSs já abertas conforme as regras do serviço. Rastro: B2.06,
B3.05, B9.08 e a parte de inatividade de B9.10.

Uma troca física por CPU de mesmo fabricante e modelo é registrada manualmente
na OS, com relato, autoria, data e vínculo no histórico do gabinete. O modelo
confirmado continua igual. O responsável adiou serviço dedicado, código novo e
qualquer automação específica para esse caso.

O responsável aprovou o plano de chamados, OS e coletas. A implementação e a
revalidação dos critérios do pacote seguem no polimento.

## Polimento operacional — aceite do plano do pacote 3 — 20/11/2026

O responsável aprovou usar o mesmo limite de texto para o modelo da fonte no
cadastro do gabinete e na OS de fonte, aproveitando o limite existente no
cadastro. O limite do texto é distinto da validação da potência em watts.

As bases de trabalho e demonstração serão preservadas. Um fluxo especial para
a primeira configuração de gabinete legado só deve ser definido se for
identificado um cadastro sem configuração confirmada que precise continuar em
uso. A preservação da base segue mesmo quando o fluxo especial for dispensável.

Na edição cadastral de monitor, somente o modelo pode ser corrigido após o
cadastro. Os demais dados exibidos ficam disponíveis para consulta. Reparos
são registrados na OS. A substituição do monitor inteiro segue o fluxo de
movimentação de ativos. O responsável optou por usar a edição cadastral sem
tabela nova de auditoria. Rastro: B5.05/B5.06.

O responsável aprovou o plano de permissões, cadastros e validações.
Implementação e revalidação seguem no polimento.

## Polimento operacional — aceite do plano do pacote 4 — 20/11/2026

Nas listas de tipos de serviço, chamados e OS, os filtros disponíveis na
tela definem os parâmetros aceitos. Campo reconhecido em branco limpa seu
filtro. Entrada inválida, desconhecida ou repetida recebe erro em português
com o formulário disponível para correção. Uma busca válida sem resultado
exibe o estado vazio. A lista geral de OS usa situação. A ficha do chamado
mantém sua consulta de OSs.

Para B18.08, o responsável aceitou 300 ativos disponíveis, 1.000 chamados e
1.000 OS como massa sintética de referência e P95 de até um segundo por
listagem ou seletor no ambiente local identificado. O QA compara com uma
massa menor e documenta o crescimento das consultas. Otimizações dependem
dos problemas demonstrados. O painel tem medição própria.

Os quatro planos de polimento têm aceite. A revisão consolidada, a
implementação e a revalidação do núcleo seguem pendentes.

## Solicitação de conta institucional — 20/11/2026

Na configuração institucional prevista antes da apresentação, professores e
técnicos solicitam a própria conta com e-mail institucional. O perfil
solicitado fica sujeito à aprovação do coordenador antes de liberar acesso
interno. A verificação do e-mail e a elegibilidade do perfil são etapas
distintas. Alunos informam e-mail no chamado público para o contato e o
protocolo, sem cadastro de conta interna.

Até a entrega desse fluxo, vale a criação administrativa pelo coordenador.
Nos serviços atuais, preservar os comandos administrativos de terminal como
caminhos explícitos. A solicitação institucional entra na etapa 18 e não
faz parte da leva 1 do polimento. Domínios e vínculo institucional seguem
em B16.01, e associação com contas existentes em B16.03.

## Estação como posição física fixa — 20/11/2026

Uma estação representa um posto físico dentro de um laboratório, inclusive
quando dois postos compartilham uma mesa. Infraestrutura daquele posto,
como tomada, rede ou parte da mesa, pode motivar chamado de estação. Um
gabinete ou monitor pode ser trocado de posto mantendo a identidade da estação.

Criar e arquivar estações são operações normais. A edição comum não deve
renomear a estação, trocar seu laboratório ou permitir editar a posição
calculada. Esta clarificação preserva as referências de movimentação por
estação e laboratório. A captura adicional de rótulos do local a cada
entrada e retirada fica fora da leva 1. A exigência de preservar autor,
data, motivo, observação e referências de cada movimento continua vigente.

## Fechamento da Etapa 20 — decisões do responsável — 22/11/2026

O responsável aprovou, em conversa com o Tech Lead, as decisões abaixo.
Substituem trechos anteriores que as tratavam como abertas.

- P-01: não se reativa estação enquanto o laboratório dela estiver inativo.
  Abrir OS avulsa em local inativo continua permitido, para manutenção.
- P-02 (reatribuição do chamado e dono da OS): adiada pelo responsável. O
  comportamento atual permanece, sem implementação nesta etapa.
- P-03: a exigência de atendimento do próprio ativo vale para toda OS de gabinete
  ou monitor, inclusive a originada de chamado.
- P-04: o último coordenador ativo não pode ser rebaixado nem desativado. Isso
  substitui a pendência registrada em "Identidade e acesso".
- P-05: datas públicas e filtros de período usam o dia local (horário de Brasília);
  o armazenamento permanece em UTC.
- P-06: o comando `auth criar-coordenador-inicial` não tem senha no código e é
  recusado em produção. Em instalação real, o primeiro coordenador é criado com
  `auth criar-usuario`, perfil COORDENADOR e senha definidos por quem instala.
- Reenvio de coleta após recusa: já decidido (nova execução com outro identificador
  abre nova solicitação; o mesmo envio não reabre). O código segue a decisão. O
  teste antigo que esperava o contrário está defasado e cabe ao QA atualizá-lo.
- Mensagens ao usuário em português. O código usa nomes em inglês (cerca de 96%
  dos nomes, medição aproximada); o português fica no banco e na tela.
- Telas que mostram "Usuário N" devem mostrar o nome (N-05).
- Banco de teste: o QA pode zerar e recriar o banco de teste a cada rodada, pelas
  migrations, em PostgreSQL com a mesma configuração do ambiente de demonstração,
  e mede o desempenho nele. O banco descartável não é o de trabalho ou demonstração.
- Referência de volume e desempenho do pacote 4 (300 ativos, 1.000 chamados,
  1.000 OS, P95 até 1 s): medida pelo QA em 21/11 com maior P95 de 173,5 ms em 27
  rotas, sem índice novo. Isso fecha N-02 no escopo medido.

Pendências conhecidas depois da entrega do DEV: o histórico do gabinete ainda
exibe hora em UTC, enquanto o filtro vale o dia local; e criar estação em
laboratório inativo ainda é permitido. Ambos são de gravidade baixa e ficam a
critério do responsável.
