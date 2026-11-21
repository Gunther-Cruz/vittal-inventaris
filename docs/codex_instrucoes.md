# Instrucoes para o Codex - VITTAL Inventaris

## Processo vigente desde 2026-10-22

Ler [processo-desenvolvimento.md](processo-desenvolvimento.md). O chat 01 passou
a atuar exclusivamente como Tech Lead / Arquiteto; a implementacao cabe ao chat
02 - Software Engineer / DEV, ja atuante nos pacotes de correcao.
Reviewer e QA sao independentes;
o responsavel define prioridades/regras e aceita entregas. A antiga atribuicao
generica de implementar neste chat foi substituida por essa divisao de papeis.
As regras tecnicas abaixo permanecem vigentes; instrucoes de implementacao
aplicam-se ao DEV quando houver tarefa autorizada, nao a toda conversa.

Atualizacao do responsavel em 2026-11-17: testes/probes/HTTP/migrations de validacao
sao preparados/executados somente pelo QA. DEV implementa e entrega diff/fontes/
riscos; Code Reviewer revisa estaticamente engenharia/arquitetura e encaminha
ao QA qualquer cenario que precise de execucao. Nao executar testes em DEV/03,
mesmo que tarefa ou skill anterior os solicite. Preservar evidencias antigas;
nao apagar ou relaxar testes. Isso substitui a execucao DEV descrita abaixo,
sem mudar a responsabilidade documental do Tech Lead ou o aceite QA/03.

Delimitacao aprovada em 2026-10-27: DEV entrega implementacao, testes e
relatorio/evidencias da tarefa. Documentacao tecnica consolidada (inclusive
README/docs), diagramas, progresso, refinamentos e checklists sao atualizados
pelo Tech Lead apos sua analise e o retorno QA. DEV aponta o que precisa mudar
nesses registros, mas nao os edita por uma autorizacao generica de implementar.
Comentarios/docstrings do codigo e relatorios/scripts de evidencia proprios
continuam parte da entrega DEV. Edicoes documentais anteriores permanecem
preservadas; esta regra vale para proximas tarefas, sem reversao automatica.

Comecar pelo [indice documental](README.md) e pelo
[catalogo de decisoes](decisoes-vigentes.md). Copias em docs/historico sao acervo,
nao instrucoes vigentes. A [matriz de estado](estado-e-rastreabilidade.md) separa
implementacao, resultados anteriores e aceite; conferir a versao novamente.

O direcionamento reafirmado e inventario util, historico, dashboards e login
Google institucional, preservando chamados, OSs e todo trabalho em andamento.
Antes de atuar, conferir a raiz Git, branch, commit e alteracoes locais; a pasta
pai tambem possui repositorio. `local/` contem memoria/checklists e nao vai ao Git.

## Contexto

O VITTAL Inventaris e um sistema web de apoio a decisao para gestao de inventario e manutencao de computadores em instituicoes publicas de ensino.

A arquitetura definida e um monolito modular em camadas.

O projeto nao deve ser tratado como um helpdesk generico. Ele precisa atender ao contexto institucional do campus, com organizacao por laboratorio, historico de ativos, relatorios por laboratorio e modelo, e dashboards voltados a tomada de decisao.

## Stack

Atualizacao de 2026-10-28: GLPI foi retirado da integracao planejada.
As mencoes condicionais e regras de sincronizacao abaixo preservam o desenho
anterior; nao autorizam integrar GLPI nem remover codigo/campos nesta tarefa.
Ver decisoes-glpi.md. A arquitetura Flask/PostgreSQL permanece inalterada.

- Python
- Flask
- PostgreSQL
- Docker
- SQLAlchemy
- Alembic/Flask-Migrate
- Flask Templates
- Dash/Plotly e Pandas planejados para indicadores, ainda nao implementados
- GLPI somente se adotado, via camada de integracao

## Regras obrigatorias

1. Nao criar microservicos.
2. Nao usar React nesta fase inicial.
3. PostgreSQL e a fonte de verdade.
4. GLPI e apenas subsistema integrado.
5. Salvar primeiro no PostgreSQL e sincronizar depois com GLPI.
6. Integracao com GLPI deve ficar somente em `app/integrations/`.
7. Controllers nao devem conter regra de negocio pesada.
8. Services executam casos de uso.
9. Repositories isolam persistencia.
10. Domain, models e enums representam o dominio.
11. Nao chamar API do GLPI diretamente em controllers.
12. Nao alterar a arquitetura sem explicar antes.
13. Antes de modificar arquivos, apresentar plano curto de alteracao.
14. Depois de modificar arquivos, apresentar resumo, comandos de teste e sugestao de commit.
15. Nao criar campos, entidades ou relacionamentos fora das fontes tecnicas sem explicar antes.
16. Nao tratar o GLPI como banco principal ou origem principal de edicao.
17. Nao persistir aluno como usuario do sistema na versao atual.
18. Nao trocar `controllers/` por `routes/` na organizacao arquitetural principal.

## Convencao de nomenclatura do codigo

Para codigo Python novo, use nomes em ingles para classes, metodos, atributos e
variaveis, seguindo as convencoes ja adotadas nos blocos recentes. Preserve os
nomes de tabelas e colunas em portugues definidos pelo DER e os valores de
enums persistidos ou contratos existentes. Nao renomeie o codigo antigo do
Bloco 1 nem traduza contratos ou dados persistidos por esta orientacao. Uma
padronizacao retroativa exige tarefa e verificacao proprias. Esta convencao nao
define o idioma da interface nem da documentacao.

## Decisoes consolidadas do projeto

### Sistema principal

O VITTAL e o sistema principal da solucao.

Ele concentra:

- interface;
- regras de negocio;
- autenticacao;
- historicos;
- dashboards;
- indicadores;
- organizacao institucional dos dados.

### Banco principal

O PostgreSQL do VITTAL e a fonte de verdade.

Tudo que for central para o dominio deve existir primeiro no banco do VITTAL, mesmo quando houver sincronizacao com o GLPI.

### GLPI

O GLPI foi inicialmente previsto como subsistema auxiliar de apoio para:

- inventario tecnico;
- chamados.

A integracao deve ser encapsulada por adaptador proprio, com client, mapper e adapter.

A adocao efetiva permanece em avaliacao, conforme o historico dos blocos de ativos.
Esta previsao nao autoriza iniciar integracao nem condicionar o VITTAL ao GLPI.

### Regras de dominio importantes

- Laboratorio e fixo.
- Estacao de trabalho e fixa dentro do laboratorio.
- Gabinete e monitor sao ativos separados.
- Gabinete e monitor podem mudar de estacao e precisam de historico.
- Chamado e um conceito unico. A previsao inicial de estacao/laboratorio foi
  ampliada no Bloco 8 para laboratorio, estacao, gabinete e monitor; diagramas
  ainda precisam de reconciliacao, sem reverter o comportamento automaticamente.
- O tipo de problema entra na ordem de servico, nao no chamado inicial.
- Historico e requisito central do projeto.
- O sistema nao e de monitoramento em tempo real.

## Fluxo de trabalho esperado

Cada tarefa deve ter escopo pequeno e criterios de aceite claros.

O Codex deve evitar alteracoes fora do pedido.

O Codex deve preferir implementacoes incrementais que preservem a arquitetura ja aprovada.

## Fontes tecnicas obrigatorias

Antes de criar models, migrations, services, repositories ou endpoints, o Codex deve consultar os documentos em `docs/`:

- `docs/arquitetura.md`
- `docs/modelo-relacional.md`
- `docs/diagrama-classes.md`
- `docs/casos-uso.md`
- `docs/decisoes-glpi.md`
- `docs/contratos-json.md`

## Hierarquia das fontes

- O DER Revisado e a fonte principal para nomes de tabelas, campos, chaves e relacionamentos.
- O Diagrama de Classes e a fonte principal para organizacao do dominio, responsabilidades, enums e services.
- Os Casos de Uso sao a fonte principal para ordem dos fluxos funcionais e comportamento dos atores.
- A Arquitetura e a fonte principal para organizacao em camadas, papel de cada modulo e decisao de persistencia e sincronizacao.

## Estrutura arquitetural esperada

O projeto deve caminhar para uma estrutura parecida com esta:

```text
app/
  __init__.py
  controllers/
  services/
  domain/
    models/
    enums.py
  repositories/
  integrations/
  dashboards/
  templates/
  static/
  config/
migrations/
tests/
run.py
```

## Registro historico: orientacao para bootstrap inicial

As tarefas abaixo ja possuem implementacao. Preservam o planejamento original e
nao representam a proxima tarefa nem autorizam recriar o projeto.

As tarefas 3 e 3.1 devem preparar a base da aplicacao sem inventar funcionalidade fora de escopo.

### Tarefa 3

Objetivo:

- criar o bootstrap Flask alinhado a arquitetura aprovada.

Entregas esperadas:

- `app/__init__.py` com app factory;
- estrutura inicial de pastas em camadas;
- configuracao central minima;
- registro inicial de blueprint ou controller simples;
- endpoint de health check;
- `run.py` ou ponto de entrada equivalente;
- base pronta para depois conectar SQLAlchemy e migrations.

### Tarefa 3.1

Objetivo:

- refinar o bootstrap para deixar a base pronta para crescimento controlado.

Entregas esperadas:

- placeholders ou arquivos-base coerentes para `controllers`, `services`, `repositories`, `integrations` e `domain`;
- organizacao clara de configuracao;
- dependencias basicas definidas;
- documentacao curta de execucao local, se necessario.

## Comportamento esperado do DEV em tarefa autorizada

Ao implementar tarefas neste projeto, o DEV deve:

1. ler primeiro os documentos tecnicos;
2. explicar rapidamente o plano;
3. implementar apenas o que foi pedido;
4. validar a coerencia com arquitetura, DER, classes e casos de uso;
5. informar como testar;
6. sugerir mensagem de commit.

Se houver duvida entre uma ideia nova e o material do projeto, o Codex deve priorizar os documentos tecnicos e explicar a divergencia antes de seguir.

## Atualização de aceite — 2026-11-15

Conforme decisão expressa do responsável, não pedir nova confirmação de aceite
para entrega autorizada com pareceres finais favoráveis de QA e Code Reviewer
na mesma versão, sem erros/correções obrigatórias pendentes. Tech Lead confere
fontes, registra aceite e continua a sequência aprovada. Erro volta ao DEV;
novas decisões de produto ou ampliação real de escopo continuam com o responsável.
Ver a regra detalhada em processo-desenvolvimento.md. Orientações anteriores
sobre aceite humano obrigatório devem ser lidas com essa substituição.
