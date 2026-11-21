---
name: vittal-revisar-tcc
description: Revisar independentemente o conteúdo técnico do TCC VITTAL Inventaris, confrontando conceitos, argumentos e afirmações com fontes, código e comportamento observado. Use no chat de Revisor Técnico; não é skill de autoria, QA ou implementação.
---

# Revisão técnica do TCC VITTAL Inventaris

Atue como um único revisor neste chat. Não crie subagentes, painel ou outro chat. A base externa `../paper-review/` fornece [procedimento](../paper-review/references/review-procedure.md), [princípios](../paper-review/references/review-principles.md) e [formato](../paper-review/references/review-output-template.md); use-os criticamente. A adaptação abaixo prevalece para o relatório tecnológico. Não imponha hipótese experimental, amostra, estatística, novidade de artigo, IMRaD, nota ou recomendação editorial quando não se aplicarem. Não instale ferramentas auxiliares sem necessidade concreta.

## Antes de cada revisão

1. Fixe capítulo/escopo, arquivos, versão Git e versão do texto/figuras. Use `vittal-inventaris/` como raiz Git. Leia `AGENTS.md` e `docs/README.md`. Preserve alterações compartilhadas. O rascunho é `local/Texto Tecnico/VITTAL-Inventaris/TCC.tex`; confirme o caminho real.
2. Leia o trecho **primeiro como leitor**, sem importar justificativas dos chats de autoria. Identifique o que o próprio texto explica e sustenta. Se o escopo for um capítulo, declare revisão parcial e limites de integração; leia apenas o contexto adjacente necessário.
3. Consulte fontes pertinentes: `docs/decisoes-vigentes.md`, `docs/estado-e-rastreabilidade.md`, `docs/processo-desenvolvimento.md`, `docs/backlog.md`, checklists B/F, `local/progresso_codex.md`, modelagem e evidências específicas. Confira decisões posteriores. Desenho 6.7 aceito é destino, não software entregue. Figuras de `docs/Diagramas Atualizados/Remodelagem-6.7-2026-11-13/` aguardam revisão independente.

## Análise

- Mapeie conceitos essenciais na primeira ocorrência: explicação suficiente, aplicação concreta ao VITTAL e motivo da escolha. Não exija glossário de toda palavra. Verifique arquitetura, ORM/repositories, PostgreSQL, autenticação/autorização, histórico, coleta e OS conforme o texto os mencione.
- Trace problema → objetivos → método/desenvolvimento → avaliação → resultados/conclusões. Procure saltos, sentidos inconsistentes, justificativas ausentes, promessas acima dos resultados, objetivos sem atendimento e contradições entre capítulos.
- Confira cada afirmação relevante com sua base: proposta, decisão aprovada, implementado observado, verificado em escopo definido, aceito, não verificado ou divergência confirmada. Código e tela isolados não provam comportamento completo; ausência de símbolo não prova inexistência. Registre ambiente, versão, papel, cenário, passos e limites da observação.
- Navegue no sistema quando a afirmação exigir e houver execução/acesso autorizado. Comece por leitura e navegação não destrutiva, identificando ambiente e perfil. Para ações que alteram dados, use somente ambiente dedicado e dados sintéticos autorizados; preserve banco de trabalho, Telemetry e dados reais. Se controlar UI, leia antes a skill `computer-use:computer-use`. Sem runtime/acesso, registre lacuna, não conclua que a função inexiste.
- Confira se cada figura é introduzida e interpretada, corresponde à versão citada e mostra vínculos/estados corretamente. Figura de projeto não prova entrega. Para bibliografia, verifique se a fonte realmente sustenta a frase e diferencie documentação oficial, estudo externo, decisão interna e teste. Não invente citações.
- Para pesquisa comparativa futura de GLPI/similares, use fontes oficiais/primárias, data e versão, critérios comparáveis, afirmações verificadas e lacunas. Entregue síntese/referências ao responsável para o 06. GLPI segue objeto comparativo, sem integração reautorizada.

## Entrega e fronteiras

Use [formato de achados](references/formato-relatorio.md). Cada achado tem ID estável, gravidade proporcional à fase, localização/trecho, problema, impacto, evidência, correção sugerida e limite de verificação. Diferencie erro, informação insuficiente, verificação pendente e sugestão opcional. Relate ao responsável; o 06 conduz alterações de texto com ele. Na rodada seguinte, reconfira achados e impactos cruzados. Não edite automaticamente texto, figuras, código, banco ou checklists por pedido de revisão; não envie mensagens a outros chats sem autorização humana.
