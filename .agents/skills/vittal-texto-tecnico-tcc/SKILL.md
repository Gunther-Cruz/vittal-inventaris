---
name: vittal-texto-tecnico-tcc
description: Use para estruturar, redigir ou revisar o TCC técnico do VITTAL Inventaris em LaTeX português brasileiro, com o modelo IFRS fornecido e afirmações rastreadas ao projeto.
---

# Texto técnico do TCC VITTAL Inventaris

Use esta skill apenas para a escrita acadêmica e os arquivos LaTeX do TCC. Ela não autoriza implementar produto, mudar banco, checklists ou decisões técnicas.

## Fontes e precedência

1. Leia o `AGENTS.md` do repositório e `docs/README.md`; confirme raiz Git, branch, HEAD, status e diff antes de atuar.
2. O modelo entregue está em `local/Texto Tecnico/Modelo_Texto___TCC___Tecnológico/`. O rascunho editável está em `local/Texto Tecnico/VITTAL-Inventaris/TCC.tex`. Preserve o modelo original.
3. Leia a [skill acadêmica recebida](references/skill-academica-recebida.md) para estrutura, citações, registro formal e revisão. Adapte seus comandos à classe `ifrs` do modelo. A exigência de `abntex2`, `abntex2cite`, `\citeonline` e ambientes próprios daquela classe não se aplica automaticamente a este projeto. O modelo carrega `natbib`, usa `abnt.bst` e define `\cite` como `\citep`.
4. Consulte `docs/decisoes-vigentes.md`, `docs/estado-e-rastreabilidade.md`, `docs/processo-desenvolvimento.md`, `docs/backlog.md`, os documentos de modelagem pertinentes, `local/progresso_codex.md` e os dois checklists para cada seção afetada.
5. TCCs de colegas são exemplos de organização e apresentação. Preserve autoria e não copie texto, resultados, justificativas ou referências sem consulta e atribuição. A estrutura do TCC de Erick foi observada; o arquivo de David deve ser lido quando estiver acessível no projeto.

## Escrita

- Para cada afirmação técnica, identifique decisão, proposta, código observado, teste por versão/ambiente e aceite como estados distintos.
- Não descreva a proposta física 6.3, diagramas futuros ou QA antigo como implementação concluída.
- Não invente instituição, projeto comum, vínculo, equipe, métricas, entrevistas, resultados, datas nem bibliografia. Marque lacunas em comentários LaTeX até confirmação.
- Mantenha o sumário com `\chapter`, `\section` e `\tableofcontents` do modelo IFRS. Confirme pré-textuais, título, orientador e data de defesa com o responsável antes da versão para envio.
- Use citações autor-data compatíveis com o modelo em uso e um `.bib` com fontes realmente consultadas. Não misture pacotes de citação incompatíveis. Notas explicativas não substituem referências.
- Revise o PDF compilado quando houver compilador disponível; registre limites se não puder compilar.
