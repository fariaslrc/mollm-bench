# ADR 0034: a conexão derrubada não é falha do modelo

- **Data:** 24/12/2026
- **Status:** aceita. Implementada em `src/mollm_bench/providers.py`.

## Contexto

PROVADO em 24/12/2026, com um servidor local que derruba a conexão: a suíte 0.6.0 registrava a queda
como tentativa falha do modelo, sem tentar de novo. O Python entrega essa queda como `RemoteDisconnected`
ou `IncompleteRead`, fora da hierarquia de `ProviderError`, e o laço de agente a engolia. É o mesmo
caminho do timeout de leitura corrigido na [ADR 0018](0018-paciencia-do-cliente-nao-e-falha-do-modelo.md).

Dois casos vizinhos apareceram na mesma leitura:

- servidor inalcançável (sem rede, por exemplo) era repetido, mas depois também virava falha do modelo;
- uma resposta inteira que não é JSON virava falha sem nova tentativa.

## Decisão

1. **`Disconnected` entra na família das recusas** da
   [ADR 0017](0017-recusa-do-provedor-nao-e-falha-do-modelo.md). Ela cobre a conexão que não abre e a que
   cai antes do fim da resposta. Se sobreviver às tentativas, para a coleta, que é retomável.
2. **A espera entre tentativas é a longa**, de 30 s: um servidor que reinicia ou uma rede que volta não
   cabem em um ou dois segundos.
3. **Resposta inteira e ilegível é `ProviderError`:** é repetida e, se continuar, vira tentativa falha,
   como a ADR 0017 já previa.
4. **A versão passa a 0.6.1**, porque muda o que é registrado como falha. O prompt e o limite de resposta
   não mudam.

## Consequências

- A taxa de falha (`f4`) deixa de incluir quedas de rede e do servidor.
- Uma rede instável para a coleta mais vezes e custa a repetição em andamento.
- **O provedor pode cobrar uma chamada que caiu no meio.** Sem resposta não há contagem de tokens, então
  esse valor fica fora do custo medido e do teto de gasto.
- Os erros HTTP 500, 502 e 504 continuam no caminho comum: depois das tentativas, viram falha.
- O piloto em andamento usa a 0.3.0, com o defeito. Uma falha registrada nele precisa ser lida com essa
  ressalva; até a décima repetição não há nenhuma.

## Alternativas consideradas

1. **Capturar a queda no laço de agente.** Rejeitada: só o transporte sabe que não houve resposta.
2. **Tratar a queda como `ProviderError` comum.** Rejeitada: seria repetida, mas voltaria a virar falha do
   modelo no fim.

## Sustentado por

- `src/mollm_bench/providers.py`
- `tests/test_providers.py`
- `docs/evidence/T04s-red.txt`
