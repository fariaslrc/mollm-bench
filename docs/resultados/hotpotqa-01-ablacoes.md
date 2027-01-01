# Ablacoes do metodo proposto

Gerado por `python -m mollm_bench.ablations`. Hipervolume entregue do metodo proposto menos o da versao sem o componente, semente a semente: permutacao de sinais, bilateral, e Holm a 5% sobre as nove tabelas do desenho, em uma familia por componente.

## Sem modelo inverso

Em aberto: 3 das 9 tabelas do desenho foram julgadas, 3 a favor do componente e nenhuma contra.

| Tarefa | Cenario | Pares | Entrega | Intervalo de 95% | p | p de Holm | Componente | Entrega sem a instabilidade | Erro de crenca |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| hotpotqa-distractor-f1 | batch | 31 | +0.0104 | +0.0055 a +0.0158 | 0.0002 | 0.0016 | apoiado | +0.0077 | -0.0016 |
| hotpotqa-distractor-f1 | low_budget | 31 | +0.0085 | +0.0050 a +0.0123 | 0.0002 | 0.0016 | apoiado | +0.0088 | -0.0000 |
| hotpotqa-distractor-f1 | realtime | 31 | +0.0108 | +0.0070 a +0.0149 | 0.0001 | 0.0009 | apoiado | +0.0110 | +0.0006 |

## Sem instabilidade como objetivo

Em aberto: 3 das 9 tabelas do desenho foram julgadas, 0 a favor do componente e nenhuma contra.

| Tarefa | Cenario | Pares | Entrega | Intervalo de 95% | p | p de Holm | Componente | Entrega sem a instabilidade | Erro de crenca |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| hotpotqa-distractor-f1 | batch | 31 | +0.0030 | +0.0001 a +0.0060 | 0.0602 | 0.4816 | sem resposta | +0.0015 | -0.0010 |
| hotpotqa-distractor-f1 | low_budget | 31 | +0.0040 | +0.0011 a +0.0072 | 0.0143 | 0.1287 | sem resposta | +0.0030 | -0.0010 |
| hotpotqa-distractor-f1 | realtime | 31 | +0.0037 | -0.0000 a +0.0081 | 0.0837 | 0.5858 | sem resposta | +0.0024 | -0.0004 |
