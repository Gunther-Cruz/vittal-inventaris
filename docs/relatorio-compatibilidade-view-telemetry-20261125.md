# VITTAL Telemetry e VITTAL Inventaris

## Relatório de compatibilidade da view v1

**Data** 25/11/2026

**Versão do Inventaris testada** `3c41ba8`

Testamos os três arquivos do kit pela rota de importação do Inventaris, em bancos PostgreSQL descartáveis. **Os três originais foram recusados pelo mesmo campo extra.** Removemos apenas esse campo em cópias de teste e repetimos o percurso em um banco vazio. O cadastro, o processamento da segunda coleta e o reconhecimento do reenvio passaram.

| Arquivo | Resultado após o ajuste em cópia |
| --- | --- |
| `01_passivo.json` | Abriu uma solicitação. Após a confirmação pelo técnico, criou um gabinete e sua configuração inicial. Os zeros à esquerda do patrimônio foram preservados. |
| `02_com_carga.json` | Foi processado como uma nova coleta do mesmo gabinete. A configuração era igual e o Inventaris não abriu uma ordem de serviço. |
| `03_reenvio_do_01.json` | Reutilizou o recibo da primeira coleta e registrou a tentativa de reenvio, sem duplicar a coleta. |

Os dois exemplos distintos vieram de `LIVE_USB`. O segundo confirma que o Inventaris aceita `COM_CARGA` com o teste marcado como não executado. O teste não cobriu resultados de carga executada, um arquivo real do agente ou a entrega automática pelo servidor.

## 1. Correção para liberar a importação

O validador retorna `UNEXPECTED_FIELD` no teste de leitura por disco. A chave extra é `motivo` neste caminho:

```text
dados.testes.armazenamento.dispositivos[].teste_leitura.motivo
```

- Se o motivo se refere à **execução geral** do teste de leitura, usar `dados.testes.armazenamento.teste_leitura.motivo`.
- Se houve **erro de leitura naquele disco**, usar `dados.testes.armazenamento.dispositivos[].teste_leitura.erro`.
- Se o teste daquele disco **não foi executado**, manter `executado: false`. Se a justificativa vale apenas para aquele disco, preservá-la no relatório nativo até alinharmos um campo próprio na view.

Exemplo de fragmento de `dados.testes.armazenamento` quando o motivo é geral e existe um disco na posição `0` da lista de configuração:

```json
{
  "teste_leitura": {
    "executado": false,
    "motivo": "Teste de leitura não executado nesta coleta."
  },
  "dispositivos": [
    {
      "dispositivo_indice": 0,
      "teste_leitura": { "executado": false }
    }
  ]
}
```

## 2. Ajustes para os arquivos reais

| Ponto | Ajuste ou confirmação solicitada |
| --- | --- |
| **Chaves dos blocos aninhados** | Mapear explicitamente as chaves aceitas em módulos de RAM, SMART, testes, periféricos e diagnóstico. A cópia integral de objetos nativos pode levar chaves extras à view e causar recusa. |
| **Campos já coletados** | Preservar `swap_total_bytes` e `swap_livre_bytes` diretamente em `dados.telemetria.memoria`, e `somente_leitura` nos dispositivos de armazenamento em `dados.configuracao`. O exportador atual deixa esses campos de fora. Chaves de memória como `livre_bytes`, `usada_bytes`, `uso_percentual` e `swap` ficam no nativo enquanto estiverem fora do contrato. |
| **Fabricante dos discos** | Nos cinco relatórios reais anteriores, seis das 15 ocorrências não traziam fabricante e nove traziam `ATA`. A auditoria do exportador já indica o problema. Onde for possível, fornecer a marca a partir de uma fonte confiável. Quando faltar, sinalizar na auditoria. `ATA` indica interface ou protocolo, e deduzir a marca pelo modelo pode introduzir informação incorreta. |
| **Saída do agente** | Completar `memoria.modulos[]` com as ocorrências físicas e os comparadores do contrato. Incluir fabricante e firmware dos discos. O exportador atual do agente deixa a lista de módulos vazia e omite esses campos de disco. Alinhar também a representação do caminho de origem dos sensores não classificados do agente. |
| **Origem, perfil e unidades** | Confirmar o mapeamento dos perfis reais de `LIVE_USB` e `AGENTE`. Se o perfil de origem for desconhecido, sinalizar na auditoria. Confirmar a convenção de `frequencia_hz` da RAM e as unidades de SMART/NVMe antes de converter ou interpretar os valores. |

## 3. O que cada sistema já trata

- **Inventaris:** valida formato, tipos, horário com fuso, perfil, dados obrigatórios e referências de disco. A comparação de CPU usa a normalização prevista e preserva o valor observado. O técnico completa os dados manuais do gabinete e da fonte na confirmação do cadastro.
- **Telemetry:** converte o relatório nativo para a view e declara a origem, o perfil e os dados observados. `dispositivo_indice` aponta para a posição do disco na lista de configuração **daquele arquivo**, começando em zero. Secure Boot indisponível pode vir com `disponivel: false` e `estado: null`. `socket` e `total_slots_memoria` podem permanecer `null` quando desconhecidos.
- **Sistema operacional:** os exemplos de `LIVE_USB` descrevem o ambiente em execução no pendrive. Precisamos validar, do lado do Inventaris, como a primeira leitura do agente deve ser comparada com essa base, para distinguir a mudança de ambiente de uma troca de SO.

## 4. O que enviar para o próximo teste

1. **Reexportar os três exemplos com a correção.** Manter o primeiro e o reenvio com o mesmo ID e conteúdo. A segunda execução usa outro ID. Um ID já recebido, inclusive em arquivo inválido, gera conflito se reaparecer com conteúdo diferente. Para repetir o ensaio com os mesmos IDs, usaremos um banco de teste vazio.
2. **Enviar um par de arquivos reais sanitizados do mesmo patrimônio**, um `LIVE_USB` e um `AGENTE`. Informar qual ambiente de SO cada arquivo descreve.
3. **Enviar um exemplo com teste de carga efetivamente executado**, com os resultados e, se houver teste de leitura por disco, a referência ao disco correto.

Com o próximo kit, vamos importar os arquivos como recebidos e verificar cadastro, processamento, reenvio e comparação entre origens. O teste da entrega automática fica para quando combinarmos como o servidor do Telemetry disponibilizará os arquivos ao Inventaris.
