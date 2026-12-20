# ADR 0002: quatro objetivos, restrições duras e cenários nomeados

- **Data:** 20/12/2026
- **Status:** aceita. Definida em `docs/problema.md`; a verificação automática dos cenários entra em T05.

## Contexto

A escolha dos objetivos decide que problema se está resolvendo. Qualidade, custo e latência são
consensuais. Faltava decidir duas coisas: se instabilidade é objetivo ou detalhe de medição, e se
limites de latência e orçamento entram como objetivo ou como restrição.

## Decisão

Quatro objetivos de minimização: erro, custo por mil execuções, latência p95 e instabilidade entre
as sementes de uma medição, como definido em `docs/problema.md`, seção 2.1. Limites de serviço entram como **restrições duras**, agrupadas em cenários nomeados e
versionados (`realtime`, `batch`, `low_budget`).

## Consequências

- O problema passa a ter quatro objetivos e restrições, o que o coloca na faixa em que decomposição
  e adaptação de pesos têm algo a provar, e onde dominância de Pareto pura perde resolução.
- Cenários nomeados tornam resultados comparáveis entre artigos sem negociar limiares caso a caso.
- Tratar latência como restrição e como objetivo ao mesmo tempo é redundante em parte. Aceito de
  forma consciente: o objetivo ordena dentro da região viável, a restrição recorta a região.
- Instabilidade e ruído são dispersões distintas: `f4` mede a variação interna de uma medição, e a
  variação entre repetições é o ruído que a ADR 0001 preserva. Confundi-las na primeira versão deste
  documento teria levado a coleta a guardar a coisa errada.

## Alternativas consideradas

1. **Três objetivos, com instabilidade como critério de desempate.** Rejeitada: esconde um
   compromisso real da decisão em uma regra arbitrária.
2. **Tudo como objetivo, sem restrições.** Rejeitada: produz frentes com grande parte das soluções
   inutilizáveis na prática, e torna o hipervolume enganoso.
3. **Escalarização por função de utilidade com pesos fixos.** Rejeitada: é exatamente a decisão que o
   tomador deveria tomar olhando a frente, não antes de vê-la.

## Sustentado por

- `docs/problema.md`
- `src/mollm_bench/space.py`
