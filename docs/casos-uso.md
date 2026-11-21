# Casos de Uso

Os Casos de Uso orientam os fluxos funcionais do VITTAL Inventaris.

Este documento registra que a ordem de implementacao das funcionalidades deve ser guiada pelos casos de uso definidos nos documentos tecnicos do projeto.

## Referencia funcional vigente

A [politica de acesso por capacidade](decisoes-vigentes.md) consolida as decisoes
dos blocos. A [matriz de estado](estado-e-rastreabilidade.md) diferencia fluxos
implementados, defeitos e previsoes. As [versoes graficas de 2026-10-28](Diagramas%20Atualizados/Casos%20de%20Uso/README.md)
substituem os cinco arquivos de atores antes presentes na raiz de docs.
Fontes e imagens anteriores foram preservadas em historico; revisao independente
das novas versoes pendente. Diagramas nao concedem permissoes executaveis.

Coordenador gerencia usuarios, laboratorios, estacoes e tipos de problema, mas
apenas consulta inventario tecnico/alocacoes/OS. Tecnico opera esses ultimos.
Professor consulta contexto laboratorial e abre chamado, sem inventario tecnico
ou fila interna. No codigo atual, cadastro web permanece restrito ao coordenador.
Em 2026-10-28 o responsavel decidiu manter o autocadastro do professor como
planejado: identidade/elegibilidade institucional devem ser verificadas e aluno
nao recebe conta. Liberacao automatica ou aprovacao pelo coordenador ainda em
decisao, sem implementacao autorizada nesta revisao grafica.
Dashboards analiticos/historicos ampliados citados abaixo permanecem planejados.

## Evolucao dos casos de uso em 2026-10-22

As secoes de ordem inicial/escopo inicial abaixo preservam o planejamento do
bootstrap. A continuidade atual segue [processo-desenvolvimento.md](processo-desenvolvimento.md)
e [backlog.md](backlog.md), com escolha do responsavel apos revisao independente.

Os diagramas anteriores tinham heranca Coordenador -> Tecnico e autocadastro
sem distinguir planejamento de implementacao. Na revisao de 2026-10-28,
a heranca operacional foi retirada. A versao sintetica aprovada para apresentacao
usa macrocasos, sem notas, cores de planejamento ou heranca entre atores.
Autocadastro e outras previsoes constam do escopo funcional, sem representar
entrega concluida; sua situacao permanece explicita nesta documentacao.
Gerenciar cadastro de estacoes nao inclui movimentar equipamentos: a alocacao
pertence a Gerenciar inventario, exclusivo do tecnico. Coordenador consulta
inventario e OS, sem executar essas operacoes.
Nao ampliar permissoes automaticamente para seguir diagramas historicos.

## Papel dos casos de uso

Os Casos de Uso orientam:

- fluxos funcionais;
- ordem de implementacao;
- atores;
- permissoes;
- entradas e saidas esperadas;
- principais interacoes do sistema;
- comportamento esperado em cenarios de sucesso e falha.

## Atores principais

O projeto consolida quatro atores:

- `Aluno`
- `Professor`
- `Tecnico`
- `Coordenador`

## Regras gerais de atores

### Aluno

Ator de uso publico e simplificado.

Papel esperado:

- visualizar estado basico das estacoes;
- registrar chamado;
- nao atuar como usuario autenticado persistido.

### Professor

Ator autenticado com visao ampliada do contexto laboratorial.

Papel esperado:

- registrar chamado;
- visualizar estado dos laboratorios;
- acompanhar contexto dos chamados do laboratorio;
- acessar relatorios e dashboards compativeis com seu perfil.

### Tecnico

Ator operacional central do sistema.

Papel esperado:

- gerenciar chamados;
- abrir e conduzir ordens de servico;
- registrar manutencao;
- gerenciar inventario;
- movimentar ativos;
- manter coerencia entre estado real e estado registrado.

### Coordenador

Ator gerencial voltado a analise e apoio a decisao.

Papel esperado:

- consultar inventario;
- acompanhar manutencoes;
- visualizar relatorios;
- visualizar dashboards e indicadores.

## Regras funcionais importantes

### Camada publica minima

O sistema deve permitir uma visualizacao basica do estado dos laboratorios e estacoes sem exigir autenticacao forte para tudo.

Essa camada publica existe para facilitar consulta simples e registro de ocorrencias.

### Chamado como conceito unico

O projeto nao deve criar dois conceitos totalmente separados para chamado de estacao e chamado de laboratorio.

Existe um unico caso de uso de registrar chamado, com diferenca de contexto:

- chamado de estacao;
- chamado de laboratorio;
- chamado de gabinete;
- chamado de monitor.

A ampliacao para ativos foi implementada no Bloco 8 e consta dos casos de uso
atualizados. Prioridade especial para professor, citada a seguir, permanece
planejada e nao implementada: nao confundir previsao com regra ja aplicada.

### Professor com relevancia institucional

Prioridade superior para professor e uma previsao para especificacao futura.
Nao ha campo/politica de prioridade implementados no chamado atual.

### Tecnico como principal agente de atualizacao

A maior parte das alteracoes estruturais e operacionais deve passar pelo tecnico.

### Coordenador como usuario analitico

O coordenador nao e o foco da manutencao operacional. Seu papel esta mais ligado a leitura gerencial dos dados.

## Nucleos funcionais do sistema

Os casos de uso consolidados apontam para estes nucleos:

- autenticacao;
- registrar chamado;
- consultar status;
- visualizar estado dos equipamentos;
- gerenciar chamados;
- gerenciar inventario;
- registrar manutencao;
- mover equipamento;
- visualizar historico;
- gerar relatorios;
- visualizar dashboards.

## Regras de implementacao

- Controllers devem apenas coordenar entrada e saida das requisicoes.
- Services devem executar os casos de uso.
- Repositories devem ser usados pelos services para persistencia e consulta de dados.
- Integracoes externas, quando aprovadas, devem usar a camada de integracao, nunca diretamente os controllers. GLPI saiu da integracao planejada em 2026-10-28; a ordem inicial abaixo e historica.

## Registro historico: ordem funcional sugerida para o backend

A ordem abaixo e planejamento inicial, nao fila atual de trabalho. GLPI depende
de decisao de adocao; consultar backlog para frentes e dependencias vigentes.

Para a implementacao incremental do backend, a ordem faz sentido ser:

1. Bootstrap da aplicacao Flask.
2. Configuracao do PostgreSQL.
3. Integracao com SQLAlchemy.
4. Migrations.
5. Models iniciais do inventario.
6. Endpoints basicos.
7. Importacao JSON.
8. Integracao GLPI.

Essa ordem respeita a necessidade de estruturar primeiro a base do sistema antes da integracao externa.

## Registro historico: escopo inicial

Na fase inicial do projeto, o foco deve permanecer em:

- estrutura do backend;
- organizacao arquitetural correta;
- preparacao da aplicacao para banco e futuras migrations;
- implementacao incremental coerente com os casos de uso.

Funcionalidades futuras devem ser implementadas conforme os casos de uso priorizados, sem adicionar fluxos fora do escopo aprovado.
