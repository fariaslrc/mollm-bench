# Resultados

Gerado por `python -m mollm_bench.report`. Nenhum numero deste arquivo foi digitado a
mao; para refazer qualquer um deles, rode o comando sobre o mesmo arquivo de execucoes.

Ponto de referencia do hipervolume: 1.0000, 60.0000, 10.0000, 1.0000.

## Hipervolume acreditado

| Algoritmo | n | Media | Desvio | Mediana | IIQ | Minimo | Maximo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| im_c_moead_mixed | 10 | 301.5023 | 15.0007 | 304.6271 | 10.2056 | 273.3012 | 316.7877 |
| random_search | 10 | 304.7081 | 15.0607 | 302.1351 | 7.4428 | 270.7767 | 324.8879 |
| reduced_grid | 10 | 310.7424 | 12.2116 | 302.1351 | 22.7528 | 299.6659 | 324.8879 |

Friedman: estatistica 0.6500, 2 grau(s) de liberdade, p = 0.7225, 10 blocos. Diferenca critica de Nemenyi a 5%: 1.0478.

Postos medios: im_c_moead_mixed 2.15, random_search 2.05, reduced_grid 1.80.

## IGD+ contra a melhor frente conhecida

| Algoritmo | n | Media | Desvio | Mediana | IIQ | Minimo | Maximo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| im_c_moead_mixed | 10 | 0.0391 | 0.0343 | 0.0259 | 0.0425 | 0.0000 | 0.0918 |
| random_search | 10 | 0.0399 | 0.0468 | 0.0259 | 0.0141 | 0.0000 | 0.1534 |
| reduced_grid | 10 | 0.0022 | 0.0023 | 0.0022 | 0.0044 | 0.0000 | 0.0044 |

Friedman: estatistica 8.4500, 2 grau(s) de liberdade, p = 0.0146, 10 blocos. Diferenca critica de Nemenyi a 5%: 1.0478.

Postos medios: im_c_moead_mixed 2.40, random_search 2.35, reduced_grid 1.25.

## Taxa de viabilidade

| Algoritmo | n | Media | Desvio | Mediana | IIQ | Minimo | Maximo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| im_c_moead_mixed | 10 | 1.0000 | 0.0000 | 1.0000 | 0.0000 | 1.0000 | 1.0000 |
| random_search | 10 | 1.0000 | 0.0000 | 1.0000 | 0.0000 | 1.0000 | 1.0000 |
| reduced_grid | 10 | 1.0000 | 0.0000 | 1.0000 | 0.0000 | 1.0000 | 1.0000 |

Friedman: estatistica 0.0000, 2 grau(s) de liberdade, p = 1.0000, 10 blocos. Diferenca critica de Nemenyi a 5%: 1.0478.

Postos medios: im_c_moead_mixed 2.00, random_search 2.00, reduced_grid 2.00.

## Erro de crenca

| Algoritmo | n | Media | Desvio | Mediana | IIQ | Minimo | Maximo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| im_c_moead_mixed | 10 | 3.4613 | 8.3233 | 3.6612 | 5.4582 | -12.6110 | 15.1412 |
| random_search | 10 | 4.3974 | 6.5031 | 2.9268 | 6.7000 | -8.4779 | 12.6110 |
| reduced_grid | 10 | -1.5345 | 12.2116 | -10.1418 | 22.7528 | -12.6110 | 12.6110 |

## Tamanho de efeito A12 de Vargha-Delaney

Valor acima de 0,5 favorece o primeiro algoritmo do par, ja orientado para que maior seja melhor em toda metrica.

| Par | Hipervolume acreditado | IGD+ contra a melhor frente conhecida | Taxa de viabilidade | Erro de crenca |
| --- | --- | --- | --- | --- |
| im_c_moead_mixed vs random_search | 0.4700 | 0.5050 | 0.5000 | 0.5300 |
| im_c_moead_mixed vs reduced_grid | 0.3900 | 0.1500 | 0.5000 | 0.6300 |
| random_search vs reduced_grid | 0.4800 | 0.1000 | 0.5000 | 0.6400 |

