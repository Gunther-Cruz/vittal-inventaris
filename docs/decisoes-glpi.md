# Decisões Sobre GLPI

O GLPI foi inicialmente previsto como subsistema auxiliar do VITTAL Inventaris.

## Decisao vigente em 2026-10-28

O responsavel retirou GLPI da integracao planejada da aplicacao. O estudo de
GLPI, OCS e Snipe-IT como tecnologias semelhantes permanece pertinente ao TCC,
mas nao representa integracao nem dependencia operacional. PostgreSQL continua
fonte de verdade. Esta decisao nao remove automaticamente campos, codigo ou
migrations; eventual limpeza exige tarefa propria.

As secoes seguintes preservam a avaliacao e o desenho anteriores, substituidos
quanto a adocao. Nao sao instrucoes vigentes para implementar GLPI.

## Registro anterior: avaliacao e desenho condicional

O histórico local dos blocos de ativos, consultado em 2026-10-22, registra que a
adoção efetiva permanece em avaliação. Não há integração real implementada.
As decisões abaixo continuam válidas caso a integração seja adotada; não são
uma autorização para iniciá-la. Essa qualificação substitui a leitura anterior
de integração obrigatória, sem apagar o desenho previsto.

O VITTAL é o sistema principal para os fluxos definidos neste projeto. O PostgreSQL do VITTAL é a fonte de verdade.

## Decisões principais

- O VITTAL é o sistema principal.
- O GLPI é auxiliar.
- O PostgreSQL não deve depender do GLPI para funcionar.
- A integração com GLPI deve ficar isolada em `app/integrations/`.
- Controllers não devem chamar o GLPI diretamente.
- Falhas de sincronização com GLPI não devem impedir o funcionamento do VITTAL.
- Dados sincronizáveis devem possuir status de sincronização quando previsto pelo DER Revisado.

## Componentes previstos

### GlpiClient

Responsável pela comunicação direta com a API do GLPI.

Deve concentrar autenticação, requisições HTTP, tratamento básico de respostas e erros da API externa.

### GlpiMapper

Responsável por converter dados entre o formato do domínio do VITTAL e o formato esperado pelo GLPI.

Não deve conter regras de negócio do caso de uso.

### GlpiAdapter

Responsável por orquestrar operações de integração usando `GlpiClient` e `GlpiMapper`.

Deve expor uma interface interna mais estável para os services do VITTAL.

## Fluxo de sincronização

O fluxo correto é:

1. Persistir o dado no PostgreSQL.
2. Marcar ou atualizar o status de sincronização quando aplicável.
3. Acionar a integração com GLPI posteriormente.
4. Registrar sucesso, falha ou pendência de sincronização.

Campos como `glpi_computer_id`, `glpi_sync_status` e `glpi_last_sync_at`, quando previstos, devem ser controlados pelo sistema.
