# ADR 0026: a busca não é oferecida no último passo

- **Data:** 23/12/2026
- **Status:** aceita. Implementada em `src/mollm_bench/pipeline.py`. Completa a
  [ADR 0025](0025-busca-so-e-oferecida-com-recuperacao.md).

## Contexto

Com recuperação ligada, o prompt oferecia `SEARCH:` também na última geração. Um pedido feito ali
nunca é atendido: o laço termina e a tentativa falha. Na calibração de 22/12/2026, com
`max_steps = 2`, as configurações com `bm25` falharam em 3 de 5 e em 1 de 5 tentativas.

Ao conferir a correção, apareceu um segundo defeito. O modelo escreveu o pedido depois do marcador,
como em `Answer: SEARCH: Hammerfest county`, e o texto do pedido foi pontuado como resposta, com F1
de 0,40.

## Decisão

1. **A busca é oferecida enquanto restar um passo para usar o que ela trouxer.** No último, o prompt
   pede a resposta com as passagens já reunidas.
2. **Com `max_steps = 1`, a busca nunca é oferecida.** Esse valor passa a significar recuperação
   única, sem laço de agente.
3. **`Answer: SEARCH: <consulta>` é um pedido de busca**, e é seguido como tal.
4. **A versão da suíte passa a 0.3.0**, pela mesma regra da ADR 0025.

## Consequências

- Releases de versões diferentes não são comparáveis, agora também com recuperação.
- Conferido com o modelo real em 5 perguntas por variante: nenhuma falha. O acerto exato ficou em 0
  de 5 (`zero_shot`) e 1 de 5 (`cot`); antes era 1 de 5 em ambas. A amostra não sustenta comparação.
- O custo por tentativa sobe, porque mais tentativas chegam a uma resposta.
- Se o modelo pedir busca sem que ela tenha sido oferecida, a tentativa falha, como antes.
- Com `max_steps` de 4 ou 8, repetir a mesma busca ainda gasta passos, porque o prompt não conta ao
  modelo o que ele já procurou. Isso não foi medido.

## Alternativas consideradas

1. **Dar um passo extra só para responder.** Rejeitada: `max_steps` deixaria de ser o teto que diz
   ser, e o custo passaria do que a configuração declara.
2. **Manter e descrever como limite.** Rejeitada: a taxa de falha mediria o prompt, e não o modelo.

## Sustentado por

- `src/mollm_bench/pipeline.py`
- `tests/test_pipeline.py`
- `docs/evidence/T04h-red.txt`
- `docs/evidence/T04h-red-marcador.txt`
- `docs/evidence/T04h-modelo-real.txt`
