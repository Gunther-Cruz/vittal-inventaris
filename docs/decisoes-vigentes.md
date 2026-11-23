# Decisões vigentes

Atualizado em 2026-11-22. Este documento lista somente as decisões do
responsável que valem hoje. Trechos substituídos, propostas abandonadas,
anotações de processo e pendências antigas foram retirados e estão preservados em
[decisoes-vigentes-antes-limpeza-20261122.md](historico/decisoes-vigentes-antes-limpeza-20261122.md).
O estado da implementação e as evidências ficam em
[estado e rastreabilidade](estado-e-rastreabilidade.md); decisão não equivale a
implementação, teste ou aceite. Ver [estados de leitura](README.md).

## 1. Produto, escopo e processo

- **Produto:** inventário e manutenção de computadores em instituição pública de
  ensino, com foco no Pavilhão 10 do IFRS, para apoio à decisão. Não é helpdesk
  genérico nem monitoramento em tempo real.
- **Prioridades:** inventário utilizável, histórico rastreável, indicadores úteis
  e Google institucional, preservando chamados e OS.
- **Arquitetura:** monólito modular em camadas, uma aplicação Flask com templates
  HTML/CSS/JS; PostgreSQL como fonte de verdade; acesso síncrono via SQLAlchemy;
  schema por Alembic/Flask-Migrate. Sem microsserviços, React ou acesso assíncrono.
  A implementação não é declarada DDD completo, Clean Architecture pura nem API
  REST completa.
- **Idioma:** o código Python usa nomes em inglês; o banco e as telas ficam em
  português; contratos, valores persistidos e nomes relacionais existentes são
  preservados. Toda mensagem que chega ao usuário é em português.
- **GLPI** foi retirado da integração planejada (2026-10-28); permanece só como
  estudo comparativo.
- **Entrega atual:** Docker local com PostgreSQL na máquina do responsável.
  Implantação institucional é futura (item 8).
- **Recorte da entrega** (2026-11-18/19): recebimento de coletas por JSON e login
  por senha local. A integração com o Telemetry (etapa 17) e a ativação do login
  Google (etapa 18) ficam para depois do recorte. Ordem: núcleo corrigido e
  validado (etapa 20), indicadores (etapa 19), validação integrada e demonstração
  (etapa 20), integrações.
- **Aceite** (2026-11-15): entrega no escopo autorizado, liberada por QA e Code
  Reviewer sobre a mesma versão, sem erro ou correção obrigatória pendente,
  recebe aceite sem nova confirmação humana. Parecer parcial, teste verde do DEV
  ou revisão só do plano não bastam. Novas regras e ampliações de escopo
  continuam com o responsável.
- **Execução de testes:** só o QA executa testes, probes, HTTP, concorrência e
  migrations de teste. O DEV entrega diff e riscos; o Reviewer faz revisão estática.
- **Gravidade** (2026-11-22): corrigir antes de fechar o que causa erro 500 em
  fluxo normal, dado errado em uso comum, falha de segurança ou lentidão que trava
  a tela; corrigir se for barato o que é só mensagem ou aparência; aceitar e
  documentar disputa rara entre dois usuários privilegiados sem dado corrompido;
  cortar o que está fora do recorte. Concorrência em chamado público pesa mais.
- **Relato de achados:** cada defeito é relatado com o que é, exemplo de proposta,
  exemplo prático na aplicação (como era e como fica) e impacto com prova.

## 2. Identidade e acesso

- **Perfis persistidos:** PROFESSOR, TECNICO e COORDENADOR. Aluno é ator público,
  não usuário persistido.
- **Autenticação:** sessão com hash de senha, Flask-Login e CSRF; não JWT. Perfil,
  atividade e permissões do Inventaris valem qualquer que seja o login. Usuário
  inativo não tem acesso.
- **Criação de contas:** vale a criação administrativa pelo coordenador. O
  primeiro coordenador é criado por CLI: `auth criar-coordenador-inicial` pede a
  senha (nenhuma senha fica no código) e é recusado em produção; em instalação
  real usa-se `auth criar-usuario` com perfil COORDENADOR e senha definidos por
  quem instala. Os comandos administrativos de terminal continuam como caminhos
  explícitos.
- **Conta institucional (etapa 18):** professores e técnicos solicitam a própria
  conta com e-mail institucional; o perfil pedido depende de aprovação do
  coordenador. Verificar o e-mail e a elegibilidade do perfil são etapas
  distintas, e e-mail digitado não é prova. Aluno informa e-mail no chamado
  público para contato e protocolo, sem conta interna.
- **Coordenador:** não pode desativar a própria conta, e o último coordenador
  ativo não pode ser rebaixado nem desativado. Coordenador não é superclasse
  operacional de técnico.

Política de acesso por capacidade:

| Capacidade | Público | Professor | Técnico | Coordenador |
| --- | --- | --- | --- | --- |
| Laboratórios/estações ativos no fluxo público | Consulta básica | Consulta básica | Consulta básica | Consulta básica |
| Laboratórios/estações internos | Não | Consulta | Gerencia | Gerencia |
| Usuários pela web | Não | Não | Não | Gerencia |
| Inventário técnico de gabinete/monitor | Não | Não | Consulta, cadastra e edita | Consulta |
| Vínculo/desvínculo de ativos | Não | Não | Executa | Consulta |
| Solicitações de cadastro (coletas) | Não | Não | Opera | Não opera |
| Tipos de serviço | Não | Não | Gerencia | Gerencia |
| Abrir chamado e consultar protocolo | Sim | Sim | Sim | Sim |
| Fila interna de chamados | Não | Não | Consulta e assume | Consulta; muda status só em exceção administrativa |
| OS interna | Não | Não | Cria e executa | Consulta |
| Dashboard | Não | Com permissão adicional | Com permissão adicional | Por perfil |

## 3. Estrutura física e ativos

- **Estação** é um posto físico fixo dentro de um laboratório, inclusive quando
  dois postos dividem uma mesa. Infraestrutura do posto (tomada, rede, parte da
  mesa) pode motivar chamado de estação. Pavilhão é atributo do laboratório.
  Gabinete e monitor são ativos móveis, e trocá-los de posto não muda a estação.
- **Código da estação** é único por laboratório. As posições são calculadas em
  matriz de quatro colunas; o usuário não informa X/Y. Criar e arquivar estações
  são operações normais. A edição comum só altera observações: não renomeia, não
  troca de laboratório e não edita a posição.
- **Retenção:** laboratório pode ser desativado, com cadastro preservado. A
  retirada de uso de estação é sempre por arquivamento, inclusive se nunca foi
  usada. Não há exclusão física de laboratório, estação, gabinete ou monitor, nem
  de seu histórico de movimentação. O descarte de gabinete e monitor segue o fluxo
  de descarte de ativos.
- **Inatividade:** para arquivar estação, primeiro retira-se ou realoca-se os
  ativos vinculados. Em laboratório inativo ou estação arquivada ficam bloqueados
  novas alocações e novos chamados; seguem permitidos a retirada de ativos, a
  consulta ao histórico e a conclusão de OS já abertas. Não se reativa estação
  enquanto o laboratório dela estiver inativo. OS avulsa em local inativo é
  permitida. Inativos não aparecem na navegação pública.
- **Gabinete:** patrimônio vem do Telemetry (texto, preservando zeros).
  Fabricante e modelo são exclusivamente manuais e obrigatórios na confirmação.
  Número de série, lote e observação são opcionais, editáveis e apagáveis (apagar
  grava nulo). Fonte: modelo obrigatório, potência nominal em watts obrigatória
  (inteiro positivo), bivolt opcional (sim, não ou desconhecido). Data de compra
  foi retirada de gabinete e monitor.
- **Monitor:** após o cadastro, só o modelo pode ser corrigido, sem tabela de
  auditoria. Reparo é registrado na OS; substituir o monitor segue a movimentação.
- **Conexão de vídeo:** HDMI, VGA, DISPLAYPORT, DVI, USB_C ou OUTRA.
- **Movimentação:**
  1. Cadastro de ativo novo não exige OS e inicia em FUNCIONAL_DESALOCADO.
  2. Vincular exige ativo FUNCIONAL_DESALOCADO e posição livre do mesmo tipo.
  3. Desvincular exige motivo; destinos: FUNCIONAL_DESALOCADO, EM_MANUTENCAO ou
     DESATIVADO. EM_MANUTENCAO admite retirada para avaliação antes de OS formal.
  4. Ativo sem estação não fica EM_FUNCIONAMENTO.
  5. O status não se altera livremente por cadastro, edição ou listagem.
  6. Mover entre estações é desvincular e depois vincular, em duas operações.
  7. Cada entrada e retirada guarda autor, data, motivo, observação e o contexto do
     local à época, quando registrados. O que se perdeu em eventos antigos é
     mostrado como ausente. A captura de rótulos do local a cada movimento ficou
     fora do polimento atual.
- **Alocações abertas:** no máximo uma por gabinete, por monitor e por estação,
  garantido por índices únicos parciais no PostgreSQL. A retirada é condicional à
  identidade da alocação esperada; zero linhas alteradas gera conflito e
  desfazimento, sem nova tentativa automática.
- **Descarte de componentes** (peça retirada) foi adiado. Retirar ou substituir
  não significa descartar. Componentes descrevem configuração e histórico, sem
  estoque nem ativo patrimonial individual.

## 4. Chamados, ordens de serviço e serviços

- **Tipo de serviço** (antigo tipo de problema): classificação técnica de
  manutenção, nunca pergunta ao solicitante. Faixas de código: 1000-1999
  laboratório, 2000-2999 estação, 3000-3999 gabinete, 4000-4999 monitor. Código e
  escopo são imutáveis; técnico e coordenador criam, editam nome e descrição e
  ativam ou desativam. Tipo tem comportamento controlado, preservado na OS; mudar
  o nome não altera regras retroativamente.
- **Catálogo de serviços:** CORRETIVA, PREVENTIVA e INSPECAO continuam como
  classificação complementar.

| Alvo | Serviço | Comportamento |
| --- | --- | --- |
| Gabinete | Limpeza do gabinete (3801) | Registro |
| Gabinete | Diagnóstico e inspeção do gabinete (3802) | Registro |
| Gabinete | Alteração de peças do gabinete (3803) | Coleta aprovada |
| Gabinete | Troca de fonte de alimentação (3804) | Fonte |
| Gabinete | Alteração de sistema e software observado (3805) | Coleta aprovada |
| Gabinete | Atualização de BIOS ou firmware observado (3806) | Coleta aprovada |
| Gabinete | Ajuste ou reparo sem mudança de configuração observável (3807) | Registro |
| Estação | Reparo elétrico (2801), reparo do ponto de rede (2802), reparo ou substituição de periférico (2803), organização de conexões (2804), substituição ou realocação de ativos (2805; alocação pelo fluxo próprio), inspeção (2806) | Registro |
| Laboratório | Reparo da infraestrutura elétrica (1801) e de rede (1802), manutenção ou substituição de equipamento de uso coletivo (1803), organização (1804), inspeção geral (1805) | Registro |
| Monitor | Limpeza (4801), diagnóstico e inspeção (4802), reparo (4803), ajuste de imagem ou conexões (4804) | Registro |

- **Chamado:** conceito único com quatro escopos (laboratório, estação, gabinete,
  monitor). A abertura pública exige nome, e-mail institucional e descrição; o
  autenticado usa seus dados. Protocolo curto no formato VIT-26-8F3K2. Estados:
  ABERTO, EM_ATENDIMENTO, RESOLVIDO, CANCELADO. Prioridade e SLA não existem.
- **Consulta pública por protocolo:** mostra somente protocolo, situação e data
  de abertura. Nome, e-mail, descrição, localização, equipamentos e detalhes do
  atendimento ficam na área interna.
- **Abertura pelo mapa:** o usuário entra no mapa de um laboratório e navega pelas
  estações dele. O chamado de estação usa a estação escolhida; o de gabinete ou
  monitor usa o equipamento vinculado àquela estação; o de laboratório abre no
  próprio mapa. A tela não oferece seletores independentes. O backend confere a
  coerência do contexto e o vínculo atual no envio; se o equipamento mudou, avisa
  e devolve o usuário à seleção, sem trocar o alvo em silêncio.
- **Atendimento do chamado:** o técnico assume; mudar o status manualmente é
  exceção do coordenador. Resolver o chamado é ação explícita do técnico, com
  solução registrada, mesmo com OS pendente. Finalizar ou cancelar OS não resolve
  nem reabre o chamado. A OS pode atender um alvo diferente do original, e ambos
  são preservados.
- **OS:** uma OS tem um alvo principal (laboratório, estação, gabinete ou
  monitor), pode ser avulsa ou vinculada a chamado, e um chamado pode originar
  várias OS. O tipo de serviço deve estar ativo e ter escopo compatível. OS
  terminal não é editada. Estados: ABERTA, EM_EXECUCAO, AGUARDANDO_MANUTENCAO,
  FINALIZADA, CANCELADA.
- **Atendimentos por equipamento:** o técnico seleciona os equipamentos realmente
  atendidos e registra por equipamento serviço, resultado, responsável, data e
  contexto; "inspecionado sem problema" é resultado válido. Mudar o local depois
  não altera o atendimento antigo. OS de laboratório ou estação pode registrar
  serviço de infraestrutura sem equipamento. **Toda OS de gabinete ou monitor,
  aberta direto ou originada de chamado, exige atendimento do próprio ativo para
  concluir.** O histórico guarda o alvo e o local à época. O técnico informa data
  e hora da intervenção, com fuso.
- **Finalização:** serviço de registro finaliza pelo técnico com relato. Fonte
  finaliza aplicando dados e histórico juntos, em OS separada. Serviço de coleta
  aprovada exige evidência, e o backend bloqueia a finalização sem ela. Limpeza e
  registro simples não exigem coleta.
- **OS automática** (gerada pela coleta): nasce sem técnico e pode nascer sem
  tipo. O técnico assume e classifica com tipo válido e compatível antes de
  finalizar; relato e evidência aprovada são exigidos. Não se cria tipo genérico
  nem usuário fictício. Diferença real nos comparadores controlados gera OS
  automaticamente.
- **Separação por serviço:** CPU, placa-mãe, RAM e discos podem ficar juntos em
  "Alteração de peças do gabinete"; mudança de sistema operacional exige OS de
  sistema separada; BIOS e firmware têm serviço próprio; fonte é OS separada e
  fora da detecção do Telemetry. Reusa-se a OS aberta correspondente quando
  inequívoco; nova coleta não duplica a OS da mesma situação. Uma OS tem um tipo
  e pode reunir ações compatíveis (CPU e RAM). Observação complementa, nunca
  substitui a identificação estruturada das ações.
- **Evidência:** é guardada a coleta específica e a decisão de aprovação. Deve
  ser aprovada, do mesmo gabinete, de serviço correspondente e com `coletado_em`
  posterior à intervenção. A mesma coleta aprovada pode servir de evidência a mais
  de uma OS, cada uma finalizada à mão. Coletas futuras ficam no histórico, sem
  reabrir nem alterar o encerramento. Voltar ao valor cadastrado não fecha OS.
- **Troca física por CPU do mesmo fabricante e modelo:** registrada à mão na OS,
  com relato, autoria, data e vínculo no histórico do gabinete; o modelo
  confirmado continua igual. Serviço dedicado e automação ficaram adiados.
- **Consultas por local:** usam o contexto do atendimento, incluindo o complemento
  registrado; o período segue a data de conclusão ou, sem ela, a de registro. O
  histórico segue a política de acesso aprovada.
- **Reatribuição do chamado e dono da OS** (outro técnico assumir ou concluir OS
  alheia): adiada pelo responsável. O comportamento atual permanece.

## 5. Coletas, comparação e cadastro por coleta

- **Contrato-base:** versão de formato 1, id da coleta, patrimônio, `coletado_em`
  com fuso, origem (LIVE_USB ou AGENTE), perfil (PASSIVO ou COM_CARGA) e dados de
  configuração e telemetria. Patrimônio é texto obrigatório, com busca exata; a
  conferência física é do técnico. Patrimônio errado não se edita: recusa-se e
  refaz-se a coleta.
- **Entrada:** o recebimento independe do transporte. A importação manual por
  JSON e o adaptador futuro entregam ao mesmo validador, recibo e idempotência. O
  JSON manual serve a cadastro e atualização e permanece como alternativa mesmo
  depois da integração. Cada coleta é atômica; a inválida não bloqueia as outras;
  falha de gravação desfaz a tentativa. Não há editor JSON: corrige-se a origem e
  gera-se nova coleta com novo identificador.
- **Idempotência:** mesmo identificador e mesmo conteúdo não duplicam registros
  nem OS; mesmo identificador com conteúdo diferente gera conflito e preserva o
  primeiro.
- **Cadastro por coleta:** a primeira coleta de patrimônio desconhecido gera uma
  solicitação. O técnico completa e confere os dados e aprova ou recusa com
  motivo; só a aprovação cria o cadastro definitivo. Coletas seguintes aguardam a
  decisão e depois seguem o processamento normal. A recusa encerra a solicitação,
  preserva a coleta-base e as esperas sem processá-las; reenviar a mesma coleta
  não reabre, e uma nova execução com outro identificador pode abrir outra
  solicitação. Se uma falha deixar esperas paradas, o técnico as retoma pela
  solicitação aprovada.
- **Ordem:** por `coletado_em`. Coleta anterior à mais recente já processada vai
  só ao histórico, sem inventário nem OS. Empate de data com identificadores
  diferentes preserva as leituras e leva a divergência à revisão. Data ausente ou
  inválida, ou mais de 5 minutos no futuro, é erro.
- **Comparadores aprovados:** CPU (fabricante, modelo); placa-mãe (fabricante,
  modelo); BIOS (fabricante, versão, data AAAA-MM-DD); RAM por módulo (slot,
  capacidade, fabricante, modelo, frequência); discos (fabricante, modelo,
  capacidade, tipo, quantidade de equivalentes; firmware por composição); sistema
  operacional (identificador, versão). Kernel, modo de boot, Secure Boot, vídeo,
  áudio, rede e USB são grupos observados. Atributo escolhido como comparador é
  obrigatório e não nulo na nova coleta, inclusive nos registros opcionais
  efetivamente reportados; ausente ou nulo num registro reportado invalida a coleta
  inteira, com erro por campo ou grupo e sem aplicação parcial. Lista opcional
  vazia não inventa dispositivo. Comparação não prova identidade física.
- **Grupos observados** (kernel, boot, Secure Boot, vídeo, áudio, rede, USB):
  atualizam por coleta válida, preservam histórico e geram uma faixa informativa
  na área técnica, que reúne as mudanças da mesma coleta e leva aos detalhes. O
  aviso é interno: sem e-mail e sem OS. Coleta atrasada fica só no histórico.
  Secure Boot indisponível é preservado como indisponível, sem comparar, sem
  apagar o último estado conhecido e sem notificar; vazio ou indisponível nunca
  vira DESATIVADO.
- **Revisão da coleta divergente:** o técnico aprova ou recusa a coleta inteira.
  Aprovar aplica só o conjunto controlado e preserva atualizações independentes
  (kernel, USB, fonte, edições administrativas de série, lote e observação).
  Proposta ultrapassada não desfaz confirmação posterior, e isso é conferido ao
  salvar. Recusar não fecha OS nem resolve chamado. Medições, SMART, testes e
  demais atributos recebidos ficam como histórico por coleta, sem edição manual e
  sem OS por variação isolada.
- **Atributos das dez partes:** aprovados pelo responsável em 2026-11-09 a
  2026-11-16; o conteúdo por atributo está no contrato JSON e na matriz de
  campos. Essenciais: CPU e placa com fabricante e modelo; RAM com ao menos um
  módulo com slot e capacidade; discos com modelo, tipo, capacidade e
  identificador local. Os demais são opcionais e anuláveis. Desconhecido é nulo,
  nunca zero. Apresentação: frequência de RAM em MHz com uma casa decimal e
  vírgula; capacidades de RAM em GiB e de disco em GB decimais; SSD exibe rotação
  como "Não se aplica". O valor original recebido é sempre preservado.
- **Fora do escopo da coleta:** programas instalados e baterias. Laboratório e
  posição não vêm na view: a localização vem do vínculo gabinete, estação e
  laboratório. O patrimônio é digitado no Telemetry. Slots totais de RAM e tipo de
  socket foram pedidos ao Telemetry como opcionais; o socket não se deduz do
  modelo da CPU.
- **Telemetry:** no cenário local, o servidor do Telemetry guarda relatórios em
  SQLite e usa MQTT entre computador e servidor. A interface desse servidor para o
  Inventaris ainda não foi definida; MQTT e SQLite do Telemetry não são o canal
  nem o banco do Inventaris. Endereço, porta e autenticação ficarão configuráveis
  no adaptador futuro.

## 6. Transações e consultas

- **Transações:** validar antes de mutar objetos rastreados e delimitar admissão e
  desfazimento nos caminhos protegidos (opção A+B, 2026-10-25), com rastreamento
  das escritas em lote. Composição uniforme de transações fora dos repositórios
  (alternativa C) foi adiada. Escritas diretas por conexão ou driver estão fora do
  contrato.
- **Chamado e desativação:** o chamado confere a atividade do laboratório e da
  estação com trava compartilhada, na mesma ordem das demais operações.
- **Listas e filtros** (tipos de serviço, chamados, OS): os filtros da tela
  definem os parâmetros aceitos. Campo reconhecido em branco limpa o filtro;
  entrada inválida, desconhecida ou repetida recebe erro em português com o
  formulário para correção; busca válida sem resultado mostra o estado vazio. A
  lista geral de OS usa situação.
- **Datas:** datas públicas e filtros de período usam o dia local (horário de
  Brasília); o armazenamento permanece em UTC.
- **Desempenho:** referência de 300 ativos disponíveis, 1.000 chamados e 1.000 OS,
  com P95 de até 1 segundo por listagem ou seletor no ambiente local. Otimizações
  só para problemas demonstrados. O painel tem medição própria.

## 7. Configuração, dados e testes

- **Configuração central validada:** ambientes conhecidos e seleção explícita,
  sem recuo de valor inválido para desenvolvimento; segredo próprio obrigatório
  em produção; depuração protegida; cookies de sessão seguros em produção.
  Desenvolvimento local e testes são preservados, sem apresentá-los como
  configuração de produção.
- **Dados:** os dados atuais do banco de desenvolvimento são descartáveis, e a
  conversão deles foi dispensada. As bases de trabalho e de demonstração são
  preservadas. O QA usa banco de teste próprio, PostgreSQL com a mesma
  configuração do ambiente de demonstração, recriado pelas migrations a cada
  rodada, e mede o desempenho nele.
- **Legado:** um fluxo especial para a primeira configuração de gabinete legado só
  será definido se existir cadastro sem configuração confirmada que precise
  continuar em uso.

## 8. Adiado ou fora do recorte atual

- Integração real com o Telemetry (etapa 17).
- Ativação e prova real do login Google, solicitação de conta institucional e envio
  do protocolo por e-mail ao aluno (etapa 18). O backend Google foi validado com
  provedor controlado.
- Descarte de componentes; serviço dedicado para troca de CPU do mesmo modelo;
  reatribuição do chamado e dono da OS.
- Prioridade e SLA, anexos e notificações, periféricos e upgrade.
- Implantação institucional: servidor (provavelmente Linux), WSGI e proxy, HTTPS,
  rede, backup com restauração e operação. O servidor de desenvolvimento não é
  adequado a produção.
- Indicadores e painel (etapa 19): perguntas, fórmulas, denominadores e filtros
  ainda por fechar.

## 9. Pontos ainda indefinidos

- Domínios de e-mail institucional aceitos para professor e aluno (B16.01). O
  código aceita hoje só endereços terminados exatamente em `@ifrs.edu.br`.
- Reconhecimento de modelos de CPU: o código reconhece Intel Core i3/i5/i7/i9,
  Ryzen 3/5/7/9 e Athlon II X2; outras famílias exigem conferência do técnico.
- Criar estação em laboratório inativo ainda é permitido.
- O histórico do gabinete ainda exibe hora em UTC, enquanto o filtro vale o dia
  local.
- Códigos técnicos em maiúsculas (por exemplo REQUIRED e INVALID_JSON) aparecem
  ao lado das mensagens nas telas técnicas de coleta; foram aceitos como estão.
- Aceitos como limitação (22/11): o seletor de evidência da coleta consulta o
  banco em proporção aos atendimentos abertos do gabinete (medido: 21 consultas
  sem atendimento extra e 219 com 100 extras, de 42 para 350 ms), o que só pesa em
  gabinete com muitas OS abertas; e a criação simultânea de duas estações no
  mesmo laboratório pode repetir a posição no mapa ou dar erro 500 na duplicidade
  de código, numa disputa rara entre dois técnicos. Horários das telas de
  revisão, de coleta e do histórico do chamado aparecem em UTC; só o histórico do
  gabinete mostra hora local.
- Aceitos como limitação, sem código, por só ocorrerem com formulário adulterado:
  o mesmo par de componente e ação repetido no plano de uma OS (grava duas ações
  idênticas, sem corromper dado), e número com mais de 4.300 dígitos num campo
  numérico, e tipo de alvo inválido na consulta de atendimentos de uma OS (a
  mensagem do Python pode aparecer em inglês nesses dois casos).
- Confirmações técnicas pendentes com o produtor da coleta: unidade de bloco de
  leitura, unidades de tempo e temperatura dos detalhes NVMe, origem dos sensores
  e interpretação de frequência física versus taxa efetiva da RAM.
