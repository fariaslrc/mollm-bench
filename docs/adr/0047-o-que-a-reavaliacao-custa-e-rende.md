# ADR 0047: o que a reavaliação custa e o que ela rende

- **Data:** 25/12/2026
- **Status:** regra escrita antes de medir. **Falta:** a medição e a decisão do autor sobre o método. Nada muda em
  `src/mollm_bench/proposed.py` por causa desta ADR.

## Contexto

A reavaliação do líder é a regra que distingue o método proposto ([ADR 0015](0015-metodo-proposto.md)). Duas medições em
tabelas inventadas não a favoreceram: sem ela, o método entregou mais em 41 de 60 execuções
([ADR 0044](0044-metodo-proposto-orcamento-e-escala.md)), e o quadro se repetiu na
[ADR 0046](0046-metodos-das-bibliotecas.md).

Só que aquelas tabelas não tinham ruído na latência: as repetições de uma configuração eram idênticas em custo e em
tempo. Na tabela real da T06, com temperatura zero, a latência variou nas 12 configurações: 6% da média na mediana, 37%
na maior. São só duas repetições por configuração. O teste tirava da reavaliação parte do que ela poderia corrigir.

## A pergunta e como medi-la

O que falta para a frente verdadeira se divide em duas parcelas exatas: o que a execução **nunca leu** e o que ela
**leu e julgou mal**. A reavaliação só reduz a segunda, e paga com a primeira, porque relê cerca de 20 pontos.

- **Tabelas:** 20, com sementes 201 a 220, que ninguém tinha visto; dois limites de latência e cinco sementes.
- **Ruído:** quatro níveis. O de antes; latência com 6%; latência com 35%; e latência com 35% com o triplo do ruído no
  erro e na instabilidade.
- **Comparações:** o método e a versão sem a regra, ambos com 200 avaliações; a versão sem a regra com 180, que mostra o
  preço das linhas perdidas; o método com 220, que mostra o ganho sem o preço; e uma variante de diagnóstico, que deixa
  as 20 releituras para o fim e as gasta no que está prestes a anunciar.

## A regra, escrita antes de medir

- **Intervalo:** a diferença é pareada por tabela, limite e semente, com intervalo de 95% por reamostragem de tabelas
  inteiras. Se ele inclui zero, a pergunta fica sem resposta naquele nível.
- **A reavaliação compensa** em um nível de ruído se a diferença na entrega, contra a versão sem ela, fica toda acima de
  zero. **Não compensa** se fica toda abaixo.
- **A causa** é lida em duas diferenças: o custo de 20 linhas a menos e o ganho de 20 releituras. Se o ganho não se
  distingue de zero, as releituras não servem. Se é positivo e menor que o custo, servem, mas saem caras.
- **O momento** é parte da causa se a variante do fim entrega mais do que o método como está.
- **O otimismo é relatado à parte.** Se a regra o reduz mesmo sem entregar mais, isso importa para a RQ2, mas não muda a
  resposta acima: a métrica principal é a entrega.
- **Nada muda no método por causa destes números.** O resultado é publicado seja qual for, e as opções voltam para o
  autor. A variante do fim é diagnóstico, e não proposta: adotá-la exigiria outra regra e outras tabelas.

## Sustentado por

- `src/mollm_bench/proposed.py`
- `docs/evidence/T17e-reavaliacao.py`
