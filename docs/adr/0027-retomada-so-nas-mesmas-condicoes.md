# ADR 0027: um release só é retomado nas mesmas condições

- **Data:** 23/12/2026
- **Status:** aceita. Implementada em `src/mollm_bench/release.py` e `src/mollm_bench/cli.py`.
  Completa a decisão 4 da [ADR 0004](0004-formato-de-release-e-coleta-retomavel.md).

## Contexto

A coleta retoma pulando o que já está gravado, mas não conferia se o plano novo media a mesma coisa.
Bastava trocar a métrica, o prompt ou o preço para que dois experimentos ficassem no mesmo arquivo,
sob um manifesto que descreve só o primeiro. Nada, depois, permitiria separá-los.

O risco é próximo: a calibração e o piloto rodam em mais de um dia, o prompt mudou duas vezes em
23/12/2026 e o preço do `gemini-3.8-flash` dobra em 01/01/2027.

O manifesto também não guardava quais perguntas foram medidas nem o preço de saída, embora o
contrato da coleta prometesse o subconjunto e os preços do dia.

## Decisão

1. **Retomar exige condições iguais**: versão da suíte e do espaço, tarefa (que inclui a métrica),
   itens, sementes, repetições, modelos, preços de entrada e de saída, e base do preço. Qualquer
   diferença é recusada antes da primeira chamada, e o erro diz o que mudou.
2. **Data, notas, teto, ritmo e tempo limite podem mudar** entre um dia e outro.
3. **O esquema passa a 3**, com `item_ids` e `output_prices_usd`. Os itens são guardados por
   identificador, e não por quantidade, porque é o que revela troca de amostra ou de arquivo.
4. **O esquema 2 continua legível.** Ao retomá-lo, o comando avisa quais condições o release nunca
   registrou e segue, porque não tem como conferi-las.
5. **Release sem nenhum registro recebe as condições novas**: não há com o que misturar.
6. **Registros sem manifesto são recusados.** Um manifesto escrito agora descreveria números de
   origem desconhecida.

## Consequências

- Mudar qualquer condição pede um diretório novo. É o comportamento desejado, inclusive quando a
  diferença parece pequena.
- Subir a versão da suíte interrompe coletas em andamento. A versão só deve subir quando o que é
  medido muda; esta mudança não a altera.
- O endereço do provedor, o envio da semente e o tempo limite não são gravados nem conferidos. O
  tempo limite pode afetar a taxa de falha; fica registrado como limite.
- A simulação sem `--yes` não faz esta conferência.

## Alternativas consideradas

1. **Só avisar.** Rejeitada: a coleta roda sem ninguém olhando, e o aviso chegaria tarde.
2. **Gravar as condições em cada registro.** Rejeitada: permitiria a mistura e empurraria a
   separação para toda análise futura.
3. **Recusar o esquema 2.** Rejeitada: tornaria ilegíveis releases válidos por falta de um campo que
   não muda os números deles.

## Sustentado por

- `src/mollm_bench/release.py`
- `src/mollm_bench/cli.py`
- `tests/test_cli.py`
- `docs/evidence/T04j-red.txt`
- `docs/evidence/T04j-release-real.txt`
