# Relatório DEV — correções para fechar a Etapa 20

Papel: DEV. Nada foi executado (testes, aplicação, navegador, HTTP, migrations). Conferência
estática: leitura do diff, `ast.parse` dos `.py` alterados, compilação sintática dos templates
alterados com o Jinja da `.venv` (sem renderizar) e verificação de finais de linha (nenhum arquivo
ficou misto). Sem commit, push, reset, troca de branch ou migration. Bases preservadas intocadas.
Decisões, diagramas, checklists e `tests/` não foram editados.

## 1. Identidade do candidato

- Raiz Git `vittal-inventaris/`, branch `codex/correcoes-revisao`.
- **HEAD `c0630719b1ee1e1a7f1626d4b1f63f91bc4ddcd8`** ("salva estado atual", que já contém as levas 1 a 3).
  O diff desta entrega é só a árvore de trabalho sobre esse HEAD.
- **33 arquivos alterados, nenhum arquivo novo** (só edições), sem migration.
  Lista: `git status --short`. SHA-256 resumido dos arquivos alterados (caminho + conteúdo, ordem alfabética):
  `65554036918858d0` (32 arquivos no momento do cálculo; `computer_case_history_service.py` foi
  alterado depois, o QA e o Reviewer devem recalcular a partir do `git status`).
- Head do Alembic permanece `b7c8d9e0f1a2`.

Arquivos alterados:
- Controllers: `asset_allocation`, `auth`, `computer_case`, `internal_work`, `laboratory`, `monitor`,
  `problem_type`, `public_ticket`, `registration`, `service_order`, `ticket`, `usuario`, `workstation`.
- Services: `collection_processing`, `computer_case_history`, `inventory`, `problem_type`,
  `registration`, `ticket`, `usuario`.
- Repositories: `registration`, `service_order`, `ticket`, `workstation`.
- Outros: `app/commands/auth_commands.py`, `app/domain/field_limits.py`.
- Templates: `collections/_processing.html`, `collections/list.html`, `registrations/detail.html`,
  `registrations/list.html`, `service_orders/list.html`, `tickets/list.html`, `workstations/list.html`.

## 2. Resultado por achado dos nove itens

**1. R-07 — chamado × desativação/arquivamento (corrigido).** `TicketService._resolve_context` agora
trava com `FOR SHARE` a estação (`WorkstationRepository.lock_for_share`, novo) e o laboratório
(`lock_for_share`) antes de checar `active`, com `populate_existing`. Ordem de travas: ativo → estação →
laboratório, como a alocação. Escopo gabinete/monitor mantém a trava de escrita da estação já existente.
Desativação (`FOR UPDATE` no laboratório) e arquivamento (trava da estação) esperam o chamado em andamento;
se já tinham sido confirmados, a releitura enxerga `active=false` e o chamado é recusado sem gravar.
Os quatro escopos e a coerência laboratório/estação/ativo continuam validados como antes.

**2. R-06 / N-09 — limites de texto (corrigido).** Limites novos em `field_limits.py`. Laboratório
(código 80, nome 160, pavilhão 80) e estação (código 80) usam `_checked_text` com `AssetFieldError`
(mensagem em português que nomeia o campo), na criação e na edição do laboratório. Usuário: nome 120 e
e-mail 255 (`UsuarioService`, criar e atualizar). Chamado público: nome do solicitante 160, e-mail
255 (rejeitado como e-mail inválido), NUL e *surrogates* recusados; a tela pública mapeia a nova
mensagem de nome longo ao campo. Tipo de serviço: nome 160 em criar e editar (`_checked_name`).
Os dados voltam ao formulário (as telas já reexibiam `request.form`); a mensagem nomeia o campo; HTTP 400,
sem 500. Mensagens de campo obrigatório mudaram de "X is required." para "Campo: campo obrigatório."

**3. R-01 — coletas em espera (corrigido).** Solicitação aprovada: a tabela ganhou a coluna
**Diagnóstico** (último diagnóstico de falha gravado da coleta, `RegistrationRepository.last_failures`)
e, se houver espera, o botão **Retomar esperas** (`POST /registrations/<id>/resume-waits`, CSRF, mesma
permissão `can_manage_registrations`). A ação chama `forward_waiting_collections`, que só toca o que
ainda está `AGUARDANDO_CADASTRO`, na ordem de coleta, idempotente; não recria gabinete, coleta,
configuração, evidência nem OS. Retomada individual preservada. `forward_waiting_collections` agora
recusa solicitação que não esteja APROVADA (`RegistrationConflict`; na tela a rota `resume-waits` mostra a mensagem e redireciona com 302, sem 409). Mensagens do controller alinhadas ao
caminho existente (R-09: docstring corrigida).

**4. R-04 — seletor de evidências (corrigido).** As regras de `human_link` para o atendimento escolhido
foram extraídas, sem alterar o comportamento, para `check_link_target` (sem escrita; só simula em cópias).
`human_link` e o seletor usam a mesma função. `eligible_attendances` agora devolve `{partição: [opções]}`
e oferece apenas atendimento que o backend aceitaria para aquela partição e aqueles componentes
(gabinete, comportamento, aberto, OS não terminal, continuidade comprovada, partição, classificação,
anterioridade da coleta, intervenção). Diferença só de CPU não oferece OS de sistema operacional. Vínculo
incompatível enviado direto ao backend continua recusado. Limitação conhecida: a verificação por
configuração sucessora (`approved_origin_chain`, nível da coleta e não do atendimento) não é repetida no
seletor; se falhar, o backend recusa tudo e a tela ainda oferece opções.

**5. R-03 / R-05 — filtros e mensagens (corrigido; R-05 em parte).** Chamados e OS passam ao template
o valor canônico aplicado (`selected_scope`, `selected_status`); `?status=aberto` marca "Aberto".
Mensagens: `internal_work._WORK_MESSAGES` ganhou 109 traduções (inventário, chamado, OS, atendimento,
coleta, tipo de serviço, autorização, transação) e `work_message` traduz prefixos com motivo. Os
controllers de laboratório, estação, monitor, gabinete, tipo de serviço, usuário e alocação passam os
erros por `work_message`. Mensagens de sucesso dos mesmos controllers estão em português; "Awaiting…"
já tinha sido traduzida na leva 3. **Resto:** mensagens de `ValueError` fora dos fluxos alterados e as
que montam texto dinâmico não foram varridas; o QA deve percorrer as recusas e registrar o que ainda
aparecer em inglês. Acesso negado: respostas 403/404 vêm de `abort`, não foram alteradas.

**6. R-08 / N-01 — login (corrigido).** `auth criar-coordenador-inicial` não tem mais senha no código:
exige `--senha` (prompt oculto com confirmação) ou a variável `VITTAL_COORDENADOR_INICIAL_SENHA`, e
**recusa execução com `ENV=production`**, indicando `auth criar-usuario`. `_is_safe_next` aceita só
caminho interno: um `/` seguido de caractere que não seja `/` nem barra invertida, sem controles, sem
barra invertida em qualquer posição, sem `/%5c` ou `/%2f` no início. Acesso administrativo autorizado
preservado (`criar-usuario`, login e perfis inalterados). Nenhuma credencial aparece neste relatório.

**7. B18.08 — seletor de alocação (corrigido; remedição com o QA).** `list_available_computer_cases` e
`list_available_monitors` trocaram uma consulta por ativo por duas consultas em conjunto
(`list_active_*_ids` e `disposed_ids`); mesma elegibilidade, mesma apresentação. A lista de OS e a de
chamados carregam em lote ticket, técnico, laboratório, estação, gabinete e monitor (`selectinload`),
no lugar de uma consulta por linha e relação. **Nenhum índice foi criado.** O QA deve repetir a medição com a massa
acordada (300 ativos disponíveis, 1.000 chamados, 1.000 OS), registrar o volume exato, as consultas SQL e
o P95 do seletor e de `/service-orders` (e `/tickets`); meta P95 ≤ 1 s. Índices só se a medição justificar
(N-02 segue como hipótese a verificar com `EXPLAIN`).

**8. R-11 — filas de 100 (corrigido).** `/registrations`: lista **todas as solicitações pendentes** mais as
100 decididas mais recentes, ordenadas como antes. Recibos aguardando encaminhamento: mais antigos
primeiro, 100 por página, `?pagina=N` (único parâmetro aceito; inválido ou repetido → 400), com links
Anterior/Próxima. A fila `/collections/pending` já era paginada e a tela de recibos agora aponta para ela.

**9. R-13 — diagnóstico indevido (corrigido).** `CollectionProcessingService._process_admitted` relança
`PermissionError` antes de gravar `PROCESSING_FAILURE`. Falhas reais continuam produzindo o diagnóstico.

## 3. Destino de cada item dos pareceres

| Item | Destino |
|---|---|
| R-01, R-03, R-04, R-06, R-07, R-11, R-13, N-01, N-09 | Corrigidos (seção 2). |
| R-05 | Corrigido nos fluxos alterados; varredura do restante é **hipótese a verificar pelo QA**. |
| R-08 | Comando corrigido. `docker-compose.yml` ainda assume `development` (e N-18/`.env.example`): **decisão de implantação, B20**, não alterado. |
| R-09 | Docstring de `forward_waiting_collections` corrigida. Remoção do código sem chamador (lista do relatório) e `FUTURE_STATUS_NOTE`: **decisão do 01**, não removido para não ampliar o escopo. |
| R-12 / N-12 / N-14 | N+1 do seletor e das listas corrigidos; restante (`completion_options`, `lock_graph`, `search_history` em Python, `decisions`/`review_queue`) é **hipótese a medir**. |
| R-14 | `set_problem_type_status` agora captura `ValueError`; `active` repetido responde 400; `fim=9999-12-31` do histórico do gabinete deixa de ser recusado; "só `target_type`" já era informativo e cai. Contrato estrito nas demais telas fica como **decisão registrada (limitada às três listas)**. |
| R-02 | Coberto pela execução do QA (aprovado, `qa_etapa20_integrado`); reteste na versão final. |
| R-10, P-05 | **Decisão de produto** (fuso dos filtros e da data pública). |
| R-15 | **Hipótese a verificar** (criação simultânea de estações, duplicidade de código sem tradução, laboratório inativo). |
| R-16 (P-01 a P-04, P-06) | **Decisões de produto**, sem implementação. |
| R-17, N-03 | **Decisão do Tech Lead** (versionar migrations; ponto de partida da massa legada). |
| N-02, N-17 | **Hipótese a verificar** (EXPLAIN); índice só se a medição justificar. |
| N-04, N-13 (comentários) | Não corrigido; baixo impacto, sem regra vigente. Proposta: atualizar docstrings na próxima rodada. |
| N-05, N-13 (autoria como número) | Não corrigido; baixa, sem regra vigente que o exija. **Decisão do 01** se entra nesta leva. |
| N-06 | Não corrigido (ramo quase morto de `base.html`); **decisão do 01**. |
| N-07 | Corrigido na lista de estações: "Arquivada" e botão "Arquivar" (laboratório continua "Desativar"). |
| N-08, N-18 | **Decisão de implantação (B20)**. |
| N-10 | Etapa 18; **fora do escopo**. |
| N-16 | **Decisão de produto** com o produtor do JSON. |

Adiamentos preservados: descarte de peças, serviço dedicado de CPU idêntica, caso legado, notificações
externas. Nenhum foi reaberto.

## 4. Pontos para o QA (execução) e o Reviewer

- Testes e fixtures defasados que esta entrega altera (o QA atualiza conforme a regra vigente):
  mensagens traduzidas (laboratório, estação, usuário, chamado, tipo de serviço, "obrigatório"),
  retorno de `RegistrationService.list_requests` (agora 3 valores), `eligible_attendances` (agora dicionário
  por partição), `auth criar-coordenador-inicial` (exige senha) e testes que chamavam o comando sem senha.
- Cenários prioritários: (a) R-07 com interleaving determinístico para laboratório, estação, gabinete e monitor;
  (b) limites 81/161/256 em todos os campos citados, na criação e na edição, com dados preservados;
  (c) R-01: falha geral, **Retomar esperas**, repetir o POST, técnico inativo (403), solicitação não aprovada (409);
  (d) R-04: CPU só → sem OS de SO; POST manipulado ainda recusado; (e) R-03 com `?status=aberto` e
  `?scope=laboratory`; (f) `next` com `/\x`, `//x`, `/%5Cx`, `/ok`; (g) coordenador inicial: sem senha → pede,
  produção → recusa; (h) R-11 com mais de 100 pendentes e `?pagina=`; (i) R-13: técnico inativo não gera tentativa;
  (j) B18.08 com contagem de SQL; (k) regressão da recusa por permissão em toda coleta.
- Para o Reviewer: `check_link_target` (extração, equivalência com a versão anterior de `human_link`),
  ordem de travas em `_resolve_context`, `selectinload`, e a nova rota `resume-waits`.
- Não executei nada; todas as provas acima faltam.

## 5. Decisões a devolver ao 01

1. `docker-compose.yml`/`.env.example` deixam de assumir `development`? (implantação, B20)
2. Remover o código sem chamador listado em R-09?
3. Incluir N-05 (nomes no lugar de números de usuário) e N-06 nesta leva?
4. Fuso dos filtros de período e da data pública (R-10).

## 6. Ajustes após o parecer parcial do Reviewer

- **C-01:** `eligible_attendances` oferece o atendimento se o conjunto de componentes da partição ou ao menos
  um componente isolado for aceito por `check_link_target`; o texto do seletor foi ajustado.
- **C-03:** contrato esclarecido na seção 2 (flash + 302 na rota `resume-waits`).
- **C-04:** a senha do coordenador inicial só é pedida depois da recusa em produção.
- **C-05:** nome de usuário e de tipo de serviço recusam também *surrogates*.
- **C-06:** o diagnóstico exibido na solicitação passa por `work_message`; foram acrescentadas as traduções das
  mensagens de `ProcessingConflict`.
- **C-02:** segue como hipótese de custo; o QA deve contar o SQL do detalhe da coleta.

## 7. Ajustes após o reteste do QA (selo ab5df4ff8fba6d19)

- **NameError em `check_link_target`:** o import local de `ServiceOrderAttendanceService` foi levado para dentro da função (o QA e o Reviewer já reconferiram).
- **R-05 residual:**
  - Novo `app/controllers/error_pages.py`, registrado em `register_controllers`: páginas padrão 400, 403, 404 e 405 em português, preservando o código de status e o cabeçalho `Allow`. Os handlers de blueprint (404 público de chamado, 413 de upload) têm precedência.
  - Tipo de serviço: comportamento inválido agora diz "Selecione um comportamento de serviço válido." e a faixa de código fora do escopo fala em português.
- **Observação do QA (comparação INDETERMINADA):** o seletor oferece a OS e o backend recusa ao confirmar. É a limitação já descrita na seção 2, item 4; não foi alterada.
- **Testes:** o DEV não editou `tests/`. As 17 falhas por mensagem antiga em inglês e as demais seguem para quem o 01 designar.
- Nada foi executado; a verificação foi só estática (`ast.parse`, finais de linha, ausência de NUL).

## 8. Plano do responsável, passo 4 (itens 1 a 7)

Verificação feita só por leitura e `ast.parse`. Nada foi executado: nem testes, nem a aplicação, nem migrations. A única exceção foi uma conta pura do auxiliar de fuso, sem banco, só para conferir que 01h30 UTC cai no dia anterior e que o dia local começa às 03h UTC.

### Item 1. Seletor com comparação indeterminada
1. **O que é:** o seletor de evidência listava uma OS que o backend recusava ao confirmar quando a comparação era indeterminada ou a cadeia da configuração sucessora não se provava. Fica em `collection_processing_service.py`. Classificação: lacuna conhecida, agora corrigida no código.
2. **Proposta:** extrair de `human_link` duas verificações, `check_reference_chain` e `check_comparison_groups`. O backend e o seletor passam a usar as mesmas. O seletor calcula a comparação uma vez e aplica as checagens a cada candidato, além de `require_eligible` do gabinete.
3. **Na aplicação:** antes, o técnico escolhia a OS e recebia recusa. Agora a OS recusável não aparece.
4. **Impacto e prova:** afeta o técnico, com gravidade baixa a média. Sem prova de execução. Se a comparação não puder ser calculada, o seletor fica vazio, que é o comportamento do backend.

### Item 2. Mensagens em inglês
1. **O que é:** o que sobrava de inglês que chega à tela nos quatro arquivos. Os controladores de gabinete e monitor e o serviço de histórico já usavam `work_message` ou texto em português. O inglês vinha dos serviços chamados por eles e do motivo da prova de continuidade, colado depois de um prefixo já traduzido. Classificação: defeito confirmado.
2. **Proposta:** mapa de tradução em `internal_work.py` e tradução do motivo de continuidade (`_CONTINUITY_REASONS`) em `work_message`.
3. **Na aplicação:** o coordenador tenta alocar um monitor já alocado e lê frase em português. Antes, a recusa da continuidade terminava em inglês.
4. **Impacto e prova:** gravidade baixa. Varredura estática de todas as frases em `raise` e de todos os literais dos serviços. **Mensagens traduzidas:**
   - "Map positions must be integers." → "As posições do mapa devem ser números inteiros."
   - "Only unassigned functional computer cases can be assigned." → "Só é possível alocar gabinetes funcionais e desalocados."
   - "Only unassigned functional monitors can be assigned." → "Só é possível alocar monitores funcionais e desalocados."
   - "Continuity requires timezone-aware persisted timestamps." → "A continuidade exige instantes gravados com fuso horário."
   - Nove motivos de continuidade, de "No approved origin chain proves component continuity." a "Approved origin/result chain preserves the requested component and period.".
   Sem prova de execução. Outros serviços fora dos quatro arquivos não foram varridos além do que já estava no mapa.

### Item 3. Padrão seguro
1. **O que é:** `.env.example` e `docker-compose.yml` assumem `FLASK_ENV=development`. Classificação: decisão de produto, resolvida com o aviso.
2. **Opções:** (a) mudar o padrão para `production`: seguro, mas a produção exige chave própria e cookies Secure, então a instalação local em http não loga. (b) manter `development` e avisar. **Recomendada e feita: (b).**
3. **Na aplicação:** quem sobe com os arquivos de exemplo vê no log: "ATENCAO: VITTAL iniciado em modo de DESENVOLVIMENTO...". Os dois arquivos ganharam comentário dizendo para usar `production` em instalação real.
4. **Impacto e prova:** o aviso sai em `create_app`, uma vez por processo, também nos comandos de CLI. O QA deve conferir a saída no log. A condição `configuration.ENV == "development"` não foi executada.

### Item 4. P-01: reativar estação com laboratório inativo
1. **O que é:** `set_workstation_status` reativava a estação mesmo com o laboratório desativado. Fica em `inventory_service.py`. Classificação: defeito confirmado.
2. **Proposta:** ao reativar, depois da trava da estação, travar o laboratório em modo compartilhado (a mesma ordem das alocações) e recusar com "O laboratório desta estação está desativado. Reative o laboratório antes de reativar a estação.". Abrir OS avulsa continua permitido.
3. **Na aplicação:** o coordenador clica em "Reativar" numa estação arquivada de um laboratório desativado e lê a mensagem. Antes, a estação ficava ativa dentro do laboratório desligado.
4. **Impacto e prova:** gravidade média. **Lacuna:** a recusa sai com status HTTP 400, como as outras `ValueError` do controlador. **O estado "estação ativa em laboratório inativo" continua possível** por dois caminhos que o plano não mandou fechar: desativar o laboratório com estações ativas, e `create_workstation` em laboratório inativo. É decisão do responsável.

### Item 5. P-04: último coordenador ativo
1. **O que é:** só a própria desativação era protegida. Rebaixar o único coordenador, ou o outro coordenador o desativar, deixava o sistema sem coordenador. Fica em `usuario_service.py` e `usuario_repository.py`. Classificação: defeito confirmado.
2. **Proposta:** `_proteger_ultimo_coordenador` em `alterar_perfil` (perfil diferente de coordenador) e em `alterar_status_usuario` (desativação). Trava todos os coordenadores com `FOR UPDATE ORDER BY id` (`lock_coordenadores`), recarrega o estado, reconfere o ator e só então conta os outros coordenadores ativos.
3. **Na aplicação:** o único coordenador muda o próprio perfil para técnico e lê "Este é o último coordenador ativo. Cadastre ou ative outro coordenador antes de mudar o perfil deste usuário.". Na corrida entre dois coordenadores que se rebaixam ao mesmo tempo, o segundo espera, o ator já rebaixado recebe 403 e ninguém fica sem coordenador.
4. **Impacto e prova:** gravidade alta, porque bloqueia o cadastro de usuários. Sem prova de execução, e a corrida é só por leitura de código. O QA deve rodar as duas mudanças simultâneas em PostgreSQL. Uma promoção concorrente fora do conjunto travado pode causar só recusa a mais, nunca recusa a menos.

### Item 6. P-05: fuso America/Sao_Paulo
1. **O que é:** a data pública do chamado e os filtros de período usavam UTC. Classificação: defeito confirmado.
2. **Proposta:** novo `app/domain/local_time.py` com `local_date` e `local_day_start_utc`. Usado em `public_ticket_controller.py`, `service_order_attendance_repository.search_history` e `computer_case_history_service._period`. O armazenamento continua em UTC. Sem o banco de fusos instalado (Windows sem `tzdata`), cai para UTC-3 fixo e fica sem horário de verão histórico, anterior a 2019.
3. **Na aplicação:** chamado aberto às 22h aparece com o dia certo. O filtro por um dia traz os eventos da noite desse dia.
4. **Impacto e prova:** gravidade média. **Inconsistência a decidir:** `computer_cases/history.html` ainda mostra a hora do evento em UTC (`%Z`), enquanto o filtro agora vale o dia local. Não alterei o `requirements.txt`. Não testado.

### Item 7. N-05: nome em vez do número
1. **O que é:** telas mostravam "Usuário 7" no lugar do nome. Classificação: defeito confirmado, de apresentação.
2. **Proposta:** função `user_label` em `internal_work.py`, registrada como global do Jinja. Mostra o nome, ou "usuário N" se o registro não existir, ou "-" sem id.
3. **Na aplicação:** a decisão do cadastro mostra "Maria Souza" em vez de "Usuário 7". **Onde:** `registrations/detail.html`; `collections/configuration_history.html` (confirmação e decisão); `collections/review.html` (conferência e decisão); `collections/_processing.html` (definições e ampliações); `service_orders/_attendance_record.html` (complemento de contexto e ações acrescentadas). O campo oculto `checked_by_id` do formulário de revisão não foi alterado.
4. **Impacto e prova:** gravidade baixa. Uma consulta por usuário distinto, resolvida pelo cache da sessão. Não testado.

### Arquivos alterados neste passo
`app/__init__.py`, `app/controllers/__init__.py`, `app/controllers/internal_work.py`, `app/controllers/public_ticket_controller.py`, `app/domain/local_time.py` (novo), `app/repositories/service_order_attendance_repository.py`, `app/repositories/usuario_repository.py`, `app/services/collection_processing_service.py`, `app/services/computer_case_history_service.py`, `app/services/inventory_service.py`, `app/services/usuario_service.py`, `.env.example`, `docker-compose.yml`, e os templates `registrations/detail.html`, `collections/configuration_history.html`, `collections/review.html`, `collections/_processing.html` e `service_orders/_attendance_record.html`.

### Cenários para o QA
- Seletor com comparação INDETERMINATE e com sucessor sem prova: a OS não aparece. A associação direta continua recusando.
- Corrida de dois coordenadores (A rebaixa B, B rebaixa A) e de desativação cruzada, em PostgreSQL.
- Único coordenador tentando mudar o próprio perfil ou desativar o outro: recusa com a mensagem.
- Reativar estação com laboratório inativo; reativar com laboratório ativo; desativar o laboratório durante a reativação.
- Chamado criado entre 21h e 24h locais: data pública correta. Filtros de histórico e de OS com evento às 22h locais.
- Aviso de modo de desenvolvimento no log de subida, e ausência em `production` e `testing`.
- As telas listadas no item 7, com usuário existente e com usuário sem registro.
- Testes legados que esperam "Usuário N" ou o filtro por dia em UTC vão falhar, e as asserções são de quem o 01 designar.

### Identificação da versão
Raiz Git `vittal-inventaris/`, branch `codex/correcoes-revisao`, HEAD `c0630719b1ee1e1a7f1626d4b1f63f91bc4ddcd8`, mais alterações não confirmadas: 45 arquivos (exceto este relatório), selo provisório `252cfd7b773372a9` (SHA-256 da lista ordenada dos SHA-256 dos arquivos). O QA deve recalcular o próprio selo.

## 9. Entrega curta pedida pelo 01 após o parecer do Reviewer (F-02, F-03, F-04)

Verificação só estática (`ast.parse`). Nada foi executado.

### F-02. Mensagens da revisão de configuração em inglês
1. **O que é:** as rotas `POST /collections/<id>/review/check` e `/review/decide` faziam `flash(str(error))`, então as recusas de `configuration_service` chegavam em inglês. Arquivo: `collection_controller.py`, nas duas rotas. Classificação: defeito confirmado.
2. **Proposta:** trocar por `flash(work_message(error))` e acrescentar as frases ao mapa de `internal_work.py`. **Recomendada e feita.**
3. **Na aplicação:** o técnico decide uma revisão sem informar motivo de recusa. Antes lia "A non-empty rejection reason is required."; agora lê "Informe o motivo da recusa.".
4. **Impacto e prova:** gravidade baixa. **Frases acrescentadas (11):** proposta fixada com campos extras; proposta controlada inválida; recibo sem revisão processada; referência da revisão inconsistente; gabinete sem configuração confirmada; proposta que não confere com o original; conferência não informada; fuso ausente no instante esperado; aprovar ou rejeitar por inteiro; motivo da recusa; período sem observação de origem. Acrescentei também 8 frases de `domain/collection_processing.py`, que podem chegar à mesma tela (versão de comparação desconhecida, metadados, projeção legada, contexto sem identificação, obrigação inválida, partições, classificação que descarta obrigação, comparadores inválidos). Sem prova de execução.

### F-03. Mensagens de `service_rules.py` em inglês
1. **O que é:** as 7 recusas do catálogo de regras de serviço chegavam em inglês na tela de tipo de serviço. Arquivo de origem: `app/domain/service_rules.py`. Classificação: defeito confirmado.
2. **Proposta:** adicionar as 7 ao mapa, sem mudar o arquivo de regras. **Feito.**
3. **Na aplicação:** o coordenador cadastra um tipo de serviço com um par de ação repetido e lê "Par de componente e ação repetido." em vez de "Duplicate component/action pair.".
4. **Impacto e prova:** gravidade baixa. Cada uma das 7 está no mapa com o texto exato do `raise`. Sem prova de execução.

### F-04. Hora do histórico do gabinete em UTC
1. **O que é:** `computer_cases/history.html` mostrava a hora em UTC, enquanto o filtro por dia vale o dia local. Classificação: defeito confirmado, de apresentação.
2. **Proposta:** filtro Jinja `local_time` (novo `local_datetime` em `local_time.py`, registrado em `controllers/__init__.py`), usando o mesmo fuso do filtro. A tela mostra "dd/mm/aaaa hh:mm:ss (horário de Brasília)". O atributo `datetime` do `<time>` continua em UTC. Outras telas não foram alteradas.
3. **Na aplicação:** o evento das 22h locais aparecia como 01h do dia seguinte e saía do filtro do dia anterior. Agora aparece como 22h do dia certo.
4. **Impacto e prova:** gravidade baixa. Sem tzdata, o fuso é UTC-3 fixo. Não testado.

### Fora desta entrega, só registrado
Três outras mensagens do mesmo tipo ainda chegam sem passar por `work_message`: `collection_controller.py` (aviso de ativo descartado ao enviar recibo) e `registration_controller.py` (duas rotas, `route_collection`). Estes dois últimos mostram `str(error)` de `registration_service`. Não foram pedidos e não foram alterados.

### Cenários para o QA
- Decidir revisão sem motivo de recusa, sem escolher ação, com conferência errada e com fuso ausente: todas as mensagens em português.
- Cadastrar tipo de serviço com par repetido, par incompatível, ação sem código, escopo sem gabinete e peça, sistema operacional ou firmware: mensagens em português.
- Histórico do gabinete: evento criado entre 21h e 24h locais aparece com o dia local, e o filtro por esse dia o inclui.
- **Varredura:** procurar mensagens novas em inglês fora do mapa, em todos os `raise` e `flash` que chegam à tela, incluindo os três pontos da seção acima.

### Versão
Branch `codex/correcoes-revisao`, HEAD `c0630719b1ee1e1a7f1626d4b1f63f91bc4ddcd8`, mais 46 arquivos de código alterados (sem `docs/` e `README.md`, que são do Tech Lead). **Selo novo `93c6927109908b2b`**, SHA-256 da lista ordenada dos SHA-256. O QA deve recalcular o próprio selo.

## 10. Os três `flash(str(error))` e a varredura de texto em inglês na tela

Verificação só estática (`ast.parse`, busca por padrões e leitura). Nada foi executado.

### Item A. Os três `flash(str(error))`
1. **O que é:** três mensagens passavam sem `work_message`: `collection_controller.py` (ativo descartado ao enviar recibo) e `registration_controller.py` (`route_collection` e o aviso de encaminhamento das esperas). Classificação: defeito confirmado quanto ao caminho. **Observação:** o texto atual dessas três já é português (vem de `DisposedAssetError` e de `RegistrationConflict`), então hoje não aparece inglês por elas. O caminho estava aberto para uma frase futura.
2. **Proposta:** usar `work_message` nas três. **Feito.** Também nos quatro lugares de `registration_controller.py` que montam `{'mensagem': str(error)}` para a tela de decisão do cadastro (aprovar e recusar).
3. **Na aplicação:** o técnico envia um recibo de um gabinete descartado e lê a frase pelo mapa. Se uma regra nova trouxer inglês, ela passa pelo mesmo mapa.
4. **Impacto e prova:** gravidade baixa. Sem prova de execução.

### Item B. Varredura estática
**Método:** busca por `flash(`, `abort(<status>, ...)`, `description=`, retornos de texto, `str(error)`, variáveis de erro enviadas aos templates e comparação de todo `raise` com o mapa de `internal_work.py`.

1. **`flash(...)`:** 59 chamadas fora do `work_message`. Todas com texto fixo em português, as de criação com valor interpolado, as três acima já tratadas, `asset_allocation_controller.py:210` (já passa por `work_message` na origem) e `collection_controller.py:72` (dicionário de mensagens em português).
2. **`abort(<status>, descrição)`:** nenhuma ocorrência. Todos os `abort` são só com código, e as páginas de erro são as de `error_pages.py`.
3. **Retornos de texto simples:** todos em português (413, 503 de cadastro e recusa).
4. **Telas que mostravam mensagens de serviço e domínio sem passar pelo mapa (encontradas e corrigidas):**
   - **Importação de coleta** (`collections/import.html` e `_errors.html`): `upload_error=str(error)` e `error.mensagem` mostravam as validações do contrato do relatório e da leitura do JSON, todas em inglês. Agora passam por `work_message` (função registrada como global do Jinja). Acrescentei ao mapa as 14 frases de leitura de JSON, as 25 frases do contrato do relatório e a de conflito de identificador de execução.
   - **Raises ainda em inglês fora do mapa, agora traduzidos:** "Controlled review not found.", "Receipt not found.", "An active persisted technician is required.", "Catalogue codes must be distinct and not historical.", prefixo "Incompatible catalogue collision at code N", "Unsupported collection comparison algorithm version.", as duas "lock set changed" de `collection_processing_repository.py`, "Attendance target no longer exists.", "Select explicit planned component/action pairs.", "Invalid explicit action pair.", "Invalid planned flag." e "Invalid executed flag.".
5. **Resto sem alteração, e por quê:**
   - **Códigos técnicos** como `REQUIRED` e `INVALID_JSON` aparecem em `_errors.html` ao lado da mensagem. São códigos, não frases, e não os alterei. Se o responsável os considera "inglês na tela", é uma decisão de produto.
   - Mensagens em português sem acento ("Ja existe usuario...", "Email institucional invalido.", "Senha nao pode ser vazia.", "Faca login...", "Sessao encerrada...") não são inglês, mas estão sem acentuação. Não alterei: estão fora do pedido.
   - A mensagem de continuidade com motivo dinâmico e a de colisão de catálogo passam pelo mecanismo de prefixo.
   - Mensagens que só vão a log ou a corpo de resposta para máquina não foram tocadas.
6. **Limite:** a varredura compara texto fixo. Uma frase montada em tempo de execução que não tenha prefixo no mapa pode escapar. O QA deve procurar isso.

### Cenários para o QA
- Importar JSON inválido (UTF-8 inválido, chave repetida, campo obrigatório ausente, tipo errado, data fora de formato, fuso ausente, texto grande): tela de importação sem frase em inglês.
- Reenviar a mesma execução com conteúdo diferente: aviso em português.
- Enviar recibo de gabinete descartado; aprovar e recusar cadastro com conflito: mensagens em português.
- Etapas de associação com par de ação inválido e com ação prevista, executada e inconsistente.
- Varredura por frases em inglês nas telas internas e na tela de importação, com o texto da tela comparado ao mapa.

### Versão
Branch `codex/correcoes-revisao`, HEAD `c0630719b1ee1e1a7f1626d4b1f63f91bc4ddcd8`, mais 47 arquivos de código alterados (sem `docs/` e `README.md`). **Selo novo `a1e9b00eebe40a4f`**, SHA-256 da lista ordenada dos SHA-256. O QA deve recalcular o próprio selo.

## 11. F-09, F-10 e varredura ampliada de texto vindo de serviço e domínio

Verificação só estática (`ast.parse`, busca, leitura e conferência do mapa por AST). Nada foi executado.

### F-09. Avisos e motivos da coleta em inglês numa tela rotineira
1. **O que é:** `collections/_processing.html` (linhas 34, 35 e 40) imprimia `item.message`, `candidate.motivo` e `item.motivo` direto do contexto gravado. Os avisos de alias do fabricante, de distribuição de discos e de empate de data, e os motivos de candidato e de pendência, saíam em inglês. Classificação: defeito confirmado.
2. **Proposta:** `work_message` nas três linhas. As frases entram no mapa de `internal_work.py`. Os textos gravados no banco não mudam, só a exibição. **Feito.**
3. **Na aplicação:** o técnico abre uma coleta processada de um gabinete com CPU de fabricante sem alias. Antes lia "No alias is registered for a declared manufacturer...". Agora lê o texto em português.
4. **Impacto e prova:** gravidade média, por ser tela de uso rotineiro. Sem prova de execução.

### F-10. Frase que pede o que o usuário não digita
1. **O que é:** "Informe exatamente a conferência da revisão que foi exibida." pedia um token que vai em campos ocultos. Classificação: defeito confirmado, de texto.
2. **Proposta:** trocar a tradução do mapa por "A conferência da revisão mudou ou está incompleta. Atualize a tela e confira de novo." **Feito.**
3. **Na aplicação:** o técnico decide uma revisão com a conferência vencida e lê uma instrução que ele consegue seguir.
4. **Impacto e prova:** gravidade baixa. Sem prova de execução.

### Varredura ampliada: cada ponto achado e como foi fechado
**Método:** busca em todo `app/` por chaves `message`, `mensagem`, `motivo`, `reason`, `ambiguities`, `errors`, `limitations`, chamadas `_error(...)`, `.message`, `item.message`, `error.message`; leitura de todos os templates que imprimem campos desses dicionários; extração por AST dos 22 textos únicos de `collection_comparison._error`; conferência por AST de que cada um está no mapa; segunda passada de literais em inglês em `app/domain` e `app/services`.

| Ponto | Origem | Como foi fechado |
|---|---|---|
| `_processing.html:34` aviso (`item.message`) | `collection_comparison` e `collection_processing_service` | `work_message` e 5 frases no mapa |
| `_processing.html:35` `candidate.motivo` | `candidate()` e continuidade | `work_message`; 3 frases no mapa; motivo de continuidade sozinho passa a sair capitalizado |
| `_processing.html:40` `item.motivo` | pendências de cobertura | `work_message`; 2 frases no mapa |
| 22 frases de `_error(...)` | `collection_comparison.py`, chegam por `_errors.html` e pelos diagnósticos | no mapa; conferido por AST que nenhuma ficou de fora |
| `review.html:18` `result.message` | `configuration_service.finish` | `work_message` por segurança; os textos já eram português |
| Histórico do chamado (`tickets/detail.html:85`) | "Ticket opened.", "Ticket assigned to technician.", "Service order created for ticket." gravados no banco | `work_message` na exibição e 3 frases no mapa. Registros antigos em inglês passam a sair em português |
| Tela de tipo de problema | `STABLE_FIELD_MESSAGE` | no mapa |
| Candidato: "Collection predates...", "Collection is not strictly later..." | `collection_processing_service.py` | no mapa |
| Nome do solicitante e descrição inválida | `ticket_service.py` | no mapa, além do mapeamento já existente no controlador público |

**Já cobertos e conferidos:** `_errors.html`, `upload_error`, `_completion.html` (já usava `work_message`), diagnósticos do cadastro, filtros e erros de campo.

**O que a varredura não cobre:**
- Texto montado em tempo de execução sem prefixo no mapa.
- Textos digitados por usuários (motivos, soluções, descrições), que passam sem alteração por `work_message` e não devem ser traduzidos.
- Os códigos técnicos (`REQUIRED`, `INVALID_JSON`, `CPU_EQUIVALENCE_UNRESOLVED`, estados como `EQUAL`), mantidos por decisão do responsável.
- `limitations` de `collection_comparison.py`: três frases em inglês que **não são impressas** em nenhum template. Ficam como dado interno.
- Mensagens de log, notas de exceção e a docstring interna.
- Frases em português sem acento.
- JavaScript e HTML estático, que não foram varridos.

### Cenários para o QA
- Coleta processada com CPU de fabricante sem alias, com disco que muda de composição e com dois estados no mesmo instante: avisos em português.
- Associação com candidato de OS cuja coleta é anterior à abertura ou não é estritamente posterior à intervenção: motivo em português.
- Pendência de cobertura nova em uma OS: texto em português.
- Decidir revisão com a conferência vencida: nova frase.
- Detalhe de um chamado criado antes desta versão: histórico em português.
- Falha de processamento com relatório inválido: as frases de comparação na lista de problemas, em português.
- **Varredura por inglês na tela** em todas as telas internas, com o texto da tela comparado ao mapa.

### Versão final proposta
Branch `codex/correcoes-revisao`, HEAD `c0630719b1ee1e1a7f1626d4b1f63f91bc4ddcd8`, mais 48 arquivos de código alterados (sem `docs/` e `README.md`). **Selo `2326d27683a24a83`**, SHA-256 da lista ordenada dos SHA-256. O mapa tem 310 chaves, sem duplicadas. O QA deve recalcular o próprio selo.

## 12. F-12: página em português para o erro 500 e para qualquer outro erro HTTP

Verificação só estática (`ast.parse` e leitura). Nada foi executado.

### F-12. Erro 500 com página padrão do Werkzeug em inglês
1. **O que é:** `app/controllers/error_pages.py` tratava só 400, 403, 404 e 405. Numa falha inesperada (500), ou em qualquer outro código HTTP, o usuário via a página padrão em inglês. Classificação: defeito confirmado.
2. **Proposta:** acrescentar o 500 ao mapa de páginas e registrar um tratador genérico para `HTTPException`, que cobre todos os códigos sem texto próprio. **Recomendada e feita.**
   - O 500 faz `db.session.rollback()` antes de renderizar. Se o rollback falhar, registra no log só o tipo do erro e a página sai mesmo assim.
   - O texto é fixo, sem detalhe técnico nem traceback.
   - O traceback continua no log: o Flask o grava antes de chamar o tratador.
   - Em modo debug e em `testing` o Flask re-propaga a exceção antes dos tratadores, então o depurador e as falhas de teste continuam visíveis.
   - Redirecionamentos de rota e códigos sem número não passam pelo tratador (comportamento do Flask).
   - Os tratadores de blueprint (404 público, 413 do envio de coleta) continuam com precedência.
3. **Na aplicação:** uma rota falha com erro de banco. **Antes:** página em inglês "Internal Server Error". **Agora:** "Erro inesperado — Ocorreu um erro inesperado ao processar a solicitação. Tente novamente; se o problema continuar, avise a coordenação.", com o código 500 e link "Voltar ao início". A requisição seguinte usa uma sessão de banco limpa.
4. **Impacto e prova:** afeta qualquer perfil na falha inesperada, com gravidade baixa pela frequência e alta pelo momento em que a tela aparece. Sem prova de execução. Não verifiquei o comportamento do `TrackedSession` do projeto no rollback depois de um erro de commit.

### Não alterado
Os códigos técnicos em maiúsculas (F-11), aceitos e documentados pelo Tech Lead.

### Cenários para o QA
- Forçar um erro interno numa rota: página em português, status 500, sem traceback, sem nome de exceção.
- A requisição seguinte, na mesma aplicação, usa a sessão do banco normalmente.
- O traceback aparece no log do servidor.
- Outro código HTTP sem texto próprio, como 401, 413 fora do envio de coleta ou 429: página genérica em português, com o status preservado.
- 400, 403, 404 e 405: continuam com os textos anteriores, e o 405 mantém o cabeçalho `Allow`.
- Em modo debug e em `testing`, a exceção continua visível.
- Os tratadores de blueprint (404 do chamado público e 413 do envio) seguem valendo.

### Versão final
Branch `codex/correcoes-revisao`, HEAD `c0630719b1ee1e1a7f1626d4b1f63f91bc4ddcd8`, mais 48 arquivos de código alterados (sem `docs/` e `README.md`). **Selo `8793641a2f959bf3`**, SHA-256 da lista ordenada dos SHA-256. Só `app/controllers/error_pages.py` mudou em relação ao selo `2326d27683a24a83`. O QA deve recalcular o próprio selo.

## 13. F-13: cauda em inglês depois de um prefixo traduzido (mesma entrega do F-12)

Verificação só estática. Nada foi executado. **O selo final único desta entrega, com F-12 e F-13, é `386a9de4da0b064e`**, e ele substitui `8793641a2f959bf3`.

### F-13. "(reference collection 12)" na mensagem de empate de instantes
1. **O que é:** `collection_processing_service.py:189` levanta "Equal collection timestamps have divergent or unproven state (reference collection N).". O prefixo estava no mapa, mas `work_message` anexava a cauda sem traduzir, e a tela mostrava "(reference collection 12)". Classificação: defeito confirmado.
2. **Proposta:** a proposta do Reviewer, que adotei: registrar o prefixo mais longo, incluindo " (reference collection ", traduzido como "(coleta de referência ". O prefixo curto antigo ficou depois, para mensagens sem a cauda. **Feito.**
3. **Na aplicação:** o técnico processa uma coleta com o mesmo instante de outra, mas com estado divergente. **Antes:** "Coletas com o mesmo instante têm estado divergente ou não comprovado (reference collection 12)." **Agora:** "...(coleta de referência 12).".
4. **Impacto e prova:** gravidade baixa. Conferi por simulação em Python puro, sem aplicação nem banco, a tradução desta frase e de duas outras que usam prefixo.

### Procura por outras frases montadas com cauda em inglês
**Método:** AST de todo `app/` atrás de f-strings, concatenação com `+`, `%` e `.format` cujas partes fixas tenham palavras em inglês, mais a lista de `raise` dinâmicos.

| Ponto | Situação |
|---|---|
| `collection_processing_service.py:189` (F-13) | fechado, acima |
| `:680` e `:710` ("...continuity is unproven: " + motivo) | já tinham prefixo, e os 9 motivos de continuidade são traduzidos. Ficam fechados |
| `inventory_service.py:824` ("Only unassigned functional {gabinete ou monitor}s can be assigned.") | só dois valores possíveis ("computer case", "monitor"), os dois no mapa com texto exato. Fechado |
| `problem_type_service.py:107` ("Incompatible catalogue collision at code N.") | prefixo no mapa, a cauda é só o número. Fechado |
| `config/settings.py` (6 mensagens de configuração) | erros de inicialização, nunca chegam a uma tela de usuário. **Não alterado** |
| `collection_processing_service.py:149` e `transactions.py:46` | notas de exceção para log. **Não alterado** |

Não há outra frase com cauda em inglês depois de um prefixo traduzido. **Limite:** a busca depende das palavras em inglês que listei. Uma frase montada com vocabulário fora da lista pode escapar.

### Cenários para o QA
- Tudo da seção 12 (500 e demais erros HTTP).
- Processar coleta com o mesmo instante da mais recente e estado divergente: a tela mostra "(coleta de referência N)".
- Varredura por inglês depois de um prefixo traduzido: continuidade, catálogo e empate de instantes.

### Versão final única (F-12 e F-13)
Branch `codex/correcoes-revisao`, HEAD `c0630719b1ee1e1a7f1626d4b1f63f91bc4ddcd8`, mais 48 arquivos de código alterados (sem `docs/` e `README.md`). **Selo `386a9de4da0b064e`**. Mudaram em relação ao selo `2326d27683a24a83` só `app/controllers/error_pages.py` e `app/controllers/internal_work.py`. O QA deve recalcular o próprio selo.

## 14. D1 e D2 do QA, e a varredura de `int()` e `float()` de formulário

Verificação só estática (`ast.parse` e leitura). Nada foi executado. **Selo final: `c0ce8ef977967a6f`.**

### D1. Texto do Python em inglês nas rotas de revisão
1. **O que é:** em `collection_controller.py`, `check_review` e `decide_review` faziam `int()` dos números da conferência dentro do `try` que captura `ValueError`. Com campo vazio ou não numérico, a tela mostrava "invalid literal for int() with base 10: ''". Classificação: defeito confirmado, gravidade baixa.
2. **Proposta:** converter os números fora do `try` principal e, se falhar, responder 400 com "Os dados da conferência estão incompletos. Reabra a revisão e confira de novo.". **Feito**, nas duas rotas, com a frase numa constante.
3. **Na aplicação:** o técnico abre a revisão da coleta 63 com um formulário antigo, sem o campo da conferência, e clica em Decidir. **Antes:** lia a frase do Python. **Agora:** lê a frase em português, e nada é gravado.
4. **Impacto e prova:** só com formulário incompleto ou adulterado. Sem prova de execução. Reprodução sugerida: `POST /collections/<id>/review/decide` com `base_id` vazio ou `abc`, com CSRF válido; esperado: 400 em português.

### D2. Ajuda do filtro dizia "UTC"
1. **O que é:** `computer_cases/history.html:56` dizia "Datas inclusivas em UTC", mas o filtro vale o dia local. Classificação: defeito confirmado, cosmético.
2. **Proposta:** "Datas inclusivas, no horário de Brasília." **Feito.**
3. **Na aplicação:** o técnico filtra o dia 19/11 para achar uma entrada das 22h30. O filtro acertava, e o texto dizia UTC.
4. **Impacto e prova:** gravidade baixa. Sem prova de execução.

### Varredura: `int()` e `float()` de campo de formulário que podem vazar texto do Python
**Método:** busca de todo `int(`, `float(` e `Decimal(` em controladores e serviços, e leitura do contexto de cada um.

| Ponto | Situação |
|---|---|
| `collection_controller.py` (revisão, 2 rotas) | D1, fechado |
| `service_order_controller.py` conclusão da OS (`completion_evidence_*` e o valor escolhido) | vazava via `flash(work_message(exc))`. Agora usa `_form_identity`, com "Os dados do formulário estão incompletos ou inválidos. Recarregue a página e tente de novo." |
| `service_order_controller.py` `executed_<n>` das execuções | mesmo caso, fechado do mesmo jeito |
| `service_order_controller.py` `_form_integer` (quantidades, ids do alvo, ids de contexto e técnico) | vazava. Agora devolve "Informe um número inteiro válido." |
| `collection_controller.py` páginas e `case_id` (3 lugares) | `ValueError` vira `abort(400)`, página genérica em português. Sem vazamento |
| `collection_controller.py` `attendance_id` | validado antes do `int()`, e a mensagem já é em português |
| `registration_controller.py` `pagina` | validado antes do `int()` |
| `asset_allocation_controller.py` (3) e `public_ticket_controller.py` (3) | a exceção é capturada e vira 404, `None` ou recusa com mensagem própria. Sem vazamento |
| `inventory_service.py`, `problem_type_service.py`, `service_order_service.py`, `ticket_service.py`, `service_order_attendance_service.py` | todos capturam o erro do Python e levantam mensagem própria, já no mapa ou em português |

**Rede de segurança:** `work_message` agora reconhece o texto cru das conversões do Python ("invalid literal for int()", "could not convert string to float", "int() argument must be", "float() argument must be" e o texto do `Decimal`) e devolve "Informe um número válido.". Isso cobre qualquer caminho futuro que passe por `work_message`.

**O que a varredura não cobre:** conversões feitas em bibliotecas, e qualquer caminho que mostre `str(error)` sem passar por `work_message` (não achei outro). Não toquei em `planned_pairs` repetido nem no `associate` com componente vazio, que o Tech Lead deixou para análise do Reviewer.

### Cenários para o QA
- `POST /collections/<id>/review/check` e `/review/decide` com campos vazios e com `abc`: 400 em português, nada gravado.
- Concluir uma OS com um campo `completion_evidence_x` ou `executed_x` adulterado: mensagem em português, sem texto do Python.
- Enviar quantidade ou id não numéricos nos formulários de atendimento e de OS: "Informe um número inteiro válido.".
- Tela do histórico do gabinete: ajuda do filtro com "horário de Brasília".
- Varredura por texto do Python ("invalid literal", "could not convert") em todas as telas.

### Versão final
Branch `codex/correcoes-revisao`, HEAD `c0630719b1ee1e1a7f1626d4b1f63f91bc4ddcd8`, mais 48 arquivos de código alterados (sem `docs/` e `README.md`). **Selo `c0ce8ef977967a6f`**. Em relação ao selo `386a9de4da0b064e`, mudaram `app/controllers/collection_controller.py`, `app/controllers/service_order_controller.py`, `app/controllers/internal_work.py` e `app/templates/computer_cases/history.html`. O QA deve recalcular o próprio selo e repetir só o delta.
