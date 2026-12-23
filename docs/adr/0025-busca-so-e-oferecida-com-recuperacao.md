# ADR 0025: a busca só é oferecida quando há recuperação

- **Data:** 23/12/2026
- **Status:** aceita. Implementada em `src/mollm_bench/pipeline.py`. Refina a decisão 3 da
  [ADR 0006](0006-montagem-de-prompt-e-laco-de-agente.md).

## Contexto

O prompt oferecia `SEARCH:` em todas as configurações, inclusive com `retriever = "none"`. Ali a
busca não devolve nada: o modelo pedia, não recebia, pedia de novo e esgotava `max_steps`. Na
calibração de 22/12/2026, as duas configurações sem recuperação do `gemini-3.5-flash-lite` falharam
em 10 de 10 tentativas.

O número era real, mas media o prompt, e não o modelo. Uma linha de base que falha por construção
faria qualquer recuperador parecer excelente.

## Decisão

1. **A oferta de busca acompanha o recuperador.** Com `retriever = "none"`, o prompt pede a resposta
   com o que o modelo já sabe e não menciona `SEARCH:` nem passagens "acima".
2. **O critério é o recuperador, e não a lista de passagens vazia.** Uma busca que nada encontrou
   ainda pode encontrar com outra consulta.
3. **O prompt com recuperação não muda uma vírgula.**
4. **A versão da suíte passa a 0.2.0**, porque o prompt é parte do que um release mede. O manifesto
   lê a versão do pacote, em vez de repetir o número à mão.

## Consequências

- Releases 0.1.0 e 0.2.0 não são comparáveis nas configurações sem recuperação. Desde a
  [ADR 0027](0027-retomada-so-nas-mesmas-condicoes.md), o comando de coleta recusa retomar um
  release de outra versão.
- Sem recuperação, `max_steps` deixa de ter efeito prático se o modelo seguir o formato. Se ele
  pedir busca mesmo assim, o laço da ADR 0006 vale, e a tentativa falha ao esgotar os passos.
- Conferido com o modelo real, nas mesmas 5 perguntas e nas duas variantes: 0 falhas em 10. O acerto
  exato continuou zero, com F1 médio perto de 0,3. A correção tira a falha artificial, e não promete
  acerto.
- Ficou de fora um defeito vizinho: com `bm25`, a busca ainda era oferecida no último passo, quando
  já não podia ser atendida. A [ADR 0026](0026-sem-busca-no-ultimo-passo.md) o resolve.

## Alternativas consideradas

1. **Tratar `SEARCH:` como resposta quando não há recuperação.** Rejeitada: pontuaria um pedido como
   se fosse conteúdo.
2. **Reduzir `max_steps` a 1 sem recuperação.** Rejeitada: a falha continuaria, só mais barata.
3. **Manter e descrever como limite.** Rejeitada: a comparação com e sem recuperação é uma das
   perguntas centrais da suíte.

## Sustentado por

- `src/mollm_bench/pipeline.py`
- `tests/test_pipeline.py`
- `tests/test_cli.py`
- `docs/evidence/T04g-red.txt`
- `docs/evidence/T04g-modelo-real.txt`
