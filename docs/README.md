# Documentacao do VITTAL Inventaris

Referencia de leitura consolidada em 2026-10-26. Esta consolidacao organiza
decisoes existentes; nao aprova funcionalidades, nao altera regras nem certifica
a implementacao. A revisao independente dos textos e diagramas permanece pendente.

## Ordem de leitura

Atualizacao grafica em 2026-10-28: [Diagramas Atualizados](Diagramas%20Atualizados/README.md)
centraliza as novas versoes. Os cinco casos de uso receberam parecer independente
favoravel para apresentacao. DER completo e tres detalhes foram atualizados,
com conferencia independente das ultimas alteracoes pendente. Classes foram
atualizadas como projeto previsto; estrutural sera tratado depois. Diagramas
nao se limitam ao codigo pronto; implementacao e planejamento sao distinguidos
nos textos de referencia, sem rotulos extensos nas imagens.
Fontes anteriores e imagens dos slides estao no [acervo](historico/diagramas-anteriores-2026-10-28/README.md).

1. [Arquitetura](arquitetura.md): organizacao, dependencias e limites reais.
2. [Decisoes vigentes](decisoes-vigentes.md): somente as regras que valem hoje e
   os pontos indefinidos; o que foi substituido esta em `historico/`.
3. [Estado e rastreabilidade](estado-e-rastreabilidade.md): implementacao,
   evidencias historicas e lacunas, sem confundir codigo com aceite.
4. [Modelo relacional](modelo-relacional.md), [classes](diagrama-classes.md) e
   [casos de uso](casos-uso.md): fontes de modelagem qualificadas; divergencias
   graficas conhecidas estao na matriz de rastreabilidade.
5. [Execucao local](execucao-local.md) e [backlog](backlog.md).

Para trabalhar no repositorio, ler tambem [AGENTS](../AGENTS.md),
[instrucoes tecnicas](codex_instrucoes.md) e
[processo de desenvolvimento](processo-desenvolvimento.md).

## Como interpretar as fontes

- Vigente: decisao aprovada aplicavel ao escopo indicado.
- Substituido: orientacao historica que deixou de reger aquele escopo.
- Indefinido: discussao/proposta ainda sem regra final confirmada.
- Implementado: comportamento/estrutura presente no codigo observado.
- Verificado: ha resultado identificado por versao, ambiente e evidencia.
- Aceito: criterio definido pelo responsavel. Pela regra de 2026-11-15, entrega
  autorizada liberada por QA e Reviewer na mesma versao, sem erros/correcoes
  obrigatorias pendentes, recebe aceite sem nova confirmacao humana. Testes DEV
  verdes, parecer parcial ou aprovacao apenas do plano nao bastam.

Estas classificacoes sao independentes. Uma regra vigente pode estar incompleta
no codigo; uma implementacao pode conter defeito; uma proposta no diagrama nao
e funcionalidade pronta. Nao copiar o codigo para o diagrama como se um defeito
fosse a regra aprovada, nem mudar codigo para obedecer uma previsao antiga.
Conflitos nao resolvidos voltam ao Tech Lead e ao responsavel.

## Inventario dos documentos de referencia

| Documento | Papel atual |
| --- | --- |
| arquitetura.md | Arquitetura vigente; limites de acoplamento e transacoes |
| decisoes-vigentes.md | Catalogo de regras/decisoes; nao e diario de conversas |
| estado-e-rastreabilidade.md | Fotografia datada e correspondencia com codigo/evidencias |
| modelo-relacional.md | Conceitos relacionais, previsoes e limites do DER atual |
| diagrama-classes.md | Responsabilidades e mapeamento conceito/codigo/futuro |
| casos-uso.md | Atores, fluxos e restricoes vigentes |
| [DER atualizado](Diagramas%20Atualizados/Entidade-Relacionamento/README.md) | Schema versionado, geral e tres detalhes; referencia da raiz redireciona para a fonte unica; revisao independente pendente |
| [Classes atualizadas](Diagramas%20Atualizados/Classes/README.md) | Dominio, services e enums do projeto previsto; inclui partes nao implementadas; arquivo da raiz redireciona para a fonte unica |
| [Casos de Uso atualizados](Diagramas%20Atualizados/Casos%20de%20Uso/README.md) | Geral, aluno/visitante, professor, tecnico e coordenador; fontes e PNG/SVG; substituem os cinco PUML da raiz |
| decisoes-glpi.md | Integracao retirada em 2026-10-28; preserva desenho anterior e estudo comparativo |
| contratos-json.md | Status de rascunho; nao define API de negocio implementada |
| execucao-local.md | Comandos e isolamento dos testes; nao resultado de execucao |
| backlog.md | Frentes e dependencias, sem cronograma/aceite presumido |
| codex_instrucoes.md | Convencoes e limites tecnicos para tarefas autorizadas |
| processo-desenvolvimento.md | Papeis, handoffs, checklists e registros |
| avaliacao-arquitetural.md | Avaliacao historica, nao referencia de estado atual |

## Historico e evidencias

A [copia anterior a consolidacao](historico/2026-10-26-pre-consolidacao/INDICE.md)
preserva integralmente os 18 arquivos anteriores de docs, README e AGENTS.
Foi capturada nesta data; nao e a primeira versao historica dos diagramas.
O Git preserva as versoes commitadas; a copia inclui o conteudo local observado.

`local/progresso_codex.md` continua sendo o registro evolutivo para o TCC;
`local/checklist_tcc.md` e `local/checklist_funcional.md` acompanham criterios;
`local/refinamentos_futuros.md` guarda somente adiamentos explicitos. Relatorios
de QA/Reviewer/DEV e dados de teste ficam em local, ignorado pelo Git.
Nao foram movidos, apagados nem republicados. Ausencia desses arquivos em outro
clone e limitacao de evidencia, nao prova de aprovacao ou de inexistencia.

O inventario mecanico completo e a verificacao de preservacao desta consolidacao
ficam em `local/consolidacao_documental_20261026/`. Logs/capturas foram inventariados,
nao todos lidos ou reexecutados. Prompts operacionais sao entregues na conversa,
nao incorporados a documentacao tecnica.
