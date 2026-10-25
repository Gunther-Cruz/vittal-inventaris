# Backlog do VITTAL Inventaris

Este backlog registra o andamento macro do projeto. Ele nao substitui os documentos tecnicos do TCC nem o checklist local de trabalho.

## Estado do desenvolvimento em 2026-10-22

O [processo vigente](processo-desenvolvimento.md) separa Tech Lead, DEV, Reviewer,
QA e aceite pelo responsavel. A prioridade atual e inventario utilizavel,
historico, dashboards e Google institucional, preservando manutencao e OS.

| Frente | Estado observado | Proxima dependencia |
| --- | --- | --- |
| Usuarios, estrutura fisica e inventario | Implementados, com testes e relatos historicos | Revisao independente e refinamentos priorizados |
| Alocacao de ativos | Vinculo/desvinculo e historico implementados | Preservar invariantes e verificar concorrencia |
| Tipos de problema | Commit `77c03fe` | Preservar separacao da abertura publica de chamado |
| Chamados | Commit `c72be7e` | Reconciliar documentacao e evidencias de QA |
| OS / Bloco 9 | Implementacao local na main, nao commitada na fotografia | Revisao, triagem e aceite; nao recriar o modulo |
| Historico tecnico / Bloco 10 | Discussao e decisao 1 OS -> N registros; sem implementacao | Fechar regras de alvo, lote, componentes, classificacao e modelagem |
| Mapa e uso do inventario | Navegacao basica; frontend final pendente | Definir fluxo visual e eventual importacao JSON |
| Dashboards | Somente tela de permissao | Definir perguntas gerenciais, indicadores e dados |
| Google institucional | Objetivo vigente, nao implementado | Definir identidade, provisionamento, perfis e ambiente |
| GLPI | Integracao em avaliacao, sem implementacao | Decidir utilidade e escopo antes de integrar |

Esta atualizacao documental nao incluiu execucao de suite ou validacao do banco.
Evidencias anteriores e divergencias estao em `local/panorama-desenvolvimento.md`.
A proxima frente sera escolhida apos validacao do Bloco 9, revisao geral e triagem.

## Registro anterior: entregas da base

- Criar documentacao tecnica base.
- Criar Dockerfile e docker-compose.
- Criar bootstrap Flask.
- Configurar PostgreSQL como banco principal do projeto.
- Configurar SQLAlchemy.
- Configurar Alembic/Flask-Migrate.
- Criar migration real da tabela `usuario`.
- Implementar autenticacao por sessao.
- Implementar protecao CSRF.
- Implementar controle de acesso por perfil.
- Implementar criacao do primeiro coordenador por CLI.
- Implementar criacao web de usuarios por coordenador.
- Implementar testes automatizados do modulo de autenticacao e usuarios.

## Registro anterior: sequencia prevista apos bootstrap

Esta lista preserva o planejamento da epoca. Itens de inventario ja foram
implementados; nao e a ordem vigente. Consultar a tabela de estado acima.

1. Revisar DER completo antes de novos models.
2. Implementar models iniciais do inventario conforme DER e Diagrama de Classes.
3. Gerar migrations dos models de inventario.
4. Criar repositories e services de inventario.
5. Criar controllers e telas iniciais do inventario.
6. Implementar importacao JSON quando o contrato real estiver confirmado.
7. Implementar integracao GLPI somente apos persistencia local estar consolidada.
8. Implementar dashboards e relatorios em etapa propria.

## Registro anterior: limites da etapa de bootstrap

Microservicos, React e JWT continuam fora do direcionamento. A restricao abaixo
a models era condicao da etapa inicial, nao proibicao atual dos modulos existentes.

- Microservicos.
- React.
- JWT.
- Integracao real com GLPI.
- Models de laboratorio, estacao, gabinete, monitor e manutencao antes da validacao do DER completo.
