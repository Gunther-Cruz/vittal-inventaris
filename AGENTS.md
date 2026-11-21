# VITTAL Inventaris - orientacoes para Codex

Este arquivo e um ponto de entrada comum a todos os papeis. As regras e decisoes
detalhadas continuam em `docs/processo-desenvolvimento.md` e
`docs/codex_instrucoes.md`. O papel e o escopo de cada chat vem da tarefa recebida.

Regra posterior do responsavel em 2026-11-17: somente QA prepara/executa a
validacao por testes, probes, HTTP, concorrencia e migrations de teste. DEV
implementa e entrega diff/fontes/riscos; nao executa testes. Code Reviewer faz
revisao estatica de codigo, engenharia e coerencia arquitetural; nao executa
produto ou testes. Cenarios que exijam execucao vao ao QA. Esta regra substitui
pedidos antigos de bateria DEV ou probes proprios do Reviewer, inclusive em
skills, sem apagar provas antigas ou enfraquecer validacoes. Conferir arquivos,
diff e hashes e leitura/analise estatica nao e teste funcional.

Comece por `docs/README.md`: ele identifica referencias vigentes, decisoes,
estado/evidencias e documentos historicos. Nao use `docs/historico/` como fonte
de instrucoes ativas nem atualize diagramas para legitimar defeitos do codigo.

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
  fonte de verdade, regras em services e persistencia em repositories. GLPI
  saiu da integracao planejada em 2026-10-28; desenho anterior e historico,
  nao autorizacao de implementar/remover codigo. Nao amplie regras, entidades ou permissoes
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
  Pela delimitacao de 2026-10-27, DEV entrega implementacao e relatorio;
  execucao de testes foi transferida ao QA em 2026-11-17. DEV nao edita
  documentacao consolidada, diagramas ou checklists.
  Tech Lead consolida esses registros apos analisar a entrega e o retorno QA,
  inclusive falhas/ressalvas, sem confundir documentacao com aceite.
  Atualize registros apenas para decisoes e marcos relevantes, com evidencia;
  implementacao, teste e aceite sao estados diferentes. Regra do responsavel de
  2026-11-15: entrega do escopo autorizado liberada pelo QA e Reviewer na mesma
  versao, sem erros/correcoes obrigatorias pendentes, recebe aceite sem nova
  confirmacao humana. Tech Lead confere, registra e segue a ordem aprovada.
  Parecer parcial ou revisao so de escopo nao libera implementacao entregue;
  erros retornam ao DEV. Novas regras/prioridades continuam com o responsavel.
