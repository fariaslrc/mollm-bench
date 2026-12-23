# ADR 0008: o comando de coleta, e por que ele não gasta por padrão

- **Data:** 20/12/2026
- **Status:** aceita. Implementada em `src/mollm_bench/cli.py`; nenhuma coleta real executada.

## Contexto

Rodar a coleta é o único momento em que o projeto gasta dinheiro. Um comando que começa a chamar o
provedor assim que é executado transforma um erro de digitação em prejuízo, e um `Ctrl+C` no meio
em dinheiro jogado fora.

## Decisão

1. **O padrão é ensaio.** Sem `--yes`, o comando imprime a estimativa e para. Nada é chamado e nada
   é escrito.
2. **Modelo sem preço é erro antes de qualquer chamada.** Um release cujo manifesto não precifica
   um modelo medido é inútil para a análise, e isso precisa falhar cedo, não na hora de ler.
3. **Um único teto para a coleta inteira.** Os geradores de todos os modelos compartilham um
   `Ledger`. Um teto por modelo multiplicaria o limite pelo número de modelos, que é o contrário do
   que a palavra teto significa.
4. **A retomada é por configuração canônica.** O que já está no release é pulado, sem nova chamada.
5. **A grade do piloto é pequena e cruza a chave de recuperação.** Quatro pontos por modelo:
   `zero_shot` e `cot`, cada um com e sem recuperação. O trabalho do piloto é medir o preço real
   por chamada, não explorar o espaço.

## Consequências

- Interromper a coleta é seguro: o que já foi escrito permanece, e a próxima execução continua.
- **Uma configuração cortada ao meio pelo teto é descartada**, porque um registro precisa conter
  todas as suas repetições. O dinheiro gasto nela é perdido. Portanto o teto deve ficar acima do
  custo de uma configuração inteira, nunca entre dois valores. Isso está preso em teste.
  **Substituído pela [ADR 0028](0028-cada-repeticao-e-gravada-ao-terminar.md):** as repetições
  concluídas são guardadas à parte, e só a que estava em andamento se perde.
- A estimativa usa a média dos preços de entrada e saída por chamada de mil tokens. É grosseira de
  propósito, pela ADR 0004: serve para abortar por ordem de grandeza.
- O manifesto guarda o preço de entrada por modelo. Guardar o par completo é trabalho de uma
  próxima versão do esquema, e está anotado como tal.

## Alternativas consideradas

1. **Perguntar interativamente em vez de exigir `--yes`.** Rejeitada: o comando precisa rodar sem
   terminal interativo, e uma pergunta responde sozinha quando a entrada não é um terminal.
2. **Gravar repetições parciais.** Rejeitada: tornaria `R` variável entre configurações, e o
   manifesto deixaria de descrever o release.
3. **Teto por configuração.** Rejeitada: o que o bolso sente é o total.

## Sustentado por

- `src/mollm_bench/cli.py`
- `tests/test_cli.py`
- `tests/test_providers.py`
- `docs/coleta.md`
