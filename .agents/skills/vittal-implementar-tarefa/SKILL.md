---
name: vittal-implementar-tarefa
description: "Implementar tarefas autorizadas no VITTAL Inventaris com rastreio de requisitos, testes proporcionais ao risco e evidencias verificaveis. Use no chat DEV para funcionalidades ou correcoes do projeto."
---

# Implementar tarefa no VITTAL

Use esta skill para executar uma tarefa de codigo ja definida pelo responsavel e
pelo Tech Lead. `AGENTS.md` e `docs/processo-desenvolvimento.md` continuam sendo
as fontes das regras comuns e dos papeis; esta skill orienta a execucao do DEV.

1. Confirme o escopo, os criterios observaveis, a raiz Git, o HEAD e as mudancas
   locais. Relacione a tarefa aos trechos pertinentes dos diagramas, documentos,
   checklists e codigo existente. Confira decisoes posteriores antes de usar
   orientacoes antigas. Se uma divergencia afetar a regra de negocio,
   encaminhe-a ao Tech Lead antes de decidir por conta propria. Apresente um
   plano curto de arquivos, verificacoes e riscos antes de editar, conforme
   `docs/codex_instrucoes.md`; siga a autorizacao da tarefa, sem solicitar
   aprovacao redundante para cada arquivo.
2. Rastreie o fluxo afetado entre controller, service, repository, model,
   migration e template conforme o caso. Para um defeito, reproduza o cenario e
   acrescente regressao quando ela demonstrar o comportamento esperado. Ao
   propor codigo novo, indique como seguira a convencao de nomenclatura de
   `docs/codex_instrucoes.md` sem alterar contratos antigos por acidente.
3. Implemente o escopo autorizado seguindo os padroes existentes. Em mudancas
   transacionais, verifique quem confirma e reverte a operacao; uma excecao de
   validacao Python nao desfaz automaticamente mutacoes rastreadas pelo ORM.
   Quando pertinente, teste uma rejeicao seguida de operacao valida na mesma
   sessao e confira o estado persistido em outra sessao.
4. Execute verificacoes proporcionais ao impacto com a `.venv` do projeto.
   Escolha testes de service, HTTP, permissao, CSRF, migration e PostgreSQL
   quando o comportamento alterado exigir. Antes de usar `TEST_DATABASE_URL`,
   confirme que o destino e um banco descartavel, nunca o banco de trabalho.
5. Revise o proprio diff, incluindo arquivos nao rastreados, contra os criterios
   de aceite. Informe arquivos alterados, comandos executados, resultados,
   evidencias, limites e itens dos checklists afetados. Pela delimitacao de
   2026-10-27, nao edite documentacao consolidada (README/docs), diagramas,
   progresso, refinamentos ou checklists. Entregue em seu relatorio proprio os
   impactos e atualizacoes propostas para o Tech Lead consolidar apos analisar
   entrega e retorno QA. Scripts/evidencias proprios e comentarios/docstrings
   de codigo continuam parte da tarefa. Nao declare como testado
   o que apenas inspecionou; nao declare aceite em nome do responsavel.

Esta skill nao autoriza modificar arquitetura, regras de produto ou escopo,
fazer commit/push, nem substituir a validacao independente do QA e do Reviewer.
