# ADR 0050: a busca sem novidade encerra o laço, e cada número de amostras tem os seus sorteios

- **Data:** 25/12/2026
- **Status:** aceita pelo autor em 25/12/2026, antes da coleta completa. Implementada em `src/mollm_bench/pipeline.py`, na
  suíte 0.13.0. Refina a [ADR 0026](0026-busca-nao-e-oferecida-no-ultimo-passo.md) e completa a
  [ADR 0042](0042-catalogo-e-ruido.md).

## Contexto

Uma revisão do código, feita antes da coleta completa, achou dois defeitos que o T07 não podia mostrar, porque usou no
máximo dois passos e uma amostra.

1. **Passos repetidos.** Quando uma busca não traz passagem nova, o prompt seguinte é igual ao anterior, com a mesma
   semente. O modelo tende a pedir a mesma busca até o penúltimo passo. Com as buscas reais do T07, a primeira não traria
   nada novo em 32% dos pedidos, na média das configurações de 4 e 8 passos
   ([evidência](../evidence/T15c-buscas-repetidas.txt)). São 56 dos 144 pipelines de cada modelo.
2. **Sorteios compartilhados.** O mesmo pipeline com 1, 3 e 5 amostras usava as mesmas sementes: a linha de 1 amostra
   repetia pedidos da linha de 3, e a de 3 repetia os da linha de 5. Isso ocorre em 27 dos 144 pipelines de cada modelo,
   todos sem recuperação. A ADR 0042 já tinha rejeitado ligar o ruído de três linhas da tabela.

## Decisão

1. **Se a busca não trouxe nada novo, o passo seguinte é o último:** o prompt pede a resposta com as passagens já
   reunidas. `max_steps` continua sendo um teto.
2. **Uma busca que não foi oferecida nunca é atendida.** O pedido encerra a tentativa como falha.
3. **Cada número de amostras tem a sua faixa de sementes.** Com uma amostra, a semente é a da tentativa, como no T07.
   Com 3, soma de 3.000 a 5.000; com 5, de 10.000 a 14.000. O passo entre repetições, de 100.000, continua acima disso.
4. **A versão da suíte passa a 0.13.0**, porque o que se mede mudou.

## Consequências

- Nenhum pedido se repete dentro de uma tentativa.
- **O T07 continua valendo:** com dois passos, o segundo já era o último, e com uma amostra as sementes não mudaram.
- As configurações de 4 e 8 passos ficam mais baratas e mais rápidas do que ficariam na 0.12.0. Quanto, só a coleta dirá.
- Uma busca com outras palavras deixa de ser possível depois de uma sem novidade. O modelo não sabia que a anterior tinha
  falhado, e por isso só o acaso o faria mudar de palavras.

## Alternativas consideradas

1. **Contar ao modelo o que ele já procurou.** Rejeitada agora: muda o prompt de todas as buscas, e o T07 teria de ser
   refeito.
2. **Trocar a semente a cada passo.** Rejeitada: em temperatura zero, o pedido continuaria o mesmo.
3. **Coletar como estava e declarar o limite.** Rejeitada pelo autor: seriam dias de máquina medindo repetição.

## Sustentado por

- `src/mollm_bench/pipeline.py`
- `tests/test_pipeline.py`
- `docs/evidence/T15c-buscas-repetidas.py`
- `docs/evidence/T15c-buscas-repetidas.txt`
- `docs/evidence/T15d-red.txt`
