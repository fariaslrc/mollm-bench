# Resultados

Gerado por `python -m mollm_bench.report`. Nenhum numero deste arquivo foi digitado a
mao; para refazer qualquer um deles, rode o comando sobre as mesmas execucoes e releases.

Hipervolumes e erros de crenca sao fracoes do hipervolume da frente verdadeira da tabela:
1 e tudo o que ela permite.

## Hipervolume entregue, fora do desenho

Nao e o teste principal do estudo, que pede os dez metodos, as sementes 1 a 31 e 200 avaliacoes gastas por inteiro. Os numeros abaixo descrevem, e nao sustentam conclusao.

Friedman em cada tarefa e cenario, com as sementes como blocos. Holm a 5% sobre os nove testes planejados, e os que faltam contam como se nada dissessem. Rejeitar diz que algum metodo difere de outro. So a diferenca critica diz quais.

| Tarefa | Cenario | Blocos | Empatados | Estatistica | p | p de Holm | Decisao |
| --- | --- | --- | --- | --- | --- | --- | --- |
| hotpotqa-distractor-f1 | batch | 31 | 0 | 174.7513 | < 0.0001 | < 0.0001 | rejeita |
| hotpotqa-distractor-f1 | low_budget | 31 | 0 | 163.3636 | < 0.0001 | < 0.0001 | rejeita |
| hotpotqa-distractor-f1 | realtime | 31 | 0 | 176.5601 | < 0.0001 | < 0.0001 | rejeita |

## Hipotese da reavaliacao

A reavaliacao reduz o erro de crenca e nao aumenta a entrega. Diferencas entre o metodo proposto e a versao sem ela, semente a semente: permutacao de sinais, bilateral, e Holm a 5% sobre as nove tabelas do desenho. So o erro de crenca decide.

Em aberto: 0 das nove tabelas do desenho foram julgadas, e nenhuma contraria a hipotese.

| Tarefa | Cenario | Pares | Erro de crenca | p | p de Holm | Hipotese | Entrega (preco) | Intervalo de 95% | Erro de crenca sem a instabilidade | IGD+ de quem escolhe pelo anuncio |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| hotpotqa-distractor-f1 | batch | 31 | +0.0021 | 0.5973 | - | fora do desenho | -0.0167 | -0.0343 a -0.0002 | -0.0016 | +0.0117 |
| hotpotqa-distractor-f1 | low_budget | 31 | +0.0077 | 0.2325 | - | fora do desenho | -0.0206 | -0.0520 a +0.0092 | -0.0000 | +0.0180 |
| hotpotqa-distractor-f1 | realtime | 31 | +0.0032 | 0.5136 | - | fora do desenho | -0.0322 | -0.0627 a -0.0000 | +0.0010 | +0.0150 |

Uma diferenca de entrega que nao se distingue de zero nao prova que a entrega e igual.

## hotpotqa-distractor-f1, batch

Ponto de referencia: 0.9084, 1.1011, 5.2862, 0.0207. Frente verdadeira: 43 pontos. Orcamento: 50 avaliacoes.

### Hipervolume entregue

| Algoritmo | n | Media | Desvio | Mediana | IIQ | Minimo | Maximo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| im_c_moead | 31 | 0.8773 | 0.0364 | 0.8827 | 0.0513 | 0.7856 | 0.9400 |
| im_c_moead_mixed | 31 | 0.9121 | 0.0468 | 0.9135 | 0.0555 | 0.7944 | 0.9731 |
| im_c_moead_mixed_no_reeval | 31 | 0.9289 | 0.0312 | 0.9349 | 0.0365 | 0.8420 | 0.9739 |
| nsga2 | 31 | 0.8915 | 0.0568 | 0.9102 | 0.0626 | 0.6818 | 0.9571 |
| nsga3 | 31 | 0.8852 | 0.0652 | 0.9087 | 0.0719 | 0.6435 | 0.9599 |
| parego | 31 | 0.9645 | 0.0136 | 0.9660 | 0.0117 | 0.9212 | 0.9836 |
| qnehvi | 31 | 0.9655 | 0.0114 | 0.9667 | 0.0155 | 0.9455 | 0.9868 |
| random_search | 31 | 0.9000 | 0.0573 | 0.9092 | 0.0310 | 0.6586 | 0.9500 |
| reduced_grid | 31 | 0.8344 | 0.0064 | 0.8376 | 0.0032 | 0.8191 | 0.8385 |
| sms_emoa | 31 | 0.9088 | 0.0445 | 0.9192 | 0.0705 | 0.7970 | 0.9743 |

Friedman: estatistica 174.7513, 9 grau(s) de liberdade, 31 blocos, 0 com todos empatados; p de Holm < 0.0001.

Postos medios: im_c_moead 7.71, im_c_moead_mixed 4.90, im_c_moead_mixed_no_reeval 4.26, nsga2 6.58, nsga3 7.06, parego 1.97, qnehvi 1.84, random_search 5.65, reduced_grid 9.42, sms_emoa 5.61.

Diferenca critica de Nemenyi a 5%: 2.4332.

### IGD+ contra a frente verdadeira

| Algoritmo | n | Media | Desvio | Mediana | IIQ | Minimo | Maximo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| im_c_moead | 31 | 0.0665 | 0.0284 | 0.0540 | 0.0340 | 0.0277 | 0.1412 |
| im_c_moead_mixed | 31 | 0.0474 | 0.0332 | 0.0411 | 0.0411 | 0.0121 | 0.1581 |
| im_c_moead_mixed_no_reeval | 31 | 0.0344 | 0.0197 | 0.0281 | 0.0134 | 0.0115 | 0.0795 |
| nsga2 | 31 | 0.0585 | 0.0397 | 0.0476 | 0.0379 | 0.0157 | 0.1843 |
| nsga3 | 31 | 0.0587 | 0.0352 | 0.0463 | 0.0393 | 0.0186 | 0.1701 |
| parego | 31 | 0.0176 | 0.0107 | 0.0156 | 0.0086 | 0.0074 | 0.0582 |
| qnehvi | 31 | 0.0154 | 0.0056 | 0.0141 | 0.0057 | 0.0082 | 0.0359 |
| random_search | 31 | 0.0474 | 0.0269 | 0.0393 | 0.0183 | 0.0232 | 0.1580 |
| reduced_grid | 31 | 0.0797 | 0.0080 | 0.0761 | 0.0000 | 0.0761 | 0.0991 |
| sms_emoa | 31 | 0.0482 | 0.0245 | 0.0441 | 0.0287 | 0.0143 | 0.1161 |

Friedman: estatistica 157.3812, 9 grau(s) de liberdade, 31 blocos, 0 com todos empatados; p sem correcao < 0.0001; metrica secundaria, nao sustenta conclusao sozinha.

Postos medios: im_c_moead 7.84, im_c_moead_mixed 5.35, im_c_moead_mixed_no_reeval 4.03, nsga2 6.26, nsga3 6.77, parego 2.19, qnehvi 1.68, random_search 6.03, reduced_grid 8.74, sms_emoa 6.10.

### IGD+ de quem escolhe pelo anuncio

| Algoritmo | n | Media | Desvio | Mediana | IIQ | Minimo | Maximo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| im_c_moead | 31 | 0.1337 | 0.0912 | 0.1080 | 0.0957 | 0.0320 | 0.4069 |
| im_c_moead_mixed | 31 | 0.0863 | 0.0703 | 0.0790 | 0.0598 | 0.0137 | 0.3500 |
| im_c_moead_mixed_no_reeval | 31 | 0.0746 | 0.0644 | 0.0575 | 0.0746 | 0.0154 | 0.3054 |
| nsga2 | 31 | 0.1165 | 0.1055 | 0.0862 | 0.0777 | 0.0203 | 0.5100 |
| nsga3 | 31 | 0.1080 | 0.0716 | 0.0872 | 0.0842 | 0.0259 | 0.2991 |
| parego | 31 | 0.0375 | 0.0408 | 0.0221 | 0.0221 | 0.0084 | 0.1927 |
| qnehvi | 31 | 0.0281 | 0.0196 | 0.0209 | 0.0211 | 0.0105 | 0.1128 |
| random_search | 31 | 0.0781 | 0.0449 | 0.0651 | 0.0481 | 0.0353 | 0.2379 |
| reduced_grid | 31 | 0.1193 | 0.0340 | 0.1038 | 0.0523 | 0.0812 | 0.1870 |
| sms_emoa | 31 | 0.0875 | 0.0533 | 0.0705 | 0.0605 | 0.0162 | 0.2459 |

Friedman: estatistica 115.2933, 9 grau(s) de liberdade, 31 blocos, 0 com todos empatados; p sem correcao < 0.0001; metrica secundaria, nao sustenta conclusao sozinha.

Postos medios: im_c_moead 7.84, im_c_moead_mixed 5.35, im_c_moead_mixed_no_reeval 4.58, nsga2 6.29, nsga3 6.55, parego 2.65, qnehvi 2.06, random_search 5.65, reduced_grid 7.87, sms_emoa 6.16.

### Taxa de entrega viavel

| Algoritmo | n | Media | Desvio | Mediana | IIQ | Minimo | Maximo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| im_c_moead | 31 | 1.0000 | 0.0000 | 1.0000 | 0.0000 | 1.0000 | 1.0000 |
| im_c_moead_mixed | 31 | 1.0000 | 0.0000 | 1.0000 | 0.0000 | 1.0000 | 1.0000 |
| im_c_moead_mixed_no_reeval | 31 | 1.0000 | 0.0000 | 1.0000 | 0.0000 | 1.0000 | 1.0000 |
| nsga2 | 31 | 1.0000 | 0.0000 | 1.0000 | 0.0000 | 1.0000 | 1.0000 |
| nsga3 | 31 | 1.0000 | 0.0000 | 1.0000 | 0.0000 | 1.0000 | 1.0000 |
| parego | 31 | 1.0000 | 0.0000 | 1.0000 | 0.0000 | 1.0000 | 1.0000 |
| qnehvi | 31 | 1.0000 | 0.0000 | 1.0000 | 0.0000 | 1.0000 | 1.0000 |
| random_search | 31 | 1.0000 | 0.0000 | 1.0000 | 0.0000 | 1.0000 | 1.0000 |
| reduced_grid | 31 | 1.0000 | 0.0000 | 1.0000 | 0.0000 | 1.0000 | 1.0000 |
| sms_emoa | 31 | 1.0000 | 0.0000 | 1.0000 | 0.0000 | 1.0000 | 1.0000 |

Friedman: estatistica 0.0000, 9 grau(s) de liberdade, 31 blocos, 31 com todos empatados; p sem correcao = 1.0000; metrica secundaria, nao sustenta conclusao sozinha.

Postos medios: im_c_moead 5.50, im_c_moead_mixed 5.50, im_c_moead_mixed_no_reeval 5.50, nsga2 5.50, nsga3 5.50, parego 5.50, qnehvi 5.50, random_search 5.50, reduced_grid 5.50, sms_emoa 5.50.

### Hipervolume acreditado

| Algoritmo | n | Media | Desvio | Mediana | IIQ | Minimo | Maximo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| im_c_moead | 31 | 0.8945 | 0.0332 | 0.9059 | 0.0457 | 0.8164 | 0.9490 |
| im_c_moead_mixed | 31 | 0.9252 | 0.0418 | 0.9359 | 0.0560 | 0.7762 | 0.9733 |
| im_c_moead_mixed_no_reeval | 31 | 0.9399 | 0.0233 | 0.9442 | 0.0336 | 0.8886 | 0.9762 |
| nsga2 | 31 | 0.9127 | 0.0452 | 0.9155 | 0.0454 | 0.7402 | 0.9733 |
| nsga3 | 31 | 0.9054 | 0.0451 | 0.9179 | 0.0481 | 0.8102 | 0.9690 |
| parego | 31 | 0.9709 | 0.0117 | 0.9718 | 0.0158 | 0.9392 | 0.9921 |
| qnehvi | 31 | 0.9714 | 0.0130 | 0.9715 | 0.0180 | 0.9436 | 0.9922 |
| random_search | 31 | 0.9141 | 0.0304 | 0.9210 | 0.0372 | 0.8358 | 0.9527 |
| reduced_grid | 31 | 0.8529 | 0.0151 | 0.8544 | 0.0247 | 0.8290 | 0.8881 |
| sms_emoa | 31 | 0.9260 | 0.0371 | 0.9384 | 0.0567 | 0.8341 | 0.9851 |

### Parcela de falsos viaveis

| Algoritmo | n | Media | Desvio | Mediana | IIQ | Minimo | Maximo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| im_c_moead | 31 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| im_c_moead_mixed | 31 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| im_c_moead_mixed_no_reeval | 31 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| nsga2 | 31 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| nsga3 | 31 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| parego | 31 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| qnehvi | 31 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| random_search | 31 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| reduced_grid | 31 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| sms_emoa | 31 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |

### Erro de crenca

| Algoritmo | n | Media | Desvio | Mediana | IIQ | Minimo | Maximo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| im_c_moead | 31 | 0.0172 | 0.0224 | 0.0119 | 0.0247 | -0.0100 | 0.0858 |
| im_c_moead_mixed | 31 | 0.0131 | 0.0213 | 0.0038 | 0.0292 | -0.0182 | 0.0699 |
| im_c_moead_mixed_no_reeval | 31 | 0.0110 | 0.0147 | 0.0076 | 0.0140 | -0.0043 | 0.0558 |
| nsga2 | 31 | 0.0212 | 0.0205 | 0.0164 | 0.0269 | -0.0092 | 0.0710 |
| nsga3 | 31 | 0.0202 | 0.0364 | 0.0115 | 0.0178 | -0.0091 | 0.1920 |
| parego | 31 | 0.0063 | 0.0092 | 0.0025 | 0.0105 | -0.0097 | 0.0300 |
| qnehvi | 31 | 0.0059 | 0.0082 | 0.0039 | 0.0059 | -0.0050 | 0.0380 |
| random_search | 31 | 0.0141 | 0.0350 | 0.0060 | 0.0129 | -0.0128 | 0.1772 |
| reduced_grid | 31 | 0.0184 | 0.0189 | 0.0160 | 0.0225 | -0.0094 | 0.0690 |
| sms_emoa | 31 | 0.0172 | 0.0154 | 0.0109 | 0.0199 | -0.0078 | 0.0552 |

### Erro de crenca sem a instabilidade

| Algoritmo | n | Media | Desvio | Mediana | IIQ | Minimo | Maximo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| im_c_moead | 31 | 0.0021 | 0.0071 | 0.0025 | 0.0078 | -0.0137 | 0.0199 |
| im_c_moead_mixed | 31 | 0.0034 | 0.0089 | 0.0012 | 0.0106 | -0.0113 | 0.0320 |
| im_c_moead_mixed_no_reeval | 31 | 0.0050 | 0.0066 | 0.0037 | 0.0091 | -0.0039 | 0.0219 |
| nsga2 | 31 | 0.0052 | 0.0103 | 0.0043 | 0.0108 | -0.0180 | 0.0269 |
| nsga3 | 31 | 0.0043 | 0.0079 | 0.0020 | 0.0104 | -0.0065 | 0.0227 |
| parego | 31 | 0.0042 | 0.0066 | 0.0026 | 0.0052 | -0.0058 | 0.0209 |
| qnehvi | 31 | 0.0047 | 0.0064 | 0.0029 | 0.0035 | -0.0037 | 0.0223 |
| random_search | 31 | 0.0034 | 0.0097 | 0.0034 | 0.0096 | -0.0133 | 0.0274 |
| reduced_grid | 31 | 0.0044 | 0.0091 | 0.0031 | 0.0127 | -0.0123 | 0.0208 |
| sms_emoa | 31 | 0.0051 | 0.0079 | 0.0040 | 0.0094 | -0.0079 | 0.0232 |

### Orcamento ate 95% do hipervolume da frente verdadeira

Quem nao chegou entra na mediana como mais tarde do que qualquer avaliacao.

| Algoritmo | Chegaram | Mediana |
| --- | --- | --- |
| im_c_moead | 0 de 31 | mais de 50 |
| im_c_moead_mixed | 8 de 31 | mais de 50 |
| im_c_moead_mixed_no_reeval | 8 de 31 | mais de 50 |
| nsga2 | 2 de 31 | mais de 50 |
| nsga3 | 2 de 31 | mais de 50 |
| parego | 28 de 31 | 37 |
| qnehvi | 28 de 31 | 34 |
| random_search | 0 de 31 | mais de 50 |
| reduced_grid | 0 de 31 | mais de 50 |
| sms_emoa | 7 de 31 | mais de 50 |

### Tamanho de efeito A12 de Vargha-Delaney

Valor acima de 0,5 favorece o primeiro algoritmo do par, ja orientado para que maior seja melhor em toda metrica.

| Par | Hipervolume entregue | IGD+ contra a frente verdadeira | IGD+ de quem escolhe pelo anuncio | Taxa de entrega viavel |
| --- | --- | --- | --- | --- |
| im_c_moead vs im_c_moead_mixed | 0.2685 | 0.2934 | 0.3174 | 0.5000 |
| im_c_moead vs im_c_moead_mixed_no_reeval | 0.1353 | 0.1405 | 0.2539 | 0.5000 |
| im_c_moead vs nsga2 | 0.3569 | 0.3788 | 0.4069 | 0.5000 |
| im_c_moead vs nsga3 | 0.3757 | 0.3694 | 0.3985 | 0.5000 |
| im_c_moead vs parego | 0.0042 | 0.0250 | 0.0884 | 0.5000 |
| im_c_moead vs qnehvi | 0.0000 | 0.0031 | 0.0343 | 0.5000 |
| im_c_moead vs random_search | 0.2560 | 0.2320 | 0.2810 | 0.5000 |
| im_c_moead vs reduced_grid | 0.8814 | 0.7086 | 0.5349 | 0.5000 |
| im_c_moead vs sms_emoa | 0.2862 | 0.3122 | 0.3424 | 0.5000 |
| im_c_moead_mixed vs im_c_moead_mixed_no_reeval | 0.4100 | 0.3933 | 0.4422 | 0.5000 |
| im_c_moead_mixed vs nsga2 | 0.6181 | 0.5973 | 0.5921 | 0.5000 |
| im_c_moead_mixed vs nsga3 | 0.6316 | 0.6067 | 0.5858 | 0.5000 |
| im_c_moead_mixed vs parego | 0.1217 | 0.1509 | 0.2216 | 0.5000 |
| im_c_moead_mixed vs qnehvi | 0.1176 | 0.1134 | 0.1655 | 0.5000 |
| im_c_moead_mixed vs random_search | 0.5536 | 0.5359 | 0.4901 | 0.5000 |
| im_c_moead_mixed vs reduced_grid | 0.9355 | 0.8044 | 0.7451 | 0.5000 |
| im_c_moead_mixed vs sms_emoa | 0.5369 | 0.5463 | 0.5411 | 0.5000 |
| im_c_moead_mixed_no_reeval vs nsga2 | 0.7305 | 0.7232 | 0.6514 | 0.5000 |
| im_c_moead_mixed_no_reeval vs nsga3 | 0.7440 | 0.7555 | 0.6618 | 0.5000 |
| im_c_moead_mixed_no_reeval vs parego | 0.1270 | 0.1644 | 0.2477 | 0.5000 |
| im_c_moead_mixed_no_reeval vs qnehvi | 0.1186 | 0.1228 | 0.2019 | 0.5000 |
| im_c_moead_mixed_no_reeval vs random_search | 0.7024 | 0.7326 | 0.5963 | 0.5000 |
| im_c_moead_mixed_no_reeval vs reduced_grid | 1.0000 | 0.9220 | 0.7846 | 0.5000 |
| im_c_moead_mixed_no_reeval vs sms_emoa | 0.6202 | 0.6868 | 0.6233 | 0.5000 |
| nsga2 vs nsga3 | 0.5234 | 0.5193 | 0.5120 | 0.5000 |
| nsga2 vs parego | 0.0271 | 0.0728 | 0.1426 | 0.5000 |
| nsga2 vs qnehvi | 0.0177 | 0.0375 | 0.0905 | 0.5000 |
| nsga2 vs random_search | 0.4495 | 0.4318 | 0.3985 | 0.5000 |
| nsga2 vs reduced_grid | 0.8668 | 0.7950 | 0.6358 | 0.5000 |
| nsga2 vs sms_emoa | 0.4131 | 0.4454 | 0.4464 | 0.5000 |
| nsga3 vs parego | 0.0312 | 0.0489 | 0.1113 | 0.5000 |
| nsga3 vs qnehvi | 0.0177 | 0.0156 | 0.0624 | 0.5000 |
| nsga3 vs random_search | 0.4422 | 0.4017 | 0.3871 | 0.5000 |
| nsga3 vs reduced_grid | 0.8169 | 0.7867 | 0.6420 | 0.5000 |
| nsga3 vs sms_emoa | 0.3840 | 0.4235 | 0.4381 | 0.5000 |
| parego vs qnehvi | 0.5151 | 0.4651 | 0.4755 | 0.5000 |
| parego vs random_search | 0.9781 | 0.9469 | 0.8647 | 0.5000 |
| parego vs reduced_grid | 1.0000 | 1.0000 | 0.9178 | 0.5000 |
| parego vs sms_emoa | 0.9199 | 0.9168 | 0.8460 | 0.5000 |
| qnehvi vs random_search | 0.9948 | 0.9865 | 0.9303 | 0.5000 |
| qnehvi vs reduced_grid | 1.0000 | 1.0000 | 0.9813 | 0.5000 |
| qnehvi vs sms_emoa | 0.9188 | 0.9573 | 0.9084 | 0.5000 |
| random_search vs reduced_grid | 0.9355 | 0.9355 | 0.8189 | 0.5000 |
| random_search vs sms_emoa | 0.4662 | 0.5161 | 0.5578 | 0.5000 |
| reduced_grid vs sms_emoa | 0.0593 | 0.1124 | 0.2581 | 0.5000 |

## hotpotqa-distractor-f1, low_budget

Ponto de referencia: 0.9071, 0.3687, 5.2302, 0.0207. Frente verdadeira: 42 pontos. Orcamento: 50 avaliacoes.

### Hipervolume entregue

| Algoritmo | n | Media | Desvio | Mediana | IIQ | Minimo | Maximo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| im_c_moead | 31 | 0.8363 | 0.0608 | 0.8408 | 0.0949 | 0.7275 | 0.9601 |
| im_c_moead_mixed | 31 | 0.8951 | 0.0870 | 0.9123 | 0.0847 | 0.6109 | 0.9727 |
| im_c_moead_mixed_no_reeval | 31 | 0.9157 | 0.0545 | 0.9199 | 0.0688 | 0.7625 | 0.9801 |
| nsga2 | 31 | 0.8223 | 0.1116 | 0.8431 | 0.1016 | 0.4285 | 0.9720 |
| nsga3 | 31 | 0.8288 | 0.1028 | 0.8564 | 0.0912 | 0.4936 | 0.9434 |
| parego | 31 | 0.9469 | 0.0343 | 0.9545 | 0.0293 | 0.7982 | 0.9883 |
| qnehvi | 31 | 0.9618 | 0.0157 | 0.9642 | 0.0228 | 0.9282 | 0.9899 |
| random_search | 31 | 0.8598 | 0.0640 | 0.8729 | 0.0424 | 0.6011 | 0.9283 |
| reduced_grid | 31 | 0.8008 | 0.0101 | 0.8061 | 0.0101 | 0.7770 | 0.8084 |
| sms_emoa | 31 | 0.8691 | 0.0620 | 0.8899 | 0.0767 | 0.6544 | 0.9465 |

Friedman: estatistica 163.3636, 9 grau(s) de liberdade, 31 blocos, 0 com todos empatados; p de Holm < 0.0001.

Postos medios: im_c_moead 7.42, im_c_moead_mixed 4.35, im_c_moead_mixed_no_reeval 3.74, nsga2 7.06, nsga3 7.10, parego 2.45, qnehvi 1.71, random_search 6.55, reduced_grid 8.71, sms_emoa 5.90.

Diferenca critica de Nemenyi a 5%: 2.4332.

### IGD+ contra a frente verdadeira

| Algoritmo | n | Media | Desvio | Mediana | IIQ | Minimo | Maximo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| im_c_moead | 31 | 0.0876 | 0.0378 | 0.0839 | 0.0483 | 0.0217 | 0.1764 |
| im_c_moead_mixed | 31 | 0.0576 | 0.0516 | 0.0431 | 0.0412 | 0.0160 | 0.2337 |
| im_c_moead_mixed_no_reeval | 31 | 0.0462 | 0.0354 | 0.0381 | 0.0328 | 0.0139 | 0.1854 |
| nsga2 | 31 | 0.0919 | 0.0580 | 0.0772 | 0.0586 | 0.0194 | 0.2928 |
| nsga3 | 31 | 0.0903 | 0.0555 | 0.0770 | 0.0473 | 0.0252 | 0.2707 |
| parego | 31 | 0.0281 | 0.0201 | 0.0219 | 0.0170 | 0.0111 | 0.1214 |
| qnehvi | 31 | 0.0199 | 0.0057 | 0.0197 | 0.0073 | 0.0103 | 0.0326 |
| random_search | 31 | 0.0699 | 0.0328 | 0.0655 | 0.0295 | 0.0368 | 0.1982 |
| reduced_grid | 31 | 0.1142 | 0.0052 | 0.1123 | 0.0013 | 0.1113 | 0.1292 |
| sms_emoa | 31 | 0.0725 | 0.0351 | 0.0581 | 0.0513 | 0.0303 | 0.1808 |

Friedman: estatistica 159.6686, 9 grau(s) de liberdade, 31 blocos, 0 com todos empatados; p sem correcao < 0.0001; metrica secundaria, nao sustenta conclusao sozinha.

Postos medios: im_c_moead 7.13, im_c_moead_mixed 4.52, im_c_moead_mixed_no_reeval 3.97, nsga2 7.06, nsga3 6.94, parego 2.55, qnehvi 1.65, random_search 6.16, reduced_grid 9.03, sms_emoa 6.00.

### IGD+ de quem escolhe pelo anuncio

| Algoritmo | n | Media | Desvio | Mediana | IIQ | Minimo | Maximo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| im_c_moead | 31 | 0.1445 | 0.0796 | 0.1202 | 0.1119 | 0.0237 | 0.3627 |
| im_c_moead_mixed | 31 | 0.0959 | 0.1045 | 0.0655 | 0.0574 | 0.0169 | 0.4076 |
| im_c_moead_mixed_no_reeval | 31 | 0.0779 | 0.0574 | 0.0580 | 0.0655 | 0.0181 | 0.2315 |
| nsga2 | 31 | 0.1571 | 0.1042 | 0.1226 | 0.1545 | 0.0385 | 0.4121 |
| nsga3 | 31 | 0.1638 | 0.1499 | 0.1051 | 0.1416 | 0.0382 | 0.6491 |
| parego | 31 | 0.0530 | 0.0559 | 0.0337 | 0.0285 | 0.0142 | 0.2334 |
| qnehvi | 31 | 0.0309 | 0.0135 | 0.0262 | 0.0192 | 0.0151 | 0.0605 |
| random_search | 31 | 0.1021 | 0.0477 | 0.0897 | 0.0482 | 0.0465 | 0.2387 |
| reduced_grid | 31 | 0.1586 | 0.0326 | 0.1486 | 0.0366 | 0.1202 | 0.2496 |
| sms_emoa | 31 | 0.1289 | 0.0721 | 0.0952 | 0.1082 | 0.0392 | 0.2685 |

Friedman: estatistica 131.0516, 9 grau(s) de liberdade, 31 blocos, 0 com todos empatados; p sem correcao < 0.0001; metrica secundaria, nao sustenta conclusao sozinha.

Postos medios: im_c_moead 6.90, im_c_moead_mixed 4.35, im_c_moead_mixed_no_reeval 4.32, nsga2 7.03, nsga3 6.84, parego 2.77, qnehvi 1.84, random_search 5.87, reduced_grid 8.13, sms_emoa 6.94.

### Taxa de entrega viavel

| Algoritmo | n | Media | Desvio | Mediana | IIQ | Minimo | Maximo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| im_c_moead | 31 | 1.0000 | 0.0000 | 1.0000 | 0.0000 | 1.0000 | 1.0000 |
| im_c_moead_mixed | 31 | 1.0000 | 0.0000 | 1.0000 | 0.0000 | 1.0000 | 1.0000 |
| im_c_moead_mixed_no_reeval | 31 | 1.0000 | 0.0000 | 1.0000 | 0.0000 | 1.0000 | 1.0000 |
| nsga2 | 31 | 1.0000 | 0.0000 | 1.0000 | 0.0000 | 1.0000 | 1.0000 |
| nsga3 | 31 | 1.0000 | 0.0000 | 1.0000 | 0.0000 | 1.0000 | 1.0000 |
| parego | 31 | 1.0000 | 0.0000 | 1.0000 | 0.0000 | 1.0000 | 1.0000 |
| qnehvi | 31 | 1.0000 | 0.0000 | 1.0000 | 0.0000 | 1.0000 | 1.0000 |
| random_search | 31 | 1.0000 | 0.0000 | 1.0000 | 0.0000 | 1.0000 | 1.0000 |
| reduced_grid | 31 | 1.0000 | 0.0000 | 1.0000 | 0.0000 | 1.0000 | 1.0000 |
| sms_emoa | 31 | 1.0000 | 0.0000 | 1.0000 | 0.0000 | 1.0000 | 1.0000 |

Friedman: estatistica 0.0000, 9 grau(s) de liberdade, 31 blocos, 31 com todos empatados; p sem correcao = 1.0000; metrica secundaria, nao sustenta conclusao sozinha.

Postos medios: im_c_moead 5.50, im_c_moead_mixed 5.50, im_c_moead_mixed_no_reeval 5.50, nsga2 5.50, nsga3 5.50, parego 5.50, qnehvi 5.50, random_search 5.50, reduced_grid 5.50, sms_emoa 5.50.

### Hipervolume acreditado

| Algoritmo | n | Media | Desvio | Mediana | IIQ | Minimo | Maximo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| im_c_moead | 31 | 0.8627 | 0.0514 | 0.8666 | 0.0835 | 0.7736 | 0.9547 |
| im_c_moead_mixed | 31 | 0.9133 | 0.0625 | 0.9348 | 0.0769 | 0.7493 | 0.9874 |
| im_c_moead_mixed_no_reeval | 31 | 0.9262 | 0.0470 | 0.9317 | 0.0602 | 0.7750 | 0.9805 |
| nsga2 | 31 | 0.8615 | 0.0833 | 0.8778 | 0.0628 | 0.5787 | 0.9789 |
| nsga3 | 31 | 0.8645 | 0.0658 | 0.8746 | 0.0670 | 0.6292 | 0.9479 |
| parego | 31 | 0.9556 | 0.0284 | 0.9593 | 0.0245 | 0.8465 | 0.9948 |
| qnehvi | 31 | 0.9661 | 0.0147 | 0.9717 | 0.0208 | 0.9339 | 0.9954 |
| random_search | 31 | 0.8767 | 0.0425 | 0.8808 | 0.0331 | 0.7248 | 0.9347 |
| reduced_grid | 31 | 0.8293 | 0.0238 | 0.8304 | 0.0387 | 0.7923 | 0.8807 |
| sms_emoa | 31 | 0.8976 | 0.0374 | 0.9032 | 0.0346 | 0.8123 | 0.9622 |

### Parcela de falsos viaveis

| Algoritmo | n | Media | Desvio | Mediana | IIQ | Minimo | Maximo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| im_c_moead | 31 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| im_c_moead_mixed | 31 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| im_c_moead_mixed_no_reeval | 31 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| nsga2 | 31 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| nsga3 | 31 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| parego | 31 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| qnehvi | 31 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| random_search | 31 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| reduced_grid | 31 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| sms_emoa | 31 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |

### Erro de crenca

| Algoritmo | n | Media | Desvio | Mediana | IIQ | Minimo | Maximo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| im_c_moead | 31 | 0.0263 | 0.0332 | 0.0215 | 0.0411 | -0.0223 | 0.1385 |
| im_c_moead_mixed | 31 | 0.0182 | 0.0365 | 0.0025 | 0.0222 | -0.0085 | 0.1384 |
| im_c_moead_mixed_no_reeval | 31 | 0.0105 | 0.0151 | 0.0057 | 0.0139 | -0.0043 | 0.0566 |
| nsga2 | 31 | 0.0391 | 0.0408 | 0.0226 | 0.0497 | -0.0149 | 0.1502 |
| nsga3 | 31 | 0.0357 | 0.0491 | 0.0205 | 0.0495 | -0.0332 | 0.2222 |
| parego | 31 | 0.0087 | 0.0132 | 0.0045 | 0.0110 | -0.0124 | 0.0483 |
| qnehvi | 31 | 0.0043 | 0.0062 | 0.0025 | 0.0046 | -0.0062 | 0.0231 |
| random_search | 31 | 0.0169 | 0.0280 | 0.0110 | 0.0158 | -0.0137 | 0.1237 |
| reduced_grid | 31 | 0.0285 | 0.0313 | 0.0224 | 0.0442 | -0.0157 | 0.1032 |
| sms_emoa | 31 | 0.0285 | 0.0350 | 0.0184 | 0.0333 | -0.0105 | 0.1657 |

### Erro de crenca sem a instabilidade

| Algoritmo | n | Media | Desvio | Mediana | IIQ | Minimo | Maximo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| im_c_moead | 31 | 0.0040 | 0.0080 | 0.0040 | 0.0102 | -0.0121 | 0.0192 |
| im_c_moead_mixed | 31 | 0.0031 | 0.0068 | 0.0015 | 0.0066 | -0.0124 | 0.0221 |
| im_c_moead_mixed_no_reeval | 31 | 0.0031 | 0.0055 | 0.0025 | 0.0066 | -0.0075 | 0.0149 |
| nsga2 | 31 | 0.0049 | 0.0083 | 0.0047 | 0.0113 | -0.0152 | 0.0199 |
| nsga3 | 31 | 0.0032 | 0.0067 | 0.0037 | 0.0059 | -0.0112 | 0.0228 |
| parego | 31 | 0.0036 | 0.0046 | 0.0034 | 0.0078 | -0.0041 | 0.0129 |
| qnehvi | 31 | 0.0032 | 0.0061 | 0.0013 | 0.0053 | -0.0034 | 0.0265 |
| random_search | 31 | 0.0044 | 0.0076 | 0.0035 | 0.0082 | -0.0115 | 0.0213 |
| reduced_grid | 31 | 0.0053 | 0.0097 | 0.0070 | 0.0169 | -0.0117 | 0.0207 |
| sms_emoa | 31 | 0.0030 | 0.0074 | 0.0023 | 0.0096 | -0.0142 | 0.0193 |

### Orcamento ate 95% do hipervolume da frente verdadeira

Quem nao chegou entra na mediana como mais tarde do que qualquer avaliacao.

| Algoritmo | Chegaram | Mediana |
| --- | --- | --- |
| im_c_moead | 1 de 31 | mais de 50 |
| im_c_moead_mixed | 11 de 31 | mais de 50 |
| im_c_moead_mixed_no_reeval | 9 de 31 | mais de 50 |
| nsga2 | 1 de 31 | mais de 50 |
| nsga3 | 0 de 31 | mais de 50 |
| parego | 16 de 31 | 49 |
| qnehvi | 24 de 31 | 41 |
| random_search | 0 de 31 | mais de 50 |
| reduced_grid | 0 de 31 | mais de 50 |
| sms_emoa | 0 de 31 | mais de 50 |

### Tamanho de efeito A12 de Vargha-Delaney

Valor acima de 0,5 favorece o primeiro algoritmo do par, ja orientado para que maior seja melhor em toda metrica.

| Par | Hipervolume entregue | IGD+ contra a frente verdadeira | IGD+ de quem escolhe pelo anuncio | Taxa de entrega viavel |
| --- | --- | --- | --- | --- |
| im_c_moead vs im_c_moead_mixed | 0.2341 | 0.2425 | 0.2581 | 0.5000 |
| im_c_moead vs im_c_moead_mixed_no_reeval | 0.1644 | 0.1748 | 0.2320 | 0.5000 |
| im_c_moead vs nsga2 | 0.4787 | 0.4828 | 0.5099 | 0.5000 |
| im_c_moead vs nsga3 | 0.4610 | 0.4651 | 0.4683 | 0.5000 |
| im_c_moead vs parego | 0.0572 | 0.0624 | 0.1280 | 0.5000 |
| im_c_moead vs qnehvi | 0.0187 | 0.0187 | 0.0385 | 0.5000 |
| im_c_moead vs random_search | 0.3371 | 0.3278 | 0.3413 | 0.5000 |
| im_c_moead vs reduced_grid | 0.6753 | 0.7586 | 0.5890 | 0.5000 |
| im_c_moead vs sms_emoa | 0.3236 | 0.3684 | 0.4339 | 0.5000 |
| im_c_moead_mixed vs im_c_moead_mixed_no_reeval | 0.4495 | 0.4568 | 0.5088 | 0.5000 |
| im_c_moead_mixed vs nsga2 | 0.7430 | 0.7357 | 0.7388 | 0.5000 |
| im_c_moead_mixed vs nsga3 | 0.7575 | 0.7388 | 0.6930 | 0.5000 |
| im_c_moead_mixed vs parego | 0.2966 | 0.2674 | 0.3236 | 0.5000 |
| im_c_moead_mixed vs qnehvi | 0.1925 | 0.1717 | 0.2268 | 0.5000 |
| im_c_moead_mixed vs random_search | 0.7315 | 0.6982 | 0.6743 | 0.5000 |
| im_c_moead_mixed vs reduced_grid | 0.9032 | 0.8512 | 0.8491 | 0.5000 |
| im_c_moead_mixed vs sms_emoa | 0.6795 | 0.6857 | 0.7024 | 0.5000 |
| im_c_moead_mixed_no_reeval vs nsga2 | 0.8096 | 0.7971 | 0.7586 | 0.5000 |
| im_c_moead_mixed_no_reeval vs nsga3 | 0.8179 | 0.8044 | 0.7253 | 0.5000 |
| im_c_moead_mixed_no_reeval vs parego | 0.3226 | 0.3028 | 0.3122 | 0.5000 |
| im_c_moead_mixed_no_reeval vs qnehvi | 0.2102 | 0.1988 | 0.1977 | 0.5000 |
| im_c_moead_mixed_no_reeval vs random_search | 0.7992 | 0.7638 | 0.6805 | 0.5000 |
| im_c_moead_mixed_no_reeval vs reduced_grid | 0.9469 | 0.9542 | 0.8751 | 0.5000 |
| im_c_moead_mixed_no_reeval vs sms_emoa | 0.7378 | 0.7471 | 0.7326 | 0.5000 |
| nsga2 vs nsga3 | 0.4776 | 0.4860 | 0.4631 | 0.5000 |
| nsga2 vs parego | 0.0760 | 0.0739 | 0.1155 | 0.5000 |
| nsga2 vs qnehvi | 0.0291 | 0.0198 | 0.0219 | 0.5000 |
| nsga2 vs random_search | 0.3673 | 0.3829 | 0.3580 | 0.5000 |
| nsga2 vs reduced_grid | 0.6837 | 0.7825 | 0.6254 | 0.5000 |
| nsga2 vs sms_emoa | 0.3548 | 0.4058 | 0.4339 | 0.5000 |
| nsga3 vs parego | 0.0656 | 0.0645 | 0.1363 | 0.5000 |
| nsga3 vs qnehvi | 0.0135 | 0.0094 | 0.0343 | 0.5000 |
| nsga3 vs random_search | 0.3913 | 0.3715 | 0.4183 | 0.5000 |
| nsga3 vs reduced_grid | 0.7159 | 0.8117 | 0.6379 | 0.5000 |
| nsga3 vs sms_emoa | 0.3715 | 0.4214 | 0.4818 | 0.5000 |
| parego vs qnehvi | 0.3517 | 0.3538 | 0.4110 | 0.5000 |
| parego vs random_search | 0.9605 | 0.9553 | 0.8616 | 0.5000 |
| parego vs reduced_grid | 0.9792 | 0.9729 | 0.9022 | 0.5000 |
| parego vs sms_emoa | 0.9199 | 0.9240 | 0.8762 | 0.5000 |
| qnehvi vs random_search | 0.9990 | 1.0000 | 0.9823 | 0.5000 |
| qnehvi vs reduced_grid | 1.0000 | 1.0000 | 1.0000 | 0.5000 |
| qnehvi vs sms_emoa | 0.9875 | 0.9979 | 0.9802 | 0.5000 |
| random_search vs reduced_grid | 0.9168 | 0.9168 | 0.8481 | 0.5000 |
| random_search vs sms_emoa | 0.4329 | 0.5151 | 0.5796 | 0.5000 |
| reduced_grid vs sms_emoa | 0.1061 | 0.0812 | 0.3392 | 0.5000 |

## hotpotqa-distractor-f1, realtime

Ponto de referencia: 0.9050, 0.3523, 2.0864, 0.0207. Frente verdadeira: 36 pontos. Orcamento: 50 avaliacoes.

### Hipervolume entregue

| Algoritmo | n | Media | Desvio | Mediana | IIQ | Minimo | Maximo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| im_c_moead | 31 | 0.7815 | 0.1037 | 0.7854 | 0.1387 | 0.5286 | 0.9405 |
| im_c_moead_mixed | 31 | 0.8801 | 0.0807 | 0.8905 | 0.0406 | 0.5867 | 0.9736 |
| im_c_moead_mixed_no_reeval | 31 | 0.9124 | 0.0709 | 0.9274 | 0.0772 | 0.6458 | 0.9775 |
| nsga2 | 31 | 0.8122 | 0.1009 | 0.8256 | 0.1097 | 0.5438 | 0.9462 |
| nsga3 | 31 | 0.8301 | 0.0980 | 0.8553 | 0.0835 | 0.4925 | 0.9512 |
| parego | 31 | 0.9389 | 0.0296 | 0.9430 | 0.0401 | 0.8603 | 0.9805 |
| qnehvi | 31 | 0.9724 | 0.0165 | 0.9774 | 0.0213 | 0.9221 | 0.9900 |
| random_search | 31 | 0.8276 | 0.0841 | 0.8496 | 0.0578 | 0.5261 | 0.9258 |
| reduced_grid | 31 | 0.7682 | 0.0175 | 0.7737 | 0.0051 | 0.7181 | 0.7778 |
| sms_emoa | 31 | 0.8621 | 0.0778 | 0.8864 | 0.1125 | 0.6832 | 0.9656 |

Friedman: estatistica 176.5601, 9 grau(s) de liberdade, 31 blocos, 0 com todos empatados; p de Holm < 0.0001.

Postos medios: im_c_moead 8.13, im_c_moead_mixed 4.90, im_c_moead_mixed_no_reeval 3.58, nsga2 7.10, nsga3 6.39, parego 2.65, qnehvi 1.35, random_search 6.77, reduced_grid 8.81, sms_emoa 5.32.

Diferenca critica de Nemenyi a 5%: 2.4332.

### IGD+ contra a frente verdadeira

| Algoritmo | n | Media | Desvio | Mediana | IIQ | Minimo | Maximo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| im_c_moead | 31 | 0.1150 | 0.0619 | 0.1058 | 0.0772 | 0.0313 | 0.2899 |
| im_c_moead_mixed | 31 | 0.0586 | 0.0541 | 0.0462 | 0.0254 | 0.0168 | 0.2792 |
| im_c_moead_mixed_no_reeval | 31 | 0.0448 | 0.0403 | 0.0348 | 0.0293 | 0.0144 | 0.2016 |
| nsga2 | 31 | 0.1006 | 0.0549 | 0.0847 | 0.0589 | 0.0293 | 0.2449 |
| nsga3 | 31 | 0.0863 | 0.0539 | 0.0670 | 0.0500 | 0.0230 | 0.2804 |
| parego | 31 | 0.0350 | 0.0159 | 0.0354 | 0.0225 | 0.0120 | 0.0688 |
| qnehvi | 31 | 0.0178 | 0.0060 | 0.0173 | 0.0057 | 0.0116 | 0.0354 |
| random_search | 31 | 0.0832 | 0.0444 | 0.0717 | 0.0345 | 0.0401 | 0.2452 |
| reduced_grid | 31 | 0.1254 | 0.0044 | 0.1240 | 0.0009 | 0.1232 | 0.1373 |
| sms_emoa | 31 | 0.0685 | 0.0412 | 0.0550 | 0.0498 | 0.0195 | 0.1934 |

Friedman: estatistica 172.3584, 9 grau(s) de liberdade, 31 blocos, 0 com todos empatados; p sem correcao < 0.0001; metrica secundaria, nao sustenta conclusao sozinha.

Postos medios: im_c_moead 8.00, im_c_moead_mixed 4.71, im_c_moead_mixed_no_reeval 3.58, nsga2 7.19, nsga3 6.58, parego 2.87, qnehvi 1.35, random_search 6.55, reduced_grid 8.84, sms_emoa 5.32.

### IGD+ de quem escolhe pelo anuncio

| Algoritmo | n | Media | Desvio | Mediana | IIQ | Minimo | Maximo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| im_c_moead | 31 | 0.1728 | 0.0966 | 0.1548 | 0.1151 | 0.0341 | 0.4953 |
| im_c_moead_mixed | 31 | 0.0837 | 0.0782 | 0.0584 | 0.0286 | 0.0205 | 0.2987 |
| im_c_moead_mixed_no_reeval | 31 | 0.0687 | 0.0714 | 0.0483 | 0.0341 | 0.0175 | 0.3494 |
| nsga2 | 31 | 0.1682 | 0.1065 | 0.1280 | 0.1519 | 0.0339 | 0.4555 |
| nsga3 | 31 | 0.1608 | 0.1101 | 0.1349 | 0.1434 | 0.0313 | 0.4139 |
| parego | 31 | 0.0661 | 0.0595 | 0.0458 | 0.0449 | 0.0161 | 0.2590 |
| qnehvi | 31 | 0.0294 | 0.0155 | 0.0239 | 0.0144 | 0.0150 | 0.0753 |
| random_search | 31 | 0.1184 | 0.0664 | 0.1005 | 0.0640 | 0.0555 | 0.3369 |
| reduced_grid | 31 | 0.1607 | 0.0256 | 0.1552 | 0.0358 | 0.1267 | 0.2276 |
| sms_emoa | 31 | 0.1312 | 0.1022 | 0.0943 | 0.1146 | 0.0249 | 0.4311 |

Friedman: estatistica 143.1713, 9 grau(s) de liberdade, 31 blocos, 0 com todos empatados; p sem correcao < 0.0001; metrica secundaria, nao sustenta conclusao sozinha.

Postos medios: im_c_moead 7.81, im_c_moead_mixed 4.48, im_c_moead_mixed_no_reeval 3.55, nsga2 7.45, nsga3 6.77, parego 3.23, qnehvi 1.61, random_search 6.32, reduced_grid 7.87, sms_emoa 5.90.

### Taxa de entrega viavel

| Algoritmo | n | Media | Desvio | Mediana | IIQ | Minimo | Maximo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| im_c_moead | 31 | 1.0000 | 0.0000 | 1.0000 | 0.0000 | 1.0000 | 1.0000 |
| im_c_moead_mixed | 31 | 1.0000 | 0.0000 | 1.0000 | 0.0000 | 1.0000 | 1.0000 |
| im_c_moead_mixed_no_reeval | 31 | 1.0000 | 0.0000 | 1.0000 | 0.0000 | 1.0000 | 1.0000 |
| nsga2 | 31 | 1.0000 | 0.0000 | 1.0000 | 0.0000 | 1.0000 | 1.0000 |
| nsga3 | 31 | 1.0000 | 0.0000 | 1.0000 | 0.0000 | 1.0000 | 1.0000 |
| parego | 31 | 1.0000 | 0.0000 | 1.0000 | 0.0000 | 1.0000 | 1.0000 |
| qnehvi | 31 | 1.0000 | 0.0000 | 1.0000 | 0.0000 | 1.0000 | 1.0000 |
| random_search | 31 | 1.0000 | 0.0000 | 1.0000 | 0.0000 | 1.0000 | 1.0000 |
| reduced_grid | 31 | 1.0000 | 0.0000 | 1.0000 | 0.0000 | 1.0000 | 1.0000 |
| sms_emoa | 31 | 1.0000 | 0.0000 | 1.0000 | 0.0000 | 1.0000 | 1.0000 |

Friedman: estatistica 0.0000, 9 grau(s) de liberdade, 31 blocos, 31 com todos empatados; p sem correcao = 1.0000; metrica secundaria, nao sustenta conclusao sozinha.

Postos medios: im_c_moead 5.50, im_c_moead_mixed 5.50, im_c_moead_mixed_no_reeval 5.50, nsga2 5.50, nsga3 5.50, parego 5.50, qnehvi 5.50, random_search 5.50, reduced_grid 5.50, sms_emoa 5.50.

### Hipervolume acreditado

| Algoritmo | n | Media | Desvio | Mediana | IIQ | Minimo | Maximo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| im_c_moead | 31 | 0.8189 | 0.0877 | 0.8485 | 0.1218 | 0.6133 | 0.9389 |
| im_c_moead_mixed | 31 | 0.8908 | 0.0721 | 0.8990 | 0.0541 | 0.6226 | 0.9726 |
| im_c_moead_mixed_no_reeval | 31 | 0.9199 | 0.0596 | 0.9322 | 0.0718 | 0.7374 | 0.9873 |
| nsga2 | 31 | 0.8600 | 0.0577 | 0.8696 | 0.0836 | 0.7136 | 0.9508 |
| nsga3 | 31 | 0.8585 | 0.0709 | 0.8690 | 0.0554 | 0.6490 | 0.9672 |
| parego | 31 | 0.9485 | 0.0306 | 0.9551 | 0.0480 | 0.8659 | 0.9886 |
| qnehvi | 31 | 0.9787 | 0.0164 | 0.9835 | 0.0175 | 0.9234 | 0.9982 |
| random_search | 31 | 0.8424 | 0.0666 | 0.8576 | 0.0473 | 0.6263 | 0.9292 |
| reduced_grid | 31 | 0.7987 | 0.0372 | 0.8020 | 0.0487 | 0.7271 | 0.8603 |
| sms_emoa | 31 | 0.8788 | 0.0717 | 0.9007 | 0.0870 | 0.6705 | 0.9681 |

### Parcela de falsos viaveis

| Algoritmo | n | Media | Desvio | Mediana | IIQ | Minimo | Maximo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| im_c_moead | 31 | 0.0076 | 0.0213 | 0.0000 | 0.0000 | 0.0000 | 0.0909 |
| im_c_moead_mixed | 31 | 0.0105 | 0.0290 | 0.0000 | 0.0000 | 0.0000 | 0.1176 |
| im_c_moead_mixed_no_reeval | 31 | 0.0080 | 0.0215 | 0.0000 | 0.0000 | 0.0000 | 0.0714 |
| nsga2 | 31 | 0.0128 | 0.0244 | 0.0000 | 0.0000 | 0.0000 | 0.0667 |
| nsga3 | 31 | 0.0158 | 0.0305 | 0.0000 | 0.0000 | 0.0000 | 0.0833 |
| parego | 31 | 0.0034 | 0.0135 | 0.0000 | 0.0000 | 0.0000 | 0.0625 |
| qnehvi | 31 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| random_search | 31 | 0.0161 | 0.0390 | 0.0000 | 0.0000 | 0.0000 | 0.1818 |
| reduced_grid | 31 | 0.0863 | 0.0294 | 0.0952 | 0.0428 | 0.0000 | 0.1250 |
| sms_emoa | 31 | 0.0199 | 0.0396 | 0.0000 | 0.0227 | 0.0000 | 0.1538 |

### Erro de crenca

| Algoritmo | n | Media | Desvio | Mediana | IIQ | Minimo | Maximo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| im_c_moead | 31 | 0.0374 | 0.0497 | 0.0180 | 0.0618 | -0.0132 | 0.2016 |
| im_c_moead_mixed | 31 | 0.0107 | 0.0198 | 0.0043 | 0.0155 | -0.0056 | 0.0973 |
| im_c_moead_mixed_no_reeval | 31 | 0.0075 | 0.0238 | 0.0034 | 0.0114 | -0.0508 | 0.0915 |
| nsga2 | 31 | 0.0477 | 0.0582 | 0.0379 | 0.0681 | -0.0170 | 0.2073 |
| nsga3 | 31 | 0.0284 | 0.0367 | 0.0234 | 0.0334 | -0.0110 | 0.1891 |
| parego | 31 | 0.0096 | 0.0125 | 0.0088 | 0.0098 | -0.0137 | 0.0408 |
| qnehvi | 31 | 0.0063 | 0.0051 | 0.0056 | 0.0063 | -0.0075 | 0.0151 |
| random_search | 31 | 0.0149 | 0.0279 | 0.0074 | 0.0150 | -0.0337 | 0.1133 |
| reduced_grid | 31 | 0.0305 | 0.0489 | 0.0271 | 0.0620 | -0.0502 | 0.1333 |
| sms_emoa | 31 | 0.0167 | 0.0291 | 0.0092 | 0.0204 | -0.0167 | 0.1106 |

### Erro de crenca sem a instabilidade

| Algoritmo | n | Media | Desvio | Mediana | IIQ | Minimo | Maximo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| im_c_moead | 31 | 0.0060 | 0.0092 | 0.0076 | 0.0127 | -0.0114 | 0.0283 |
| im_c_moead_mixed | 31 | 0.0029 | 0.0078 | 0.0030 | 0.0062 | -0.0161 | 0.0245 |
| im_c_moead_mixed_no_reeval | 31 | 0.0018 | 0.0070 | 0.0027 | 0.0090 | -0.0107 | 0.0182 |
| nsga2 | 31 | 0.0047 | 0.0095 | 0.0055 | 0.0115 | -0.0208 | 0.0251 |
| nsga3 | 31 | 0.0003 | 0.0068 | 0.0012 | 0.0083 | -0.0160 | 0.0123 |
| parego | 31 | 0.0054 | 0.0066 | 0.0066 | 0.0081 | -0.0109 | 0.0138 |
| qnehvi | 31 | 0.0045 | 0.0038 | 0.0044 | 0.0048 | -0.0066 | 0.0111 |
| random_search | 31 | 0.0038 | 0.0103 | 0.0070 | 0.0116 | -0.0258 | 0.0181 |
| reduced_grid | 31 | 0.0052 | 0.0110 | 0.0062 | 0.0178 | -0.0188 | 0.0203 |
| sms_emoa | 31 | 0.0041 | 0.0094 | 0.0055 | 0.0121 | -0.0149 | 0.0213 |

### Orcamento ate 95% do hipervolume da frente verdadeira

Quem nao chegou entra na mediana como mais tarde do que qualquer avaliacao.

| Algoritmo | Chegaram | Mediana |
| --- | --- | --- |
| im_c_moead | 0 de 31 | mais de 50 |
| im_c_moead_mixed | 4 de 31 | mais de 50 |
| im_c_moead_mixed_no_reeval | 11 de 31 | mais de 50 |
| nsga2 | 0 de 31 | mais de 50 |
| nsga3 | 1 de 31 | mais de 50 |
| parego | 11 de 31 | mais de 50 |
| qnehvi | 27 de 31 | 39 |
| random_search | 0 de 31 | mais de 50 |
| reduced_grid | 0 de 31 | mais de 50 |
| sms_emoa | 4 de 31 | mais de 50 |

### Tamanho de efeito A12 de Vargha-Delaney

Valor acima de 0,5 favorece o primeiro algoritmo do par, ja orientado para que maior seja melhor em toda metrica.

| Par | Hipervolume entregue | IGD+ contra a frente verdadeira | IGD+ de quem escolhe pelo anuncio | Taxa de entrega viavel |
| --- | --- | --- | --- | --- |
| im_c_moead vs im_c_moead_mixed | 0.1946 | 0.1707 | 0.1915 | 0.5000 |
| im_c_moead vs im_c_moead_mixed_no_reeval | 0.1228 | 0.1238 | 0.1394 | 0.5000 |
| im_c_moead vs nsga2 | 0.3923 | 0.4256 | 0.4724 | 0.5000 |
| im_c_moead vs nsga3 | 0.3434 | 0.3403 | 0.4308 | 0.5000 |
| im_c_moead vs parego | 0.0458 | 0.0676 | 0.1426 | 0.5000 |
| im_c_moead vs qnehvi | 0.0031 | 0.0031 | 0.0229 | 0.5000 |
| im_c_moead vs random_search | 0.3496 | 0.3257 | 0.3101 | 0.5000 |
| im_c_moead vs reduced_grid | 0.5515 | 0.6400 | 0.4912 | 0.5000 |
| im_c_moead vs sms_emoa | 0.2674 | 0.2508 | 0.3507 | 0.5000 |
| im_c_moead_mixed vs im_c_moead_mixed_no_reeval | 0.3340 | 0.3476 | 0.3663 | 0.5000 |
| im_c_moead_mixed vs nsga2 | 0.7461 | 0.7971 | 0.8054 | 0.5000 |
| im_c_moead_mixed vs nsga3 | 0.7086 | 0.7492 | 0.7565 | 0.5000 |
| im_c_moead_mixed vs parego | 0.2092 | 0.3226 | 0.3892 | 0.5000 |
| im_c_moead_mixed vs qnehvi | 0.0489 | 0.0552 | 0.1342 | 0.5000 |
| im_c_moead_mixed vs random_search | 0.7732 | 0.7877 | 0.7794 | 0.5000 |
| im_c_moead_mixed vs reduced_grid | 0.9272 | 0.9032 | 0.8710 | 0.5000 |
| im_c_moead_mixed vs sms_emoa | 0.5671 | 0.6150 | 0.6868 | 0.5000 |
| im_c_moead_mixed_no_reeval vs nsga2 | 0.8377 | 0.8554 | 0.8408 | 0.5000 |
| im_c_moead_mixed_no_reeval vs nsga3 | 0.8148 | 0.8075 | 0.8117 | 0.5000 |
| im_c_moead_mixed_no_reeval vs parego | 0.3954 | 0.4797 | 0.5016 | 0.5000 |
| im_c_moead_mixed_no_reeval vs qnehvi | 0.1405 | 0.1779 | 0.2414 | 0.5000 |
| im_c_moead_mixed_no_reeval vs random_search | 0.8574 | 0.8481 | 0.8262 | 0.5000 |
| im_c_moead_mixed_no_reeval vs reduced_grid | 0.9521 | 0.9407 | 0.9043 | 0.5000 |
| im_c_moead_mixed_no_reeval vs sms_emoa | 0.7201 | 0.7294 | 0.7732 | 0.5000 |
| nsga2 vs nsga3 | 0.4454 | 0.4017 | 0.4755 | 0.5000 |
| nsga2 vs parego | 0.0645 | 0.0832 | 0.1530 | 0.5000 |
| nsga2 vs qnehvi | 0.0052 | 0.0052 | 0.0219 | 0.5000 |
| nsga2 vs random_search | 0.4568 | 0.3913 | 0.3652 | 0.5000 |
| nsga2 vs reduced_grid | 0.7440 | 0.7201 | 0.5827 | 0.5000 |
| nsga2 vs sms_emoa | 0.3548 | 0.3174 | 0.3673 | 0.5000 |
| nsga3 vs parego | 0.0812 | 0.1322 | 0.1946 | 0.5000 |
| nsga3 vs qnehvi | 0.0073 | 0.0104 | 0.0385 | 0.5000 |
| nsga3 vs random_search | 0.5234 | 0.4901 | 0.4079 | 0.5000 |
| nsga3 vs reduced_grid | 0.8762 | 0.8460 | 0.5765 | 0.5000 |
| nsga3 vs sms_emoa | 0.3933 | 0.3850 | 0.4131 | 0.5000 |
| parego vs qnehvi | 0.1467 | 0.1613 | 0.2456 | 0.5000 |
| parego vs random_search | 0.9719 | 0.9313 | 0.8148 | 0.5000 |
| parego vs reduced_grid | 1.0000 | 1.0000 | 0.9032 | 0.5000 |
| parego vs sms_emoa | 0.8314 | 0.7836 | 0.7565 | 0.5000 |
| qnehvi vs random_search | 0.9990 | 1.0000 | 0.9854 | 0.5000 |
| qnehvi vs reduced_grid | 1.0000 | 1.0000 | 1.0000 | 0.5000 |
| qnehvi vs sms_emoa | 0.9698 | 0.9761 | 0.9355 | 0.5000 |
| random_search vs reduced_grid | 0.8762 | 0.8460 | 0.8096 | 0.5000 |
| random_search vs sms_emoa | 0.3569 | 0.3715 | 0.4641 | 0.5000 |
| reduced_grid vs sms_emoa | 0.1488 | 0.0645 | 0.2945 | 0.5000 |

