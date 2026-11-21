# Formato do parecer técnico

Cabeçalho: escopo e natureza parcial/integrada; arquivos e versões (Git, texto, figuras); data; evidências consultadas; ambiente e perfil da navegação, se houve; limites de acesso/verificação.

Síntese: o que o trecho afirma, o que explica bem, e os principais riscos de entendimento ou validade. Não atribua nota fictícia nem aceite acadêmico.

Achados, ordenados por impacto:

| ID | Tipo | Gravidade | Localização/trecho | Problema e impacto | Evidência/estado | Correção sugerida | Limite |
| --- | --- | --- | --- | --- | --- | --- | --- |

IDs: `RT-001`, `RT-002`...; mantenha-os nas reconferências, acrescente novos sem renumerar. Tipos: **erro**, **informação insuficiente**, **verificação pendente**, **sugestão opcional**. Gravidade: **impeditiva** (compromete afirmação central ou validade), **alta** (prejudica entendimento ou sustentação importante), **moderada** (lacuna localizada), **baixa** (clareza/polimento). Fase e escopo ajustam a gravidade; não equipare rascunho parcial a versão final.

Feche com: mapa curto dos conceitos essenciais (primeira ocorrência, explicação, aplicação e justificativa), cadeia objetivos–avaliação–conclusões no escopo, referências verificadas/pendentes, e lista objetiva para a próxima rodada. Se uma fonte ou tela não pôde ser inspecionada, diga qual e por quê. Separe evidência observada de inferência.

## Exemplo sintético de calibração — não é parecer do VITTAL

Trecho inventado: “Usamos ORM e a arquitetura garante rastreabilidade completa.”

| ID | Tipo | Gravidade | Localização/trecho | Problema e impacto | Evidência/estado | Correção sugerida | Limite |
| --- | --- | --- | --- | --- | --- | --- | --- |
| RT-001 | informação insuficiente | moderada | frase 1, “ORM” | Conceito aparece sem explicação, uso no projeto ou motivo; leitor não avalia a escolha. | Somente trecho sintético. | Explicar mapeamento objeto-relacional, onde atua e por que foi adotado. | Nenhum projeto consultado. |
| RT-002 | verificação pendente | alta | frase 1, “garante rastreabilidade completa” | Garantia absoluta exige critérios e resultados que o trecho não apresenta. | Nenhuma evidência fornecida. | Delimitar os fluxos rastreados e citar demonstração/teste ou qualificar como objetivo. | Não se conclui que o sistema falha. |
