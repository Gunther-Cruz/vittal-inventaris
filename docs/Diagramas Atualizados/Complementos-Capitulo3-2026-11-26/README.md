# Complementos editoriais do Capítulo 3 — 26/11/2026

Exportações novas do 00, solicitadas pelo 06 para as pendências gráficas apontadas pelo 07. Fontes e imagens anteriores permanecem preservadas. Não houve alteração do LaTeX, código, banco, decisões ou checklists. Esta entrega corrige a representação editorial do desenho; não é aceite de implementação, inspeção do schema aplicado ou substituição da revisão técnica independente.

| Figura | SVG vetorial | PNG para LaTeX | Fonte editável |
|---|---|---|---|
| Localização e movimentações | [SVG](imagens/DER_07_Localizacao_20261126.svg) | [PNG](imagens/DER_07_Localizacao_20261126.png) | [PlantUML](fontes/DER_07_Localizacao_20261126.puml) |
| Arquitetura estrutural com planejamento identificado | [SVG](imagens/VITTAL_Estrutural_20261126.svg) | [PNG](imagens/VITTAL_Estrutural_20261126.png) | [SVG editável](fontes/VITTAL_Estrutural_20261126.svg) |
| Integridade da evidência — recorte vertical para A4 | [SVG](imagens/DER_08_Integridade_Evidencia_A4_20261126.svg) | [PNG](imagens/DER_08_Integridade_Evidencia_A4_20261126.png) | [SVG editável](fontes/DER_08_Integridade_Evidencia_A4_20261126.svg) |

## O que foi conferido

- **Localização:** inclusão da entidade gabinete e de duas relações omitidas. `alocacao_gabinete_estacao.id_gabinete` é FK não nula: cada alocação tem um gabinete, e o gabinete pode ter zero ou várias alocações históricas. `estacao_trabalho.id_gabinete_atual` é FK opcional e UNIQUE: cardinalidade atual 0..1 de ambos os lados. A entidade gabinete exibe apenas identificação para manter o recorte legível; os demais atributos foram explicitamente omitidos.
- **Fontes:** pacote `Remodelagem-6.7-2026-11-13`, `fontes/DER_01_Geral.puml` e `matriz_relacoes.tsv` (papéis de FK de estação e alocação). Não transformar o recorte de 6.7 em declaração do modelo inteiro atual; os campos históricos das demais entidades foram preservados como na base.
- **Estrutural:** o desenho existente foi preservado em suas camadas, fluxos, JSON, CLI, PostgreSQL e autorização por perfil. Google institucional e Dash/Plotly receberam contorno tracejado e rótulo de planejamento histórico no próprio desenho. Google não é apresentado como acesso institucional validado. A referência temporal é a do planejamento representado, não uma avaliação nova da implementação.
- **Integridade:** recorte das mesmas tuplas do `DER_08_Integridade_Composta.puml`: evidência→atendimento, evidência→coleta, evidência→gabinete, atendimento→evidência selecionada e atendimento→coleta/instante da decisão. A relação com configuração comparada e as demais FKs ficam explicitamente fora deste recorte. A numeração das setas remete às tuplas completas abaixo das entidades.
- **Limite essencial:** FK protege o vínculo; aprovação, compatibilidade e posterioridade estrita à intervenção também exigem verificações do serviço. A figura não atribui essas garantias exclusivamente ao banco.

## Exportação e inspeção

As três imagens PNG foram abertas e inspecionadas visualmente: relações e rótulos sem corte observado. DER de localização exportado com PlantUML 1.2024.3/Java21 (layout Smetana); estrutural e recorte estreito renderizados por Chrome headless a partir dos SVGs locais. O recorte de integridade tem 1100×1500px; o estrutural mantém 1920×1080px. Preferir SVG para ampliação e conferir a escala no PDF final do TCC, que não foi recompilado nesta entrega.

O [manifesto](manifesto.json) registra hashes das cinco fontes/imagens originais e das exportações novas. O gerador está em `local/diagramas_cap3_20261126/exportar.py`. A preservação dos originais foi conferida por hash antes/depois. Os HTMLs em `fontes/` são apenas invólucros de renderização locais, não páginas do produto.
