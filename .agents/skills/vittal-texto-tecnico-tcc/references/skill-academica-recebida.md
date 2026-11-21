---
name: academic-writing-brazilian-portuguese
description: Use when writing academic texts in Brazilian Portuguese for TCC,
  monographs, or scientific papers requiring ABNT formatting (NBR 14724:2024,
  NBR 6023:2025, NBR 10520:2023), abntex2 LaTeX class, formal register with
  footnote-defined terminology, structured Introdução/Conclusão/Metodologia,
  citação direta/indireta/apud, or \citeonline/\cite/\footcite patterns.
---

# Escrita Acadêmica em Português Brasileiro (ABNT + abnTeX2)

## Overview

Esta skill adapta a escrita técnica para o formato acadêmico exigido por
TCCs, monografias e artigos científicos no Brasil. Os padrões aqui descritos
foram extraídos e validados contra um TCC real de engenharia de software,
usando abnTeX2 (padrão ABNT em LaTeX, ativo desde ~2012) e sistema de
citação autor-data (NBR 10520:2023 §8). A skill organiza os padrões em 4
camadas hierárquicas (Estrutural → Retórico → Tipográfico → LaTeX) com
navegação por intenção retórica.

**Premissa obrigatória:** `\documentclass[...]{abntex2}` + `\usepackage[alf]{abntex2cite}`.
Sistema autor-data é INCOMPATÍVEL com notas de rodapé referenciais numeradas
(NBR 10520:2023 §8). Footnotes são exclusivamente explicativas/terminológicas.

---

## When NOT to Use

- Inglês ou outros idiomas (não português brasileiro)
- Documentos sem formatação ABNT (artigos SBC, IEEE, slides)
- Sistema numérico de citação (NBR 10520:2023 §8.1.2 — exige `\usepackage[num]{abntex2cite}`)
- Documento usa `\bibliographystyle{abnt}` (obsolento, incompatível com abntex2)

---

## Índice de Navegação por Intenção

| Intenção | Padrão | Camada |
|----------|--------|--------|
| Quero apresentar/contextualizar um tema | Abertura de capítulo (temático ou introdutório) | Estrutural |
| Quero escrever a Introdução do trabalho | Estrutura da Introdução | Estrutural |
| Quero escrever a Conclusão | Estrutura da Conclusão | Estrutural |
| Quero descrever a metodologia | Estrutura de Metodologia | Estrutural |
| Quero apresentar/analisar resultados | Estrutura de Resultados | Estrutural |
| Quero enunciar objetivos do trabalho | Objetivo geral + específicos com verbo infinitivo | Estrutural |
| Quero enumerar itens complexos | Lista descritiva extensa (itemize/enumerate) | Estrutural |
| Quero marcar seção incompleta/pendente | \todo{} com dúvida metodológica | Estrutural |
| Quero criar a capa/folha de rosto | Elementos pré-textuais (abntex2) | Estrutural |
| Quero escrever o resumo | Resumo (NBR 6028:2021) | Estrutural |
| Quero escrever o abstract | Abstract (mesma estrutura do resumo) | Estrutural |
| Quero incluir apêndices/anexos | Apêndices e Anexos | Estrutural |
| Quero gerar o sumário | Sumário (\tableofcontents) | Estrutural |
| Quero configurar margens/espaçamento | Formatação geral (geometry + setspace) | LaTeX |
| Quero configurar numeração de seções | Numeração progressiva (NBR 6024:2012) | LaTeX |
| Quero inserir equação matemática | Equações com amsmath | LaTeX |
| Quero formatar entrada no .bib | Entradas BibTeX (NBR 6023:2025) | LaTeX |
| Quero descrever uma ferramenta concorrente | Análise comparativa + tabela | Retórico |
| Quero justificar uma escolha arquitetural | Argumentação com 2-3 fatores enumerados | Retórico |
| Quero fazer transição entre assuntos | Conector temático formal | Retórico |
| Quero suavizar/qualificar uma afirmação | Oração modalizadora (hedging acadêmico) | Retórico |
| Quero introduzir um termo técnico novo | Footnote Tipo 1, 2, 3 ou \footcite{} | Tipográfico |
| Quero citar autor na sentença | \citeonline{chave} (NÃO \citeauthor + \citeyear) | Tipográfico |
| Quero citar autor entre parênteses | \cite{chave} | Tipográfico |
| Quero citação direta curta (≤3 linhas) | Aspas duplas + \cite{} + página | Tipográfico |
| Quero citação direta longa (>3 linhas) | \begin{citacao} com \cite{} APÓS \end{citacao} | Tipográfico |
| Quero fazer citação indireta | Paráfrase + \cite{} (paginação opcional) | Tipográfico |
| Quero citar autor que não li diretamente | \apud{original}{consultado} | Tipográfico |
| Quero usar sigla pela primeira vez | Sigla por extenso + (sigla) | Tipográfico |
| Quero destacar um conceito-chave | \textbf{} no corpo do texto | Tipográfico |
| Quero mostrar código/terminal inline | \texttt{} | Tipográfico |
| Quero inserir figura/tabela/quadro | Float com \caption{} ANTES de \label{} | LaTeX |
| Quero referenciar seção/figura/tabela | \ref{}, \autoref{}, \pageref{} | LaTeX |
| Quero incluir bloco de código | \begin{lstlisting} com acentuação | LaTeX |
| Quero personalizar comando repetitivo | \newcommand{} no preâmbulo | LaTeX |
| Quero carregar template ABNT | \documentclass{abntex2} + pacotes | LaTeX |

---

## Camada 1: Padrões Estruturais (Macro)

Organizam o discurso em nível de seção primária (convencionalmente
chamada de "capítulo" no abnTeX2 — `\chapter{}`), seção e bloco textual.
Seguem a NBR 14724:2024 (estrutura de trabalhos acadêmicos) e NBR 6024 (numeração progressiva).

**Nota terminológica:** A NBR 14724:2024 usa "seção primária" para o que
o abnTeX2 chama de `\chapter{}`. Esta skill mantém "capítulo" por ser
o termo usado no comando LaTeX e na tradição do abnTeX2. Em ambos os
casos, refere-se à divisão de mais alto nível do texto.

### 1.1 Abertura de Capítulo

**Função:** Sinalizar ao leitor o que será tratado no capítulo.

**Pré-condições:**
- Capítulo não-introdutório (Análise, Arquitetura, Implementação, etc.)
- Primeiro parágrafo do capítulo

**Forma (capítulo temático):**
```latex
Este Capítulo apresenta [objeto do capítulo]. São apresentados/discutidos
[enumeração do conteúdo].
```

**Forma (Introdução — capítulo 1):**
Afirmação categórica sobre o domínio do trabalho, estabelecendo relevância do
tema, SEM abertura metatextual "Este capítulo".

**Exemplo real (capítulo temático):**
```latex
\chapter{Ferramentas Existentes}
Este Capítulo apresenta um levantamento das soluções correlatas voltadas à
simulação e ao ensino da linguagem SQL.
```

**Exemplo real (Introdução):**
```latex
\chapter{Introdução}
A linguagem SQL consolidou-se como um dos pilares fundamentais da tecnologia
da informação...
```

**Erro comum:** Usar "Este capítulo" na Introdução.

### 1.2 Estrutura da Introdução (capítulo obrigatório — NBR 14724)

**Função:** Contextualizar o tema, formular o problema, justificar a relevância,
enunciar objetivos e descrever a organização do texto.

**Blocos obrigatórios, nesta ordem:**
1. **Contextualização + relevância do tema** — afirmação sobre o domínio + dados/evidências (citação)
2. **Problema/desafio** — lacuna ou dificuldade identificada
3. **Análise de ferramentas existentes** — o que já foi tentado e por que não resolve
4. **Proposta** — "É nesse contexto que se insere o [nome do trabalho]"
5. **Objetivos** — geral + específicos (ver 1.5)
6. **Organização do texto** — "Este trabalho está organizado em N capítulos..."

**Exemplo real:** TCC linhas 145-316 (seguem exatamente esta estrutura).

### 1.3 Estrutura da Conclusão (capítulo obrigatório — NBR 14724)

**Função:** Fechar o trabalho, retomando objetivos e sintetizando contribuições.

**Blocos obrigatórios:**
1. **Retomada dos objetivos** — o que foi proposto na introdução
2. **Síntese dos resultados alcançados** — o que foi efetivamente construído
3. **Limitações** — o que ficou de fora ou poderia ser melhor
4. **Trabalhos futuros** — desdobramentos possíveis

### 1.4 Estrutura de Metodologia e Resultados

**Metodologia** (capítulo opcional, mas comum): descreve métodos, ferramentas e
procedimentos usados no desenvolvimento.

**Resultados:** apresenta dados obtidos com testes/experimentos, frequentemente
em tabelas e gráficos.

### 1.5 Objetivos (Geral + Específicos)

**Função:** Declarar o propósito do trabalho e suas etapas de execução.

**Pré-condições:** Aparece ao final da Introdução, após a proposição do trabalho.

**Forma:**
```latex
O objetivo geral deste trabalho é [verbo no infinitivo] [o que].

Para alcançar esse objetivo, foram definidos os seguintes objetivos específicos:

\begin{itemize}
    \item [Verbo no infinitivo] [o que];
    \item [Verbo no infinitivo] [o que];
    \item [Verbo no infinitivo] [o que].
\end{itemize}
```

**Verbos típicos:** Realizar, Projetar, Implementar, Desenvolver, Analisar,
Investigar, Propor, Validar, Avaliar, Identificar, Conduzir.

**Erro comum:** Misturar objetivos com justificativa ou metodologia.

### 1.6 Listas Descritivas Extensas

**Função:** Apresentar itens que exigem explicação de 1-3 parágrafos cada.

**Forma:** `\begin{itemize}` ou `\begin{enumerate}` com cada item contendo
descrição completa e autossuficiente.

**Regra:** Cada item pode ser lido isoladamente, sem depender do item anterior
para compreensão.

### 1.7 Seções Placeholder (antigos "Capítulos")

**Função:** Marcar estrutura futura durante o desenvolvimento do trabalho.

**Forma:** Seção primária com conteúdo vazio ou com subseções comentadas
e \todo{} indicando o que falta.

---

### 1.8 Elementos Pré-Textuais (NBR 14724:2024)

**Função:** Identificar o trabalho, seus autores e instituição; apresentar
resumo, listas e sumário antes do texto principal.

**Ordem obrigatória:**
1. **Capa** — `\imprimircapa` (abntex2 gera a partir dos metadados)
2. **Folha de rosto** — `\imprimirfolhaderosto`
3. **Ficha catalográfica** — opcional (fornecida pela biblioteca)
4. **Folha de aprovação** — `\begin{folhadeaprovacao}...\end{folhadeaprovacao}`
5. **Dedicatória** — `\begin{dedicatoria}...\end{dedicatoria}`
6. **Agradecimentos** — `\begin{agradecimentos}...\end{agradecimentos}`
7. **Epígrafe** — `\begin{epigrafe}...\end{epigrafe}`
8. **Resumo** — ver seção 1.9
9. **Abstract** — ver seção 1.9
10. **Lista de figuras/tabelas/siglas** — `\listoffigures`, `\listoftables`
11. **Sumário** — `\tableofcontents`

**Metadados obrigatórios no preâmbulo:**
```latex
\titulo{Nome do Trabalho}
\autor{Nome do Autor}
\orientador{Nome do Orientador}
\coorientador{Nome do Coorientador}
\instituicao{Universidade ...}
\local{Cidade}
\data{2025}
```

### 1.9 Resumo e Abstract (NBR 6028:2021)

**Resumo** — elemento obrigatório em português.

**Estrutura do conteúdo:**
1. Contextualização do tema (1-2 frases)
2. Objetivo do trabalho (indicar verbo no infinitivo)
3. Método/abordagem utilizada
4. Principais resultados
5. Conclusão/contribuição

**Forma:**
```latex
\begin{resumo}
O presente trabalho apresenta o desenvolvimento de [tema].
O objetivo é [verbo no infinitivo]... A abordagem utilizada foi...
Os resultados indicam que... Conclui-se que...
\end{resumo}

\textbf{Palavras-chave}: palavra1. palavra2. palavra3. palavra4. palavra5.
```

**Regras:** 150-500 palavras. Parágrafo único. Verbo na terceira pessoa
do singular. NÃO usar citações, siglas isoladas, símbolos ou equações.

**Abstract** — versão em inglês, mesma estrutura. Iniciar com título
em inglês + `\begin{abstract}`.

```latex
\begin{abstract}
This paper presents the development of...
\end{abstract}

\textbf{Keywords}: keyword1. keyword2. keyword3.
```

### 1.10 Apêndices e Anexos

**Apêndice:** texto elaborado pelo próprio autor (questionários, código).
**Anexo:** texto de terceiros (leis, normas, artigos completos).

**Forma (após a bibliografia):**
```latex
\appendix
\chapter{Nome do Apêndice}      % Apêndice A
\chapter{Nome do Outro Apêndice} % Apêndice B

\annexe
\chapter{Nome do Anexo}          % Anexo A
```

**Numeração:** Apêndices com letras maiúsculas sequenciais (A, B, C...).
Idem para Anexos. Elementos entram no sumário.

### 1.11 Sumário (NBR 6027:2013)

Gerado automaticamente pelo abnTeX2 com `\tableofcontents` no lugar
adequado entre os pré-textuais.

**Regras:** Deve listar todas as seções do trabalho (excluindo capa,
folha de rosto, ficha catalográfica). Usar numeração progressiva.

---

## Camada 2: Padrões Retóricos (Argumentação e Transição)

Organizam o fluxo da argumentação, a progressão temática e o tom acadêmico.

### 2.1 Cadeia de Argumentação

**Função:** Construir um argumento completo e convincente.

**Sequência invariável:**
```
Problema → Evidência (com citação) → Proposta → Justificativa
```

**Marcador de transição para proposta:**
> "É nesse contexto que se insere o desenvolvimento do [nome]: [descrição]."

**Exemplo real (TCC linhas 158-233):**
1. Problema: "o ensino prático de SQL apresenta desafios recorrentes"
2. Evidência: "\cite{taipalus2018sql} identificaram que..."
3. Proposta: "É nesse contexto que se insere o desenvolvimento do SQLab"
4. Justificativa: enumeração dos diferenciais

### 2.2 Justificativa com Fatores Enumerados

**Função:** Explicar por que uma decisão arquitetural ou metodológica foi tomada.

**Forma:**
```latex
A adoção de [X] é motivada por [N] fatores principais.
\begin{enumerate}
    \item \textbf{[Fator 1]}: explicação.
    \item \textbf{[Fator 2]}: explicação.
    \item \textbf{[Fator 3]}: explicação.
\end{enumerate}
```

**Número típico:** 3 fatores.

### 2.3 Análise Comparativa

**Função:** Descrever e contrastar ferramentas ou abordagens concorrentes.

**Estrutura:**
1. Descrição individual de cada ferramenta (parágrafo consistente)
2. Tabela comparativa conclusiva

**Estrutura de descrição individual (consistente entre ferramentas):**
- Nome + propósito
- Interface e experiência do usuário
- Tecnologias empregadas
- Limitações identificadas

**Elementos da tabela:** Característica | Ferramenta A | Ferramenta B | Proposto

### 2.4 Conectores Temáticos Formais

**Função:** Sinalizar transições entre tópicos, seções ou blocos argumentativos.

**Catálogo com função retórica:**

| Conector | Função |
|----------|--------|
| "É nesse contexto que se insere..." | Transição problema → proposta |
| "No que tange às/aos..." | Mudança de tópico |
| "No que diz respeito à/ao..." | Foco em aspecto específico |
| "De forma geral..." | Síntese antes de conclusão |
| "Em contraponto a..." / "Em contraste com..." | Oposição, diferença |
| "A partir de/da..." | Conclusão baseada em evidência |
| "Nesse cenário..." | Consequência do cenário descrito |

**Erro comum:** Usar "Além disso" como único conector — alternar com os acima.

### 2.5 Orações Modalizadoras (Hedging Acadêmico)

**Função:** Suavizar afirmações categóricas, criando distanciamento acadêmico.

**Repertório:**
- "observou-se que"
- "nota-se que"
- "constata-se que"
- "evidencia-se que"
- "entende-se que"
- "compreende-se que"
- "é possível identificar que"
- "sugere-se que" (para resultados não conclusivos)

**Regra:** Aplicar em afirmações baseadas em observação ou análise do autor.
NÃO usar em fatos estabelecidos pela literatura (que exigem citação direta).

**Contraexemplo:**
```latex
% ERRADO: hedging onde deveria haver citação
Observou-se que a linguagem SQL é amplamente utilizada.

% CERTO: citação no lugar de hedging
A linguagem SQL é amplamente utilizada \cite{stackoverflow2023}.
```

---

## Camada 3: Padrões Tipográficos e de Citação (Micro)

Decisões estilísticas locais, no nível da sentença ou do parágrafo.
Seguem a NBR 10520:2023 (citações) e convenções do abnTeX2.

### 3.1 Sistema de Footnotes (4 Formatos)

**Nota:** Footnotes são exclusivamente explicativas/terminológicas (NBR
10520:2023 §8.2). NÃO usar para citações referenciais quando em sistema
autor-data.

**Fluxo de decisão — qual tipo de footnote usar:**

```dot
digraph footnote_decision {
    "Primeira ocorrência\nde termo técnico?" [shape=diamond];
    "Definição em\nseção específica?" [shape=diamond];
    "Fonte acadêmica\ndisponível?" [shape=diamond];
    "Definição textual\nnecessária?" [shape=diamond];
    "Tipo 2\n(contextual)" [shape=box];
    "Tipo 1\n(manual + \\cite{})" [shape=box];
    "Tipo 4\n(\\footcite{})" [shape=box];
    "Tipo 3\n(cross-ref)" [shape=box];
    "Sem footnote" [shape=box];

    "Primeira ocorrência\nde termo técnico?" -> "Sem footnote" [label="não"];
    "Primeira ocorrência\nde termo técnico?" -> "Definição em\nseção específica?" [label="sim"];
    "Definição em\nseção específica?" -> "Tipo 3\n(cross-ref)" [label="sim"];
    "Definição em\nseção específica?" -> "Fonte acadêmica\ndisponível?" [label="não"];
    "Fonte acadêmica\ndisponível?" -> "Tipo 2\n(contextual)" [label="não"];
    "Fonte acadêmica\ndisponível?" -> "Definição textual\nnecessária?" [label="sim"];
    "Definição textual\nnecessária?" -> "Tipo 1\n(manual + \\cite{})" [label="sim"];
    "Definição textual\nnecessária?" -> "Tipo 4\n(\\footcite{})" [label="não"];
}
```

**Tipo 1 — Termo técnico inglês com citação**

Pré-condições (TODAS necessárias):
- (a) Termo técnico
- (b) De origem inglesa
- (c) Primeira ocorrência no texto
- (d) Fonte acadêmica disponível para definição

Forma (manual):
```latex
SQL\footnote{
    \textit{SQL} (\textit{Structured Query Language}): linguagem padrão para
    [definição] \cite{fonte}.
}
```

**Tipo 2 — Definição contextual sem citação**

Pré-condições:
- (a) Termo sem fonte acadêmica direta
- (b) Ou definição operacional criada pelo autor do trabalho

Forma:
```latex
sandboxing\footnote{
    Sandboxing: mecanismo de segurança que isola a execução de processos
    em um ambiente restrito...
}
```

**Tipo 3 — Definição com cross-reference**

Pré-condições:
- (a) Termo definido em seção específica do texto
- (b) Remeter o leitor para a seção onde a definição completa se encontra

Forma:
```latex
banco de dados local\footnote{
    Neste trabalho, o termo banco de dados local refere-se à instância...
    conforme detalhado na Seção~\ref{sec:arquitetura}.
}
```

**Tipo 4 — Termo com citação via \footcite{} (alternativa ao Tipo 1)**

Pré-condições:
- (a) Termo técnico/estrangeiro na primeira ocorrência
- (b) Fonte acadêmica disponível
- (c) Definição explícita não é necessária — apenas a referência basta

Forma:
```latex
gamificação\footcite{hamari2014gamification}
```

Resultado: nota de rodapé com "(HAMARI, 2014)" sem definição textual.
Usar quando o termo é autoexplicativo e só precisa da referência.

### 3.2 Citações ABNT (NBR 10520:2023)

Sistema autor-data via `\usepackage[alf]{abntex2cite}`.
Chaves das citações são SEMPRE semânticas e descritivas (ex.:
`hamari2014gamification`, `springboot2024`), NUNCA "sobrenomeAno" literal.

**3.2.1 Citação com autor na sentença (`\citeonline{}`)**

REGRRA: Use `\citeonline{chave}`, NUNCA `\citeauthor{chave} (\citeyear{chave})`.
`\citeonline{}` produz "AUTOR (ano)" corretamente; a alternativa manual
gera saída idêntica no PDF mas é considerada má-prática no abnTeX2.

```latex
Conforme \citeonline{taipalus2018sql}, a formulação de consultas SQL...
```
Resultado: "Conforme TAIPALUS (2018), a formulação..."

**3.2.2 Citação com autor entre parênteses (`\cite{}`)**

```latex
A formulação de consultas SQL é uma tarefa cognitivamente exigente
\cite{taipalus2018sql}.
```
Resultado: "...exigente (TAIPALUS, 2018)."

**3.2.3 Citação direta curta (≤3 linhas)**

Pré-condições: (a) transcrição literal, (b) até 3 linhas.
```latex
"texto transcrito entre aspas duplas" \cite[p.~42]{silva2023}.
```

**3.2.4 Citação direta longa (>3 linhas)**

Pré-condições: (a) transcrição literal, (b) mais de 3 linhas.
Forma: Bloco recuado 4cm, fonte menor, espaçamento simples, sem aspas.
O `\cite{}` DEVE vir APÓS `\end{citacao}`, NUNCA dentro do bloco.

```latex
\begin{citacao}
Texto longo transcrito literalmente, ocupando mais de três linhas...
\end{citacao}
\cite[p.~50]{autor}
```

**3.2.5 Citação indireta**

Forma: Paráfrase + `\cite{}` (paginação opcional). Mesmo parafraseando,
a fonte DEVE ser citada.

```latex
A síntese de Taipalus aponta que os erros em SQL seguem padrões
identificáveis \cite{taipalus2018sql}.
```

**3.2.6 Citação de citação (apud)**

Use `\apud{autor_original}{autor_consultado}` (comando nativo do abnTeX2).
Isso garante que APENAS a obra consultada apareça na bibliografia.

```latex
O conceito de banco de dados relacionais foi introduzido por
\apud{codd1970relational}{date2004sql}.
```

**NUNCA use:** `\cite{original} apud \cite{consultado}` — ambos apareceriam
na bibliografia, violando a NBR 10520.

### 3.3 Ênfase Tipográfica (3 Níveis)

| Nível | Marcação | Uso | Exemplo |
|-------|----------|-----|---------|
| Destaque máximo | `\textbf{}` | Conceito-chave na primeira menção | `\textbf{SQLab}` |
| Destaque médio | `\textit{}` | Termo estrangeiro | `\textit{walkthrough}` |
| Destaque técnico | `\texttt{}` | Código inline | `\texttt{INSERT}` |

**Regra:** `\texttt{}` NÃO é itálico. É fonte monoespaçada para código.
Conceitos-chave DEVEM receber `\textbf{}` na primeira ocorrência no texto.

### 3.4 Primeira Menção de Sigla

Forma: Nome por extenso + abreviação entre parênteses na primeira ocorrência.
```latex
A linguagem Structured Query Language (SQL) consolidou-se...
```

### 3.5 Voz Passiva e Impessoal

- Voz passiva analítica: "foi desenvolvido", "foram definidos"
- Voz passiva sintética: "observou-se", "constatou-se"
- PROIBIDO: primeira pessoa do singular, contrações, coloquialismos

---

## Camada 4: Padrões LaTeX

Implementação técnica usando abnTeX2.

### 4.1 Template Mínimo ABNT

```latex
\documentclass[oneside,12pt,a4paper,chapter=TITLE]{abntex2}
\usepackage[T1]{fontenc}
\usepackage[utf8]{inputenc}     % opcional em TeX Live 2018+
\usepackage{newtxtext,newtxmath}
\usepackage{graphicx}
\usepackage[alf]{abntex2cite}
\usepackage{hyperref}
\hypersetup{hidelinks=true}
\bibliography{bibliografia}
```

### 4.2 Figuras, Tabelas e Quadros

Regra de ouro: `\caption{}` SEMPRE antes de `\label{}`.
```latex
\begin{figure}[ht]
    \centering
    \includegraphics[width=0.8\textwidth]{figuras/imagem.png}
    \caption{Descrição da figura.}
    \label{fig:identificador}
\end{figure}
```

### 4.3 Cross-references

| Comando | Função | Exemplo |
|---------|--------|---------|
| `\ref{label}` | Número do elemento | `Seção~\ref{sec:analise}` |
| `\autoref{label}` | Nome + número automático | "conforme \autoref{fig:arquitetura}" |
| `\pageref{label}` | Número da página | "página~\pageref{cap:impl}" |

### 4.4 Código com \lstlisting

Configurar `\lstdefinestyle` com suporte a acentos (literate) e usar
`\begin{lstlisting}[language=SQL]`.

### 4.5 \todo{} como Metarreflexão

Requer `\usepackage{todonotes}`. Usar para dúvidas metodológicas:
- Dúvida factual: `\todo{é um projeto popular? está ativo?}`
- Dúvida estrutural: `\todo{ta atualizado?}`
- Dúvida de alocação: `\todo{esta seção não poderia ficar em implementação?}`

Para remover na versão final: `\usepackage[disable]{todonotes}`.

### 4.6 Bibliografia ABNT

`\usepackage[alf]{abntex2cite}` + `\bibliography{bibliografia}`.
Chaves semânticas descritivas (hamari2014gamification, springboot2024).
NUNCA use `\bibliographystyle{...}` — é obsoleto e incompatível com abntex2cite.

### 4.7 Formatação Geral do Documento (NBR 14724:2024)

**Margens (ABNT):**
```latex
\usepackage[top=3cm, bottom=2cm, left=3cm, right=2cm]{geometry}
```

**Espaçamento:** 1,5 entre linhas no texto, simples em citações longas,
notas de rodapé e referências.
```latex
\usepackage{setspace}
\OnehalfSpacing
```

**Recuo de parágrafo:** 1,25 cm (1 tab).
```latex
\setlength{\parindent}{1.25cm}
```

**Fonte:** Times New Roman 12pt (já configurado com `newtxtext`).

**Paginação:** Números arábicos a partir da primeira página textual.
Pré-textuais contam mas não são numerados (abntex2 gerencia).

### 4.8 Numeração Progressiva (NBR 6024:2012)

Sistema automático do abnTeX2: `\chapter{}` → 1, `\section{}` → 1.1,
`\subsection{}` → 1.1.1, até a quinária (1.1.1.1.1).

```latex
\chapter{Primeira}                                % 1
\section{Segunda}                                  % 1.1
\subsection{Terceira}                              % 1.1.1
\subsubsection{Quarta}                             % 1.1.1.1
\paragraph{Quinta}  % (requer \setcounter{tocdepth}{5})  % 1.1.1.1.1
```

**Regras:**
- Seções primárias e secundárias sempre começam em página ímpar (ou nova
  página, conforme `openright`/`openany` no `\documentclass`)
- Títulos sem numeração: resumo, abstract, listas, sumário, referências,
  apêndices, anexos
- `\paragraph{}` exige quebra de linha manual — usar com moderação

### 4.9 Equações e Fórmulas

Para TCCs de engenharia/ciência da computação:
```latex
\usepackage{amsmath}

\begin{equation}
    f(x) = \frac{1}{\sigma\sqrt{2\pi}} e^{-\frac{(x-\mu)^2}{2\sigma^2}}
    \label{eq:distribuicao}
\end{equation}
```

**Regras:** Equação centralizada, numeração à direita entre parênteses.
Menções no texto: "conforme \autoref{eq:distribuicao}".

### 4.10 Entradas de Referência (BibTeX — NBR 6023:2025)

Exemplos de entradas no arquivo `.bib` com chaves semânticas:

```bibtex
@article{taipalus2018sql,
    author    = {Taipalus, T. and others},
    title     = {SQL query formulation errors},
    journal   = {Journal of Systems and Software},
    year      = {2018},
    volume    = {175},
}

@book{date2004sql,
    author    = {Date, C. J.},
    title     = {An Introduction to Database Systems},
    edition   = {8},
    publisher = {Addison-Wesley},
    year      = {2004},
}

@inproceedings{sahay2019blood,
    author    = {Sahay, A. and others},
    title     = {Blood Donation Management System},
    booktitle = {Proc. of Intl. Conf. on Computing},
    year      = {2019},
}

@online{springboot2024,
    author    = {{Spring}},
    title     = {Spring Boot Reference Documentation},
    url       = {https://spring.io/projects/spring-boot},
    year      = {2024},
}
```

**Regras:**
- Chave semântica: `sobrenomeAnoTema` (ex.: `taipalus2018sql`)
- NUNCA use chaves numéricas ou "autorAno" sem tema
- `@online` para páginas e documentações web
- Acentos e caracteres especiais vão diretamente no campo (codificação UTF-8)

---

## Antipadrões e Erros do TCC Fonte

| Erro | Correção |
|------|----------|
| `\label{}` antes de `\caption{}` em 3 figuras | `\caption` → `\label` |
| `\label{}` sem `\caption{}` em 1 figura | Adicionar `\caption` |
| Inconsistência `\textit` vs `\emph{}` | Padronizar com `\textit` |
| `\todo{}` sem pacote todonotes | Adicionar `\usepackage{todonotes}` |
| `\bibliographystyle{abnt}` obsoleto | Substituir por abntex2cite |
| `(\cite{ref})` duplicando parênteses | Remover parênteses externos |
| `\citeauthor + \citeyear` em vez de `\citeonline` | Substituir por `\citeonline{}` |
| `\cite{orig} apud \cite{cons}` | Substituir por `\apud{orig}{cons}` |
| `\usepackage{times}` depreciado | Substituir por `\usepackage{newtxtext,newtxmath}` |
| Faltando `\usepackage{graphicx}` | Adicionar ao preâmbulo |
| Sem `\usepackage{setspace}` | Adicionar `\OnehalfSpacing`|
| Resumo sem palavras-chave | Adicionar `\textbf{Palavras-chave}: ...` |
| Entrada .bib com chave numérica | Substituir por chave semântica (`sobrenomeAnoTema`)|

---

## Checklist de Verificação Pós-Escrita

### Estrutura (NBR 14724, NBR 6024)
- [ ] Capítulo/seção primária abre com "Este Capítulo apresenta..."
- [ ] Introdução abre com afirmação categórica, NÃO com "Este capítulo"
- [ ] Introdução completa: contextualização → problema → análise → proposta → objetivos → organização
- [ ] Conclusão completa: retomada → síntese → limitações → trabalhos futuros
- [ ] Objetivos específicos começam com verbo no infinitivo
- [ ] Numeração progressiva até quinária (NBR 6024:2012)
- [ ] Elementos pré-textuais completos (capa → folha rosto → aprovação → resumo → listas → sumário)
- [ ] Resumo: parágrafo único, 150-500 palavras, sem citações (NBR 6028:2021)
- [ ] Abstract: mesma estrutura do resumo, em inglês
- [ ] Apêndices e anexos rotulados com letras maiúsculas (A, B, C...)

### Citações (NBR 10520:2023)
- [ ] Toda citação direta curta (≤3 linhas) entre aspas duplas
- [ ] Toda citação direta longa (>3 linhas) em bloco recuado 4cm com \cite{} APÓS \end{citacao}
- [ ] Toda citação indireta tem \cite{} mesmo sendo paráfrase
- [ ] \citeonline{} (NUNCA \citeauthor + \citeyear) para autor na sentença
- [ ] \cite{} para autor entre parênteses
- [ ] \apud{orig}{cons} para citação de segunda mão (NUNCA \cite{} apud \cite{})
- [ ] Chaves das citações são semânticas, não "sobrenomeAno" literais
- [ ] \footcite{} só para termos autoexplicativos com referência — Tipo 1 manual para definição + citação

### Footnotes
- [ ] Todo termo técnico na primeira ocorrência tem footnote ou \footcite{}
- [ ] Tipo de footnote (1/2/3/4) correto conforme pré-condições
- [ ] Footnotes não conflitam com sistema autor-data (só explicativas)

### Tipografia e Registro
- [ ] Código inline usa \texttt{}, não \textit{}
- [ ] Conceitos-chave usam \textbf{} na primeira menção
- [ ] Primeira ocorrência de sigla: nome por extenso + (sigla)
- [ ] NENHUMA ocorrência de primeira pessoa do singular
- [ ] Hedging acadêmico em afirmações analíticas
- [ ] Conectores temáticos variados (não só "Além disso")

### LaTeX
- [ ] Classe abntex2, pacote abntex2cite[alf]
- [ ] Template: newtxtext+newtxmath (não times), graphicx carregado
- [ ] Margens: 3/2/3/2 (geometry), espaçamento 1.5 (setspace)
- [ ] \caption{} sempre antes de \label{} em floats
- [ ] Todos os \ref{} têm \label{} correspondente
- [ ] \usepackage{todonotes} para \todo{}
- [ ] \bibliographystyle NÃO usado (abntex2cite no lugar)
- [ ] \cite{} não tem parênteses externos extras
- [ ] Verbete .bib: @article, @book, @inproceedings, @online com chaves semânticas

---

## Módulo de Análise de Corpus

Como extrair padrões estilísticos de QUALQUER TCC:

1. **Identificar classe e pacotes** — abntex2, report, abntex2cite, natbib?
2. **Mapear abertura de capítulos** — Introdução difere dos demais?
3. **Catalogar footnotes** por função (definição, explicação, cross-ref, footcite)
4. **Extrair conectores temáticos** — 5-8 mais frequentes
5. **Identificar sistema de ênfase** — \textbf, \textit, \texttt
6. **Verificar citações** — sistema, formato de chaves, citeonline vs cite, apud
7. **Documentar inconsistências** — erros para não replicar

---

## Rationalization Table

| Excusa | Realidade |
|--------|-----------|
| "\citeauthor + \citeyear" é a mesma coisa | É redundante — \citeonline{} já faz isso. Use \citeonline{} |
| "\cite{} apud \cite{}" funciona | Ambos vão para a bibliografia. Use \apud{}{} |
| "\footcite{} serve para tudo" | Só para termos autoexplicativos. Definições textuais exigem Tipo 1 manual |
| "Colocar \cite{} entre parênteses é mais claro" | \cite{} já produz (AUTOR, ANO). Parênteses externos duplicam |
| "Posso escrever em markdown e converter depois" | Não misture. Saída deve ser LaTeX puro |

## Red Flags - Pare e Consulte a Skill

- Usou `\citeauthor{} + \citeyear{}` → substitua por `\citeonline{}`
- Usou `\cite{} apud \cite{}` → substitua por `\apud{}{}`
- Colocou `\cite{}` dentro de `(\cite{})` → remova parênteses externos
- Colocou `\cite{}` dentro de `\begin{citacao}...\end{citacao}` → mova para DEPOIS
- Usou `\bibliographystyle{abnt}` → remova, use abntex2cite
- Escreveu "Este capítulo" na Introdução → remova, comece com afirmação direta
- Misturou markdown com LaTeX → reescreva tudo em LaTeX puro
- Usou `\usepackage{times}` → substitua por `\usepackage{newtxtext,newtxmath}`
- Esqueceu `\usepackage{graphicx}` mas usou `\includegraphics` → adicione ao preâmbulo
- Esqueceu `\usepackage{setspace}` → adicione e configure `\OnehalfSpacing`
- Resumo sem palavras-chave ou com citações → remova citações, escreva palavras-chave
- Entrada .bib com chave numérica → substitua por chave semântica (`sobrenomeAnoTema`)
- Faltando elementos pré-textuais obrigatórios → revise: capa → folha rosto → aprovação → resumo → listas → sumário
