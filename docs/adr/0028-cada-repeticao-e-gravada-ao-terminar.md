# ADR 0028: cada repetição é gravada ao terminar

- **Data:** 23/12/2026
- **Status:** aceita. Implementada em `src/mollm_bench/release.py` e `src/mollm_bench/cli.py`.
  Substitui, na [ADR 0008](0008-comando-de-coleta.md), o descarte da configuração cortada ao meio.

## Contexto

A coleta só gravava uma configuração depois da última repetição. No piloto, são 270 tentativas por
configuração: uma queda na tentativa 269 descartava todas, inclusive as pagas. O provedor já
interrompeu a coleta com 429, 503 e espera esgotada, então a queda é o caso comum.

A ADR 0008 rejeitou gravar repetições parciais por um bom motivo: o número de repetições variaria
entre configurações, e o manifesto deixaria de descrever o release.

## Decisão

1. **Cada repetição concluída vai para `partial.jsonl`**, ao lado de `records.jsonl`.
2. **`records.jsonl` continua só com configurações completas.** Nenhuma leitura de análise abre o
   arquivo parcial, e a objeção da ADR 0008 segue respeitada.
3. **A retomada começa das repetições guardadas** e diz quantas reaproveitou.
4. **O arquivo parcial conta como medição** na trava da
   [ADR 0027](0027-retomada-so-nas-mesmas-condicoes.md): suas repetições não se misturam com as de
   outras condições.
5. **O arquivo é apagado quando tudo o que ele guarda já está em um registro.** O release pronto tem
   apenas o manifesto e os registros.

## Consequências

- Uma interrupção perde, no máximo, a repetição em andamento: 90 tentativas no piloto, em vez de
  270. A repetição cortada ao meio ainda é descartada.
- As repetições de uma configuração podem vir de dias diferentes. A latência do provedor varia entre
  dias, e essa variação passa a aparecer entre repetições.
- O esquema continua 3: o arquivo parcial é de trabalho, e não faz parte do release publicado.
- Uma linha ilegível no arquivo parcial interrompe a retomada com erro, em vez de ser pulada.

## Alternativas consideradas

1. **Gravar repetições soltas em `records.jsonl`.** Rejeitada pelo motivo da ADR 0008.
2. **Gravar cada tentativa.** Rejeitada por ora: perderia menos, mas exigiria guardar resposta e
   pontuação por pergunta e mudar como a medição é montada. Desde a
   [ADR 0036](0036-cada-tentativa-fica-no-release.md) elas são guardadas, mas a retomada continua por
   repetição.

## Sustentado por

- `src/mollm_bench/release.py`
- `src/mollm_bench/cli.py`
- `tests/test_cli.py`
- `docs/evidence/T04k-red.txt`
