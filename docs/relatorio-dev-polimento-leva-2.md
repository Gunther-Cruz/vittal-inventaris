# Relatório DEV — polimento operacional, ajustes da leva 1 e leva 2

Relatório de entrega. Não edita decisões vigentes, diagramas nem checklists. Implementação e validação são estados distintos: nada abaixo foi executado.

## Identidade da árvore e conferência

- Repositório filho `vittal-inventaris`, branch `codex/correcoes-revisao`, HEAD `ac43ba2e8d2f9e84935c6cde6fa728e546eddc8c`, sobre a árvore local com alterações (225 entradas em `git status`). HEAD sozinho não representa a entrega.
- Impressão digital dos 21 arquivos de código centrais desta entrega (concatenação, SHA-256 abreviado): `9dd4a88007172cdb`. Os 21 arquivos são os de código e migration das levas 1 e 2 listados na seção de arquivos, sem templates.
- Conferido estaticamente: leitura do código, análise sintática (`ast.parse`) dos `.py` alterados e revisão visual dos templates. Não foram executados testes, aplicação, navegador, HTTP nem migrations. As bases `vittal_inventaris` e `vittal_demo_20261119` não foram tocadas.
- Atenção a finais de linha: ao normalizar arquivos que eu havia editado, converti por engano uns 50 arquivos de outros chats para CRLF. Reverti 46 deles para LF. Quatro arquivos com maioria de CRLF (`app/controllers/__init__.py`, `app/templates/base.html`, `tests/test_rejected_operations.py`, `tests/test_service_order_structures.py`) ficaram todos em CRLF, e originalmente eram mistos. A diferença é só de espaço em branco.

## Dois ajustes finais da leva 1

**Estação como posto físico fixo.** `InventoryService.update_workstation` aceita só `notes` e `csrf_token`. O campo `code` só é aceito se for igual ao atual. Qualquer outro campo (laboratório, posição) recebe `FIXED_WORKSTATION_MESSAGE`. A tela `workstations/edit.html` exibe código, laboratório e posição como texto e deixa editável apenas a observação. Criação e arquivamento não mudaram. Não foram criados snapshots de rótulos. O histórico continua exibindo o rótulo do cadastro atual, como o próprio texto da tela já declara. O contexto histórico dos atendimentos de OS não foi alterado.

**CLI explícita.** `UsuarioService.cadastrar_usuario` agora exige coordenador ativo e persistido, e a omissão do ator lança `PermissionError`. O novo `provisionar_usuario_administrativo` é o caminho confiável dos dois comandos `auth criar-usuario` e `auth criar-coordenador-inicial`, que passam a chamá-lo. O bootstrap do primeiro coordenador está preservado. As demais exceções de CLI (catálogo de serviços e limpeza de tentativas Google) não mudaram. Movimentação continua sem exceção de CLI.

**Complemento incluído.** Os motivos de movimentação passam a ser validados em até 255 caracteres, com mensagem em português na tela. A conferência estática da leva 1 tinha pedido isso.

## Leva 2 — oito critérios

### B9.07 — concorrência no chamado
- **Lacuna encontrada:** `change_status_by_coordinator` não era transacional, não travava a linha do chamado e partia de um objeto possivelmente defasado. Uma troca de situação do coordenador podia cruzar com assumir ou resolver do técnico.
- **Correção:** `change_status_by_coordinator` virou `@atomic_service_operation`, relê o ator persistido (`require_actor`), trava o chamado com `lock_for_resolution` (o mesmo lock de assumir e resolver) e compara o estado já travado. `assign_ticket` também passou a usar `require_actor`.
- **Preservado:** terminalidade de OS e fechamento independente entre chamado e OS não foram alterados.
- **Prova anterior aproveitável:** duas OS do mesmo chamado em paralelo e as disputas dentro da mesma OS (QA 19/11). CR-04 global continua em triagem.

### B9.08 — OS direta de gabinete ou monitor
- **Correção:** `finish_service_order` exige, para OS cujo alvo é gabinete ou monitor, ao menos um atendimento do próprio ativo da OS. Mensagem: "Registre um atendimento para o próprio ativo da OS antes de concluir."
- **Infraestrutura:** OS de laboratório ou estação continua concluindo sem equipamento. O comportamento não é inventado.
- **Mapa público:** a abertura pelo mapa já fixava o alvo e rejeitava mudança de vínculo, e foi mantida. Acrescentei coerência entre `laboratory_id` e o laboratório da estação, no serviço e na tela de reenvio, para não trocar o alvo em silêncio com contexto defasado.
- **Bloqueios de local inativo:** sem alteração. A auditoria da leva 1 já cobria laboratório inativo e estação arquivada.
- **Prova anterior aproveitável:** chamado LABORATORY com atendimento efetivo no gabinete e movimentação posterior, com contexto da época preservado.

### B12.08 — faixa interna
- A tela de processamento da coleta (`collections/_processing.html`) exibe uma faixa interna que reúne os grupos de observação alterados na mesma coleta, quando a transição tem coleta anterior. Ela aponta para as transições detalhadas.
- É só um aviso: não envia e-mail e não cria OS por esses grupos. Os grupos por serviço, os comparadores e a aprovação integral não foram tocados.
- **Prova anterior aproveitável:** peças, SO e BIOS, Secure Boot, igualdade, atraso, conflito e rejeição total.

### B13.02 — trilhas de decisão
- Sem mudança de lógica. As mensagens de classificação e associação foram traduzidas (`internal_work.py`). As ações de coleta passaram a usar `work_message`, e antes mostravam o texto em inglês.
- **Prova anterior aproveitável:** origem, versões, autor, data, motivo de recusa, classificação e antes/depois da fonte.

### B13.06 — classificação e associação
- **Seletor:** substitui o ID digitado por um seletor de atendimentos observáveis abertos do mesmo gabinete (`CollectionProcessingService.eligible_attendances`, exibido em `_processing.html`). O backend continua validando gabinete, comportamento, estado aberto, OS não terminal, partição, continuidade e tempo, e agora o controller rejeita valor repetido ou não numérico.
- **Mensagens:** as de classificação e associação estão em português.
- **CPU idêntica:** segue no relato da OS manual, sem serviço dedicado.
- **Prova anterior aproveitável:** classificações 3803/3805/3806 e rejeição de REGISTRO na automática. A integralidade das combinações do catálogo continua sem prova.

### B13.07 — evidência e coletas em espera
- **Correção:** `RegistrationService.forward_waiting_collections` é chamado pelo controller logo depois da aprovação já gravada. Ele processa as esperas pelo caminho normal, uma a uma, ordenadas por data de coleta, depois por recebimento e por id.
- **Falha posterior:** não desfaz o cadastro (já commitado). O primeiro erro interrompe a sequência e a mensagem nomeia a coleta que ficou pendente. Retomar é pela coleta (`/process`) ou reprocessando o encaminhamento.
- **Preservado:** a primeira coleta como base fixa, a idempotência, a recusa e a evidência final fixa.
- **Prova anterior aproveitável:** referência antiga, atualização independente, evidência posterior à intervenção e vínculo final fixo.

### B10.05 — consulta de manutenção por contexto
- `/service-orders/history` aceita `target_type`, `target_id`, `laboratory_id`, `workstation_id`, `start` e `end`, combináveis.
- **Contexto de época:** laboratório e estação usam o contexto registrado no atendimento, com o último complemento (`ServiceOrderAttendanceRepository.search_history`).
- **Período:** data de conclusão ou, sem ela, a de registro, tratada como UTC e com o dia final inclusivo.
- **Validação:** parâmetro desconhecido ou repetido, data inválida, intervalo invertido, estação fora do laboratório e IDs inexistentes retornam 400 com mensagem em português. Filtro válido sem resultado devolve 200 e a lista vazia.
- Os links existentes por alvo (`target_type` e `target_id`) continuam funcionando, e a permissão (técnico ou coordenador ativo) foi preservada.

### B15.02 — entrada e retirada
- Entrada e retirada aparecem separadas, com os campos da leva 1, em `_inventory.html` e no histórico do gabinete. Legados exibem "origem incerta" e autor da retirada não registrado.
- Recibos sem vínculo permanecem na consulta de origem, como antes.
- **Prova anterior aproveitável:** histórico por ativo, descarte, filtros e perfis (QA de histórico).

## Arquivos

- **Leva 1 (ajustes):** `app/services/inventory_service.py`, `app/services/usuario_service.py`, `app/commands/auth_commands.py`, `app/controllers/asset_allocation_controller.py`, `app/templates/workstations/edit.html`.
- **Leva 2 (código):** `app/services/ticket_service.py`, `service_order_service.py`, `service_order_attendance_service.py`, `registration_service.py`, `collection_processing_service.py`; `app/controllers/registration_controller.py`, `collection_controller.py`, `service_order_controller.py`, `internal_work.py`, `public_ticket_controller.py`; `app/repositories/service_order_attendance_repository.py`.
- **Leva 2 (templates):** `collections/_processing.html`, `registrations/detail.html`, `service_orders/attendance_history.html`.
- **Migrations:** nenhuma nova nesta etapa. Continua valendo a `b7c8d9e0f1a2` da leva 1, ainda não aplicada.

## Riscos

1. Testes e massas legadas dependem de assinaturas antigas, que agora exigem ator. Isso vale para `cadastrar_usuario` sem ator e para os serviços de estrutura, inventário e movimentação. Dependem de adaptação também os fixtures que inserem alocações encerradas sem os campos de retirada ou a flag de legado, e os que apagam registros.
2. As esperas agora são processadas no mesmo pedido da aprovação. Muitas coletas em espera alongam essa resposta. Cada espera usa sua própria transação.
3. O histórico por laboratório ou estação filtra o contexto em Python, depois de restringir por alvo e período no SQL. Sem período nem alvo, carrega todos os atendimentos. Isso é candidato à medição de B18.08 na leva 3.
4. O seletor de atendimentos lista todos os observáveis abertos do gabinete, sem paginação.
5. A mensagem de alvo defasado para laboratório incoerente reaproveita a tela "alvo indisponível" do mapa. Não foi exercitada.

## Decisões e pontos que exigem retorno do 01

- Nenhum conflito de produto que bloqueie. Pontos de confirmação:
  - Se a falha de uma espera deve interromper as seguintes. Implementei interromper, para manter a ordem determinística e nomear a pendente.
  - Se a faixa interna deve listar também a primeira observação de um grupo, sem coleta anterior. Implementei só as alterações, isto é, com coleta anterior.
  - A edição da estação não oferece correção de identidade, como decidido. Qualquer erro de código exige fluxo próprio, fora deste polimento.

## Cenários prioritários para o QA integrado

1. Base vazia migrada e massa legada com alocações abertas e encerradas (migration `b7c8d9e0f1a2`). Conferir a ausência e a origem incerta, e exercer o downgrade só em base descartável.
2. Exclusão por ORM, Core e SQL direto, incluindo `TRUNCATE`. Triggers só existem no esquema migrado.
3. Arquivamento de estação ocupada (409, nada gravado) e vazia. Disputa entre alocar e arquivar, e entre alocar e desativar o laboratório.
4. Entrada pelo técnico A e retirada pelo técnico B, para gabinete e monitor. Motivo com 255 e 256 caracteres. Atores indevidos no serviço, inclusive `cadastrar_usuario` sem ator e os dois comandos de CLI.
5. Edição de estação: tentativa de alterar código, laboratório e posição (recusada), e edição só da observação.
6. Chamado pelo mapa com equipamento trocado e com laboratório incoerente. Coordenador e técnico mudando a situação do mesmo chamado em paralelo. Chamado em laboratório inativo.
7. OS direta de gabinete e de monitor sem atendimento próprio (bloqueada) e com atendimento próprio. OS de laboratório e de estação sem equipamento. OS terminal.
8. Aprovação de cadastro com várias coletas em espera, em ordem de coleta e com empate. Falha na segunda espera, retomada, e a base fixa preservada.
9. Associação manual: seletor com atendimento válido, de outro gabinete, concluído e repetido (400). Mensagens em português.
10. Faixa de alterações na coleta (sem e-mail, sem OS). Consulta de histórico combinando ativo, local e período com complemento. Filtros inválidos e filtro válido vazio. Renomeação de estação ou laboratório entre eventos.

## Lacunas ainda abertas

- Integralidade das combinações do catálogo (B13.06) e o CR-04 global (B9.07) seguem sem prova.
- Filtros das listas gerais e a medição de desempenho pertencem à leva 3.
- Nenhum critério foi encerrado por este relatório.
