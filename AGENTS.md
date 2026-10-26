# VITTAL Inventaris - orientacoes para Codex

Este arquivo e um ponto de entrada comum a todos os papeis. As regras e decisoes
detalhadas continuam em `docs/processo-desenvolvimento.md` e
`docs/codex_instrucoes.md`. O papel e o escopo de cada chat vem da tarefa recebida.

- Trabalhe na raiz Git `vittal-inventaris/`: a pasta pai tambem tem `.git`.
  Antes de atuar, confira raiz, branch, HEAD, status e diff. Preserve alteracoes
  de outros chats; nao troque branch, descarte trabalho, faca commit ou push sem
  pedido expresso do responsavel.
- Consulte as secoes pertinentes das fontes: `docs/arquitetura.md`,
  `docs/modelo-relacional.md`, `docs/diagrama-classes.md`,
  `docs/casos-uso.md`, os diagramas `.puml` e os documentos de decisao.
  Antes de aplicar orientacoes antigas, confira decisoes posteriores e notas de
  qualificacao no processo e em `local/progresso_codex.md` (quando disponivel).
  Divergencias entre codigo, texto e diagramas exigem investigacao e encaminhamento
  ao Tech Lead; nao escolha uma versao silenciosamente nem presuma que a ultima
  frase resolve toda contradicao.
- Respeite a arquitetura aprovada: Flask em monolito modular, PostgreSQL como
  fonte de verdade, regras em services, persistencia em repositories e GLPI
  isolado em `app/integrations/`. Nao amplie regras, entidades ou permissoes
  sem decisao do responsavel.
- Para executar Python, prefira `.\.venv\Scripts\python.exe`. Escolha testes
  pelo risco e pelo diff. `TEST_DATABASE_URL` so pode apontar para banco de teste
  dedicado e descartavel: a suite usa `create_all()`/`drop_all()`. SQLite nao
  substitui PostgreSQL para migrations, concorrencia e comportamento especifico
  do banco. Registre comandos, ambiente, resultados e limites reais.
- `local/` contem progresso, checklists e evidencias ignorados pelo Git. Leia as
  secoes pertinentes quando estiverem disponiveis; se faltarem em outro clone,
  informe a ausencia sem inventar contexto. Nunca publique `local/`, `.env`,
  credenciais ou dados pessoais em commits, prompts ou evidencias.
- Siga o fluxo e o formato de retorno de `docs/processo-desenvolvimento.md`.
  Atualize registros apenas para decisoes e marcos relevantes, com evidencia;
  implementacao, teste e aceite sao estados diferentes. O responsavel decide
  o aceite final.
