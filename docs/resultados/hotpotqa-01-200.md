# Resultados

Gerado por `python -m mollm_bench.report`. Nenhum numero deste arquivo foi digitado a
mao; para refazer qualquer um deles, rode o comando sobre as mesmas execucoes e releases.

Hipervolumes e erros de crenca sao fracoes do hipervolume da frente verdadeira da tabela:
1 e tudo o que ela permite.

## Teste principal: hipervolume entregue

Friedman em cada tarefa e cenario, com as sementes como blocos. Holm a 5% sobre os nove testes planejados, e os que faltam contam como se nada dissessem. Rejeitar diz que algum metodo difere de outro. So a diferenca critica diz quais.

| Tarefa | Cenario | Blocos | Empatados | Estatistica | p | p de Holm | Decisao |
| --- | --- | --- | --- | --- | --- | --- | --- |
| hotpotqa-distractor-f1 | batch | 31 | 0 | 156.4071 | < 0.0001 | < 0.0001 | rejeita |
| hotpotqa-distractor-f1 | low_budget | 31 | 0 | 174.6880 | < 0.0001 | < 0.0001 | rejeita |
| hotpotqa-distractor-f1 | realtime | 31 | 0 | 183.1585 | < 0.0001 | < 0.0001 | rejeita |

## Hipotese da reavaliacao

A reavaliacao reduz o erro de crenca e nao aumenta a entrega. Diferencas entre o metodo proposto e a versao sem ela, semente a semente: permutacao de sinais, bilateral, e Holm a 5% sobre as nove tabelas do desenho. So o erro de crenca decide.

Em aberto: 3 das nove tabelas do desenho foram julgadas, e nenhuma contraria a hipotese.

| Tarefa | Cenario | Pares | Erro de crenca | p | p de Holm | Hipotese | Entrega (preco) | Intervalo de 95% | Erro de crenca sem a instabilidade | IGD+ de quem escolhe pelo anuncio |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| hotpotqa-distractor-f1 | batch | 31 | -0.0000 | 0.9861 | 1.0000 | sem resposta | -0.0021 | -0.0045 a +0.0002 | +0.0000 | -0.0007 |
| hotpotqa-distractor-f1 | low_budget | 31 | -0.0009 | 0.0077 | 0.0693 | sem resposta | -0.0020 | -0.0037 a -0.0004 | -0.0007 | -0.0041 |
| hotpotqa-distractor-f1 | realtime | 31 | -0.0006 | 0.3092 | 1.0000 | sem resposta | -0.0024 | -0.0048 a -0.0000 | -0.0009 | -0.0039 |

Uma diferenca de entrega que nao se distingue de zero nao prova que a entrega e igual.

## hotpotqa-distractor-f1, batch

Ponto de referencia: 0.9084, 1.1011, 5.2862, 0.0207. Frente verdadeira: 43 pontos. Orcamento: 200 avaliacoes.

### Hipervolume entregue

| Algoritmo | n | Media | Desvio | Mediana | IIQ | Minimo | Maximo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| im_c_moead | 31 | 0.9775 | 0.0111 | 0.9773 | 0.0153 | 0.9502 | 0.9971 |
| im_c_moead_mixed | 31 | 0.9906 | 0.0069 | 0.9891 | 0.0100 | 0.9659 | 0.9991 |
| im_c_moead_mixed_no_reeval | 31 | 0.9927 | 0.0049 | 0.9917 | 0.0087 | 0.9852 | 0.9993 |
| nsga2 | 31 | 0.9868 | 0.0112 | 0.9872 | 0.0121 | 0.9532 | 0.9998 |
| nsga3 | 31 | 0.9941 | 0.0060 | 0.9970 | 0.0101 | 0.9737 | 1.0000 |
| parego | 31 | 0.9974 | 0.0020 | 0.9977 | 0.0016 | 0.9895 | 0.9999 |
| qnehvi | 31 | 0.9880 | 0.0085 | 0.9851 | 0.0155 | 0.9651 | 0.9999 |
| random_search | 31 | 0.9718 | 0.0114 | 0.9712 | 0.0131 | 0.9434 | 0.9931 |
| reduced_grid | 31 | 0.9670 | 0.0007 | 0.9672 | 0.0001 | 0.9645 | 0.9673 |
| sms_emoa | 31 | 0.9922 | 0.0061 | 0.9897 | 0.0108 | 0.9825 | 1.0000 |

Friedman: estatistica 156.4071, 9 grau(s) de liberdade, 31 blocos, 0 com todos empatados; p de Holm < 0.0001.

Postos medios: im_c_moead 7.61, im_c_moead_mixed 4.74, im_c_moead_mixed_no_reeval 4.24, nsga2 5.45, nsga3 3.35, parego 2.71, qnehvi 5.10, random_search 8.39, reduced_grid 9.52, sms_emoa 3.89.

Diferenca critica de Nemenyi a 5%: 2.4332.

### IGD+ contra a frente verdadeira

| Algoritmo | n | Media | Desvio | Mediana | IIQ | Minimo | Maximo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| im_c_moead | 31 | 0.0100 | 0.0057 | 0.0086 | 0.0068 | 0.0028 | 0.0274 |
| im_c_moead_mixed | 31 | 0.0035 | 0.0017 | 0.0030 | 0.0013 | 0.0014 | 0.0109 |
| im_c_moead_mixed_no_reeval | 31 | 0.0032 | 0.0015 | 0.0027 | 0.0009 | 0.0017 | 0.0088 |
| nsga2 | 31 | 0.0048 | 0.0037 | 0.0044 | 0.0032 | 0.0008 | 0.0164 |
| nsga3 | 31 | 0.0027 | 0.0014 | 0.0025 | 0.0018 | 0.0004 | 0.0059 |
| parego | 31 | 0.0020 | 0.0006 | 0.0019 | 0.0009 | 0.0009 | 0.0033 |
| qnehvi | 31 | 0.0043 | 0.0022 | 0.0047 | 0.0033 | 0.0009 | 0.0104 |
| random_search | 31 | 0.0129 | 0.0041 | 0.0120 | 0.0043 | 0.0067 | 0.0226 |
| reduced_grid | 31 | 0.0116 | 0.0003 | 0.0114 | 0.0004 | 0.0114 | 0.0122 |
| sms_emoa | 31 | 0.0029 | 0.0017 | 0.0025 | 0.0025 | 0.0005 | 0.0064 |

Friedman: estatistica 184.5334, 9 grau(s) de liberdade, 31 blocos, 0 com todos empatados; p sem correcao < 0.0001; metrica secundaria, nao sustenta conclusao sozinha.

Postos medios: im_c_moead 8.35, im_c_moead_mixed 4.42, im_c_moead_mixed_no_reeval 4.37, nsga2 5.29, nsga3 3.26, parego 2.42, qnehvi 5.13, random_search 9.06, reduced_grid 9.10, sms_emoa 3.60.

### IGD+ de quem escolhe pelo anuncio

| Algoritmo | n | Media | Desvio | Mediana | IIQ | Minimo | Maximo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| im_c_moead | 31 | 0.0436 | 0.0211 | 0.0423 | 0.0213 | 0.0076 | 0.1000 |
| im_c_moead_mixed | 31 | 0.0223 | 0.0116 | 0.0224 | 0.0159 | 0.0062 | 0.0451 |
| im_c_moead_mixed_no_reeval | 31 | 0.0230 | 0.0135 | 0.0174 | 0.0219 | 0.0061 | 0.0528 |
| nsga2 | 31 | 0.0387 | 0.0197 | 0.0349 | 0.0238 | 0.0063 | 0.0990 |
| nsga3 | 31 | 0.0289 | 0.0173 | 0.0247 | 0.0273 | 0.0043 | 0.0607 |
| parego | 31 | 0.0167 | 0.0145 | 0.0109 | 0.0091 | 0.0053 | 0.0668 |
| qnehvi | 31 | 0.0298 | 0.0164 | 0.0308 | 0.0254 | 0.0066 | 0.0701 |
| random_search | 31 | 0.0408 | 0.0185 | 0.0416 | 0.0215 | 0.0111 | 0.0927 |
| reduced_grid | 31 | 0.0476 | 0.0175 | 0.0505 | 0.0235 | 0.0143 | 0.0975 |
| sms_emoa | 31 | 0.0285 | 0.0152 | 0.0282 | 0.0230 | 0.0071 | 0.0599 |

Friedman: estatistica 110.4568, 9 grau(s) de liberdade, 31 blocos, 0 com todos empatados; p sem correcao < 0.0001; metrica secundaria, nao sustenta conclusao sozinha.

Postos medios: im_c_moead 7.68, im_c_moead_mixed 3.71, im_c_moead_mixed_no_reeval 3.85, nsga2 6.77, nsga3 4.65, parego 2.58, qnehvi 5.16, random_search 7.19, reduced_grid 8.32, sms_emoa 5.08.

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
| im_c_moead | 31 | 0.9833 | 0.0105 | 0.9815 | 0.0138 | 0.9562 | 1.0020 |
| im_c_moead_mixed | 31 | 0.9946 | 0.0072 | 0.9966 | 0.0102 | 0.9724 | 1.0052 |
| im_c_moead_mixed_no_reeval | 31 | 0.9967 | 0.0058 | 0.9980 | 0.0086 | 0.9844 | 1.0056 |
| nsga2 | 31 | 0.9920 | 0.0105 | 0.9918 | 0.0175 | 0.9665 | 1.0053 |
| nsga3 | 31 | 0.9992 | 0.0063 | 1.0003 | 0.0062 | 0.9786 | 1.0067 |
| parego | 31 | 1.0021 | 0.0035 | 1.0029 | 0.0043 | 0.9934 | 1.0069 |
| qnehvi | 31 | 0.9938 | 0.0110 | 0.9949 | 0.0162 | 0.9565 | 1.0067 |
| random_search | 31 | 0.9763 | 0.0123 | 0.9756 | 0.0140 | 0.9453 | 0.9952 |
| reduced_grid | 31 | 0.9726 | 0.0066 | 0.9701 | 0.0092 | 0.9616 | 0.9852 |
| sms_emoa | 31 | 0.9976 | 0.0058 | 0.9974 | 0.0082 | 0.9865 | 1.0070 |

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
| im_c_moead | 31 | 0.0058 | 0.0068 | 0.0046 | 0.0074 | -0.0042 | 0.0252 |
| im_c_moead_mixed | 31 | 0.0040 | 0.0048 | 0.0035 | 0.0058 | -0.0032 | 0.0149 |
| im_c_moead_mixed_no_reeval | 31 | 0.0040 | 0.0046 | 0.0035 | 0.0047 | -0.0047 | 0.0147 |
| nsga2 | 31 | 0.0052 | 0.0051 | 0.0045 | 0.0085 | -0.0044 | 0.0137 |
| nsga3 | 31 | 0.0050 | 0.0042 | 0.0048 | 0.0047 | -0.0039 | 0.0140 |
| parego | 31 | 0.0048 | 0.0028 | 0.0052 | 0.0036 | -0.0023 | 0.0098 |
| qnehvi | 31 | 0.0058 | 0.0065 | 0.0040 | 0.0083 | -0.0086 | 0.0183 |
| random_search | 31 | 0.0046 | 0.0043 | 0.0041 | 0.0045 | -0.0019 | 0.0194 |
| reduced_grid | 31 | 0.0056 | 0.0069 | 0.0036 | 0.0091 | -0.0057 | 0.0197 |
| sms_emoa | 31 | 0.0054 | 0.0048 | 0.0037 | 0.0055 | -0.0035 | 0.0139 |

### Erro de crenca sem a instabilidade

| Algoritmo | n | Media | Desvio | Mediana | IIQ | Minimo | Maximo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| im_c_moead | 31 | 0.0048 | 0.0062 | 0.0040 | 0.0070 | -0.0055 | 0.0222 |
| im_c_moead_mixed | 31 | 0.0049 | 0.0063 | 0.0032 | 0.0104 | -0.0033 | 0.0169 |
| im_c_moead_mixed_no_reeval | 31 | 0.0049 | 0.0057 | 0.0037 | 0.0056 | -0.0051 | 0.0166 |
| nsga2 | 31 | 0.0059 | 0.0061 | 0.0063 | 0.0101 | -0.0049 | 0.0168 |
| nsga3 | 31 | 0.0057 | 0.0051 | 0.0043 | 0.0068 | -0.0034 | 0.0157 |
| parego | 31 | 0.0053 | 0.0031 | 0.0052 | 0.0046 | -0.0021 | 0.0101 |
| qnehvi | 31 | 0.0065 | 0.0094 | 0.0043 | 0.0141 | -0.0178 | 0.0237 |
| random_search | 31 | 0.0046 | 0.0064 | 0.0036 | 0.0071 | -0.0053 | 0.0265 |
| reduced_grid | 31 | 0.0063 | 0.0087 | 0.0023 | 0.0166 | -0.0058 | 0.0184 |
| sms_emoa | 31 | 0.0061 | 0.0065 | 0.0053 | 0.0117 | -0.0036 | 0.0162 |

### Orcamento ate 95% do hipervolume da frente verdadeira

Quem nao chegou entra na mediana como mais tarde do que qualquer avaliacao.

| Algoritmo | Chegaram | Mediana |
| --- | --- | --- |
| im_c_moead | 31 de 31 | 118 |
| im_c_moead_mixed | 31 de 31 | 67 |
| im_c_moead_mixed_no_reeval | 31 de 31 | 64 |
| nsga2 | 31 de 31 | 78 |
| nsga3 | 31 de 31 | 85 |
| parego | 31 de 31 | 37 |
| qnehvi | 31 de 31 | 34 |
| random_search | 30 de 31 | 116 |
| reduced_grid | 31 de 31 | 134 |
| sms_emoa | 31 de 31 | 67 |

### Tamanho de efeito A12 de Vargha-Delaney

Valor acima de 0,5 favorece o primeiro algoritmo do par, ja orientado para que maior seja melhor em toda metrica.

| Par | Hipervolume entregue | IGD+ contra a frente verdadeira | IGD+ de quem escolhe pelo anuncio | Taxa de entrega viavel |
| --- | --- | --- | --- | --- |
| im_c_moead vs im_c_moead_mixed | 0.1478 | 0.0562 | 0.1883 | 0.5000 |
| im_c_moead vs im_c_moead_mixed_no_reeval | 0.0947 | 0.0447 | 0.1998 | 0.5000 |
| im_c_moead vs nsga2 | 0.2456 | 0.1571 | 0.4121 | 0.5000 |
| im_c_moead vs nsga3 | 0.0832 | 0.0291 | 0.2976 | 0.5000 |
| im_c_moead vs parego | 0.0177 | 0.0042 | 0.1426 | 0.5000 |
| im_c_moead vs qnehvi | 0.2352 | 0.1259 | 0.2945 | 0.5000 |
| im_c_moead vs random_search | 0.6452 | 0.7211 | 0.4516 | 0.5000 |
| im_c_moead vs reduced_grid | 0.8783 | 0.7097 | 0.5723 | 0.5000 |
| im_c_moead vs sms_emoa | 0.1186 | 0.0489 | 0.2716 | 0.5000 |
| im_c_moead_mixed vs im_c_moead_mixed_no_reeval | 0.4058 | 0.4194 | 0.4922 | 0.5000 |
| im_c_moead_mixed vs nsga2 | 0.5931 | 0.6119 | 0.7648 | 0.5000 |
| im_c_moead_mixed vs nsga3 | 0.3059 | 0.3611 | 0.5952 | 0.5000 |
| im_c_moead_mixed vs parego | 0.1967 | 0.1394 | 0.3132 | 0.5000 |
| im_c_moead_mixed vs qnehvi | 0.6254 | 0.6400 | 0.6337 | 0.5000 |
| im_c_moead_mixed vs random_search | 0.9303 | 0.9917 | 0.8137 | 0.5000 |
| im_c_moead_mixed vs reduced_grid | 0.9709 | 1.0000 | 0.8814 | 0.5000 |
| im_c_moead_mixed vs sms_emoa | 0.4069 | 0.3829 | 0.6129 | 0.5000 |
| im_c_moead_mixed_no_reeval vs nsga2 | 0.6670 | 0.6472 | 0.7367 | 0.5000 |
| im_c_moead_mixed_no_reeval vs nsga3 | 0.3798 | 0.4089 | 0.5921 | 0.5000 |
| im_c_moead_mixed_no_reeval vs parego | 0.2393 | 0.1894 | 0.3226 | 0.5000 |
| im_c_moead_mixed_no_reeval vs qnehvi | 0.6857 | 0.6701 | 0.6108 | 0.5000 |
| im_c_moead_mixed_no_reeval vs random_search | 0.9698 | 0.9958 | 0.7898 | 0.5000 |
| im_c_moead_mixed_no_reeval vs reduced_grid | 1.0000 | 1.0000 | 0.8647 | 0.5000 |
| im_c_moead_mixed_no_reeval vs sms_emoa | 0.4865 | 0.4292 | 0.6030 | 0.5000 |
| nsga2 vs nsga3 | 0.2747 | 0.3028 | 0.3476 | 0.5000 |
| nsga2 vs parego | 0.1988 | 0.2102 | 0.1655 | 0.5000 |
| nsga2 vs qnehvi | 0.4766 | 0.5182 | 0.3704 | 0.5000 |
| nsga2 vs random_search | 0.8481 | 0.9407 | 0.5234 | 0.5000 |
| nsga2 vs reduced_grid | 0.9355 | 0.9355 | 0.6504 | 0.5000 |
| nsga2 vs sms_emoa | 0.3403 | 0.3309 | 0.3444 | 0.5000 |
| nsga3 vs parego | 0.4006 | 0.3455 | 0.2653 | 0.5000 |
| nsga3 vs qnehvi | 0.7128 | 0.7232 | 0.5161 | 0.5000 |
| nsga3 vs random_search | 0.9698 | 1.0000 | 0.6753 | 0.5000 |
| nsga3 vs reduced_grid | 1.0000 | 1.0000 | 0.7804 | 0.5000 |
| nsga3 vs sms_emoa | 0.5650 | 0.5130 | 0.5120 | 0.5000 |
| parego vs qnehvi | 0.7430 | 0.8096 | 0.7617 | 0.5000 |
| parego vs random_search | 0.9990 | 1.0000 | 0.8803 | 0.5000 |
| parego vs reduced_grid | 1.0000 | 1.0000 | 0.9168 | 0.5000 |
| parego vs sms_emoa | 0.6701 | 0.6368 | 0.7627 | 0.5000 |
| qnehvi vs random_search | 0.8762 | 0.9854 | 0.6701 | 0.5000 |
| qnehvi vs reduced_grid | 0.9698 | 1.0000 | 0.7784 | 0.5000 |
| qnehvi vs sms_emoa | 0.3132 | 0.3163 | 0.4849 | 0.5000 |
| random_search vs reduced_grid | 0.7482 | 0.4683 | 0.6285 | 0.5000 |
| random_search vs sms_emoa | 0.0458 | 0.0000 | 0.3070 | 0.5000 |
| reduced_grid vs sms_emoa | 0.0000 | 0.0000 | 0.2008 | 0.5000 |

## hotpotqa-distractor-f1, low_budget

Ponto de referencia: 0.9071, 0.3687, 5.2302, 0.0207. Frente verdadeira: 42 pontos. Orcamento: 200 avaliacoes.

### Hipervolume entregue

| Algoritmo | n | Media | Desvio | Mediana | IIQ | Minimo | Maximo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| im_c_moead | 31 | 0.9840 | 0.0112 | 0.9890 | 0.0144 | 0.9555 | 0.9980 |
| im_c_moead_mixed | 31 | 0.9945 | 0.0035 | 0.9953 | 0.0046 | 0.9854 | 0.9982 |
| im_c_moead_mixed_no_reeval | 31 | 0.9966 | 0.0031 | 0.9978 | 0.0034 | 0.9853 | 0.9999 |
| nsga2 | 31 | 0.9921 | 0.0075 | 0.9954 | 0.0058 | 0.9669 | 0.9992 |
| nsga3 | 31 | 0.9949 | 0.0047 | 0.9966 | 0.0072 | 0.9827 | 0.9999 |
| parego | 31 | 0.9945 | 0.0043 | 0.9949 | 0.0065 | 0.9852 | 0.9999 |
| qnehvi | 31 | 0.9955 | 0.0035 | 0.9958 | 0.0043 | 0.9890 | 0.9998 |
| random_search | 31 | 0.9602 | 0.0137 | 0.9627 | 0.0160 | 0.9219 | 0.9873 |
| reduced_grid | 31 | 0.9527 | 0.0010 | 0.9531 | 0.0005 | 0.9483 | 0.9533 |
| sms_emoa | 31 | 0.9974 | 0.0025 | 0.9983 | 0.0031 | 0.9891 | 1.0000 |

Friedman: estatistica 174.6880, 9 grau(s) de liberdade, 31 blocos, 0 com todos empatados; p de Holm < 0.0001.

Postos medios: im_c_moead 7.00, im_c_moead_mixed 4.87, im_c_moead_mixed_no_reeval 3.35, nsga2 5.26, nsga3 4.35, parego 4.45, qnehvi 4.23, random_search 9.23, reduced_grid 9.71, sms_emoa 2.55.

Diferenca critica de Nemenyi a 5%: 2.4332.

### IGD+ contra a frente verdadeira

| Algoritmo | n | Media | Desvio | Mediana | IIQ | Minimo | Maximo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| im_c_moead | 31 | 0.0100 | 0.0044 | 0.0088 | 0.0058 | 0.0035 | 0.0205 |
| im_c_moead_mixed | 31 | 0.0051 | 0.0019 | 0.0047 | 0.0023 | 0.0024 | 0.0109 |
| im_c_moead_mixed_no_reeval | 31 | 0.0040 | 0.0018 | 0.0036 | 0.0019 | 0.0010 | 0.0099 |
| nsga2 | 31 | 0.0063 | 0.0036 | 0.0056 | 0.0032 | 0.0027 | 0.0183 |
| nsga3 | 31 | 0.0045 | 0.0020 | 0.0046 | 0.0030 | 0.0009 | 0.0077 |
| parego | 31 | 0.0039 | 0.0015 | 0.0037 | 0.0013 | 0.0013 | 0.0075 |
| qnehvi | 31 | 0.0049 | 0.0021 | 0.0046 | 0.0033 | 0.0013 | 0.0091 |
| random_search | 31 | 0.0195 | 0.0053 | 0.0191 | 0.0042 | 0.0098 | 0.0318 |
| reduced_grid | 31 | 0.0188 | 0.0004 | 0.0187 | 0.0004 | 0.0185 | 0.0201 |
| sms_emoa | 31 | 0.0033 | 0.0016 | 0.0031 | 0.0020 | 0.0006 | 0.0077 |

Friedman: estatistica 186.7122, 9 grau(s) de liberdade, 31 blocos, 0 com todos empatados; p sem correcao < 0.0001; metrica secundaria, nao sustenta conclusao sozinha.

Postos medios: im_c_moead 7.45, im_c_moead_mixed 4.97, im_c_moead_mixed_no_reeval 3.45, nsga2 5.42, nsga3 4.18, parego 3.61, qnehvi 4.71, random_search 9.45, reduced_grid 9.42, sms_emoa 2.34.

### IGD+ de quem escolhe pelo anuncio

| Algoritmo | n | Media | Desvio | Mediana | IIQ | Minimo | Maximo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| im_c_moead | 31 | 0.0475 | 0.0222 | 0.0494 | 0.0381 | 0.0149 | 0.0963 |
| im_c_moead_mixed | 31 | 0.0267 | 0.0169 | 0.0237 | 0.0239 | 0.0082 | 0.0723 |
| im_c_moead_mixed_no_reeval | 31 | 0.0308 | 0.0170 | 0.0256 | 0.0256 | 0.0088 | 0.0701 |
| nsga2 | 31 | 0.0398 | 0.0203 | 0.0393 | 0.0315 | 0.0088 | 0.0859 |
| nsga3 | 31 | 0.0371 | 0.0179 | 0.0339 | 0.0254 | 0.0082 | 0.0786 |
| parego | 31 | 0.0203 | 0.0219 | 0.0167 | 0.0131 | 0.0063 | 0.1321 |
| qnehvi | 31 | 0.0337 | 0.0186 | 0.0354 | 0.0293 | 0.0071 | 0.0779 |
| random_search | 31 | 0.0518 | 0.0222 | 0.0489 | 0.0222 | 0.0226 | 0.1217 |
| reduced_grid | 31 | 0.0588 | 0.0226 | 0.0616 | 0.0382 | 0.0217 | 0.1059 |
| sms_emoa | 31 | 0.0343 | 0.0174 | 0.0333 | 0.0276 | 0.0071 | 0.0748 |

Friedman: estatistica 125.4542, 9 grau(s) de liberdade, 31 blocos, 0 com todos empatados; p sem correcao < 0.0001; metrica secundaria, nao sustenta conclusao sozinha.

Postos medios: im_c_moead 7.19, im_c_moead_mixed 3.52, im_c_moead_mixed_no_reeval 4.10, nsga2 6.39, nsga3 5.79, parego 2.29, qnehvi 4.77, random_search 7.74, reduced_grid 8.74, sms_emoa 4.47.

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
| im_c_moead | 31 | 0.9901 | 0.0113 | 0.9941 | 0.0146 | 0.9604 | 1.0053 |
| im_c_moead_mixed | 31 | 0.9980 | 0.0057 | 0.9975 | 0.0080 | 0.9859 | 1.0092 |
| im_c_moead_mixed_no_reeval | 31 | 1.0009 | 0.0043 | 1.0008 | 0.0062 | 0.9923 | 1.0096 |
| nsga2 | 31 | 0.9972 | 0.0078 | 0.9986 | 0.0105 | 0.9749 | 1.0078 |
| nsga3 | 31 | 0.9994 | 0.0046 | 1.0001 | 0.0055 | 0.9898 | 1.0102 |
| parego | 31 | 0.9993 | 0.0054 | 0.9995 | 0.0063 | 0.9893 | 1.0118 |
| qnehvi | 31 | 0.9998 | 0.0061 | 0.9995 | 0.0085 | 0.9844 | 1.0106 |
| random_search | 31 | 0.9676 | 0.0128 | 0.9675 | 0.0139 | 0.9251 | 0.9877 |
| reduced_grid | 31 | 0.9598 | 0.0060 | 0.9579 | 0.0083 | 0.9486 | 0.9705 |
| sms_emoa | 31 | 1.0017 | 0.0042 | 1.0008 | 0.0058 | 0.9941 | 1.0099 |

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
| im_c_moead | 31 | 0.0061 | 0.0054 | 0.0050 | 0.0084 | -0.0012 | 0.0170 |
| im_c_moead_mixed | 31 | 0.0035 | 0.0045 | 0.0038 | 0.0070 | -0.0038 | 0.0133 |
| im_c_moead_mixed_no_reeval | 31 | 0.0043 | 0.0043 | 0.0043 | 0.0054 | -0.0027 | 0.0137 |
| nsga2 | 31 | 0.0051 | 0.0043 | 0.0047 | 0.0054 | -0.0037 | 0.0143 |
| nsga3 | 31 | 0.0045 | 0.0043 | 0.0038 | 0.0055 | -0.0022 | 0.0124 |
| parego | 31 | 0.0047 | 0.0044 | 0.0046 | 0.0050 | -0.0022 | 0.0161 |
| qnehvi | 31 | 0.0043 | 0.0048 | 0.0045 | 0.0051 | -0.0046 | 0.0149 |
| random_search | 31 | 0.0074 | 0.0063 | 0.0059 | 0.0105 | -0.0013 | 0.0210 |
| reduced_grid | 31 | 0.0071 | 0.0062 | 0.0072 | 0.0087 | -0.0046 | 0.0188 |
| sms_emoa | 31 | 0.0043 | 0.0042 | 0.0043 | 0.0055 | -0.0029 | 0.0124 |

### Erro de crenca sem a instabilidade

| Algoritmo | n | Media | Desvio | Mediana | IIQ | Minimo | Maximo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| im_c_moead | 31 | 0.0051 | 0.0068 | 0.0045 | 0.0098 | -0.0084 | 0.0201 |
| im_c_moead_mixed | 31 | 0.0041 | 0.0047 | 0.0028 | 0.0073 | -0.0045 | 0.0139 |
| im_c_moead_mixed_no_reeval | 31 | 0.0048 | 0.0053 | 0.0035 | 0.0097 | -0.0045 | 0.0151 |
| nsga2 | 31 | 0.0049 | 0.0057 | 0.0042 | 0.0083 | -0.0073 | 0.0162 |
| nsga3 | 31 | 0.0050 | 0.0050 | 0.0041 | 0.0064 | -0.0032 | 0.0158 |
| parego | 31 | 0.0049 | 0.0047 | 0.0038 | 0.0071 | -0.0031 | 0.0143 |
| qnehvi | 31 | 0.0046 | 0.0061 | 0.0036 | 0.0079 | -0.0090 | 0.0178 |
| random_search | 31 | 0.0045 | 0.0064 | 0.0030 | 0.0077 | -0.0061 | 0.0183 |
| reduced_grid | 31 | 0.0078 | 0.0060 | 0.0077 | 0.0090 | -0.0035 | 0.0183 |
| sms_emoa | 31 | 0.0052 | 0.0053 | 0.0047 | 0.0083 | -0.0051 | 0.0158 |

### Orcamento ate 95% do hipervolume da frente verdadeira

Quem nao chegou entra na mediana como mais tarde do que qualquer avaliacao.

| Algoritmo | Chegaram | Mediana |
| --- | --- | --- |
| im_c_moead | 31 de 31 | 121 |
| im_c_moead_mixed | 31 de 31 | 60 |
| im_c_moead_mixed_no_reeval | 31 de 31 | 62 |
| nsga2 | 31 de 31 | 102 |
| nsga3 | 31 de 31 | 97 |
| parego | 31 de 31 | 49 |
| qnehvi | 31 de 31 | 41 |
| random_search | 24 de 31 | 159 |
| reduced_grid | 30 de 31 | 191 |
| sms_emoa | 31 de 31 | 83 |

### Tamanho de efeito A12 de Vargha-Delaney

Valor acima de 0,5 favorece o primeiro algoritmo do par, ja orientado para que maior seja melhor em toda metrica.

| Par | Hipervolume entregue | IGD+ contra a frente verdadeira | IGD+ de quem escolhe pelo anuncio | Taxa de entrega viavel |
| --- | --- | --- | --- | --- |
| im_c_moead vs im_c_moead_mixed | 0.1540 | 0.1228 | 0.2175 | 0.5000 |
| im_c_moead vs im_c_moead_mixed_no_reeval | 0.0718 | 0.0552 | 0.2726 | 0.5000 |
| im_c_moead vs nsga2 | 0.2425 | 0.2092 | 0.3985 | 0.5000 |
| im_c_moead vs nsga3 | 0.1644 | 0.1009 | 0.3642 | 0.5000 |
| im_c_moead vs parego | 0.1769 | 0.0572 | 0.1165 | 0.5000 |
| im_c_moead vs qnehvi | 0.1311 | 0.1259 | 0.3215 | 0.5000 |
| im_c_moead vs random_search | 0.9147 | 0.9209 | 0.5380 | 0.5000 |
| im_c_moead vs reduced_grid | 1.0000 | 0.9469 | 0.6410 | 0.5000 |
| im_c_moead vs sms_emoa | 0.0458 | 0.0385 | 0.3288 | 0.5000 |
| im_c_moead_mixed vs im_c_moead_mixed_no_reeval | 0.3049 | 0.2934 | 0.5817 | 0.5000 |
| im_c_moead_mixed vs nsga2 | 0.5775 | 0.5858 | 0.7066 | 0.5000 |
| im_c_moead_mixed vs nsga3 | 0.4225 | 0.4298 | 0.6795 | 0.5000 |
| im_c_moead_mixed vs parego | 0.4984 | 0.2862 | 0.3309 | 0.5000 |
| im_c_moead_mixed vs qnehvi | 0.4121 | 0.4953 | 0.6098 | 0.5000 |
| im_c_moead_mixed vs random_search | 0.9979 | 0.9979 | 0.8325 | 0.5000 |
| im_c_moead_mixed vs reduced_grid | 1.0000 | 1.0000 | 0.8720 | 0.5000 |
| im_c_moead_mixed vs sms_emoa | 0.2112 | 0.2029 | 0.6420 | 0.5000 |
| im_c_moead_mixed_no_reeval vs nsga2 | 0.7503 | 0.7513 | 0.6316 | 0.5000 |
| im_c_moead_mixed_no_reeval vs nsga3 | 0.5838 | 0.5817 | 0.6056 | 0.5000 |
| im_c_moead_mixed_no_reeval vs parego | 0.6431 | 0.5068 | 0.2539 | 0.5000 |
| im_c_moead_mixed_no_reeval vs qnehvi | 0.5994 | 0.6483 | 0.5359 | 0.5000 |
| im_c_moead_mixed_no_reeval vs random_search | 0.9990 | 0.9990 | 0.7898 | 0.5000 |
| im_c_moead_mixed_no_reeval vs reduced_grid | 1.0000 | 1.0000 | 0.8335 | 0.5000 |
| im_c_moead_mixed_no_reeval vs sms_emoa | 0.3975 | 0.3798 | 0.5588 | 0.5000 |
| nsga2 vs nsga3 | 0.3611 | 0.3455 | 0.4683 | 0.5000 |
| nsga2 vs parego | 0.4194 | 0.2487 | 0.1675 | 0.5000 |
| nsga2 vs qnehvi | 0.3569 | 0.4121 | 0.4194 | 0.5000 |
| nsga2 vs random_search | 0.9792 | 0.9761 | 0.6618 | 0.5000 |
| nsga2 vs reduced_grid | 1.0000 | 1.0000 | 0.7305 | 0.5000 |
| nsga2 vs sms_emoa | 0.1811 | 0.1727 | 0.4225 | 0.5000 |
| nsga3 vs parego | 0.5432 | 0.4162 | 0.1686 | 0.5000 |
| nsga3 vs qnehvi | 0.5026 | 0.5588 | 0.4506 | 0.5000 |
| nsga3 vs random_search | 0.9969 | 1.0000 | 0.6972 | 0.5000 |
| nsga3 vs reduced_grid | 1.0000 | 1.0000 | 0.7711 | 0.5000 |
| nsga3 vs sms_emoa | 0.3455 | 0.3189 | 0.4542 | 0.5000 |
| parego vs qnehvi | 0.4298 | 0.6576 | 0.7482 | 0.5000 |
| parego vs random_search | 0.9979 | 1.0000 | 0.9448 | 0.5000 |
| parego vs reduced_grid | 1.0000 | 1.0000 | 0.9407 | 0.5000 |
| parego vs sms_emoa | 0.2986 | 0.3850 | 0.7825 | 0.5000 |
| qnehvi vs random_search | 1.0000 | 1.0000 | 0.7419 | 0.5000 |
| qnehvi vs reduced_grid | 1.0000 | 1.0000 | 0.7950 | 0.5000 |
| qnehvi vs sms_emoa | 0.3424 | 0.2664 | 0.5120 | 0.5000 |
| random_search vs reduced_grid | 0.7232 | 0.4579 | 0.6004 | 0.5000 |
| random_search vs sms_emoa | 0.0000 | 0.0000 | 0.2601 | 0.5000 |
| reduced_grid vs sms_emoa | 0.0000 | 0.0000 | 0.2029 | 0.5000 |

## hotpotqa-distractor-f1, realtime

Ponto de referencia: 0.9050, 0.3523, 2.0864, 0.0207. Frente verdadeira: 36 pontos. Orcamento: 200 avaliacoes.

### Hipervolume entregue

| Algoritmo | n | Media | Desvio | Mediana | IIQ | Minimo | Maximo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| im_c_moead | 31 | 0.9791 | 0.0163 | 0.9871 | 0.0224 | 0.9426 | 0.9996 |
| im_c_moead_mixed | 31 | 0.9950 | 0.0051 | 0.9945 | 0.0063 | 0.9790 | 1.0000 |
| im_c_moead_mixed_no_reeval | 31 | 0.9974 | 0.0037 | 0.9991 | 0.0030 | 0.9827 | 1.0000 |
| nsga2 | 31 | 0.9913 | 0.0075 | 0.9938 | 0.0091 | 0.9743 | 0.9999 |
| nsga3 | 31 | 0.9955 | 0.0057 | 0.9987 | 0.0061 | 0.9818 | 1.0000 |
| parego | 31 | 0.9944 | 0.0046 | 0.9944 | 0.0077 | 0.9839 | 0.9999 |
| qnehvi | 31 | 0.9990 | 0.0009 | 0.9988 | 0.0019 | 0.9974 | 1.0000 |
| random_search | 31 | 0.9513 | 0.0202 | 0.9529 | 0.0197 | 0.8847 | 0.9857 |
| reduced_grid | 31 | 0.9373 | 0.0007 | 0.9375 | 0.0007 | 0.9341 | 0.9379 |
| sms_emoa | 31 | 0.9963 | 0.0091 | 0.9994 | 0.0052 | 0.9489 | 1.0000 |

Friedman: estatistica 183.1585, 9 grau(s) de liberdade, 31 blocos, 0 com todos empatados; p de Holm < 0.0001.

Postos medios: im_c_moead 7.42, im_c_moead_mixed 4.61, im_c_moead_mixed_no_reeval 3.34, nsga2 5.79, nsga3 4.24, parego 4.77, qnehvi 2.65, random_search 8.94, reduced_grid 9.81, sms_emoa 3.44.

Diferenca critica de Nemenyi a 5%: 2.4332.

### IGD+ contra a frente verdadeira

| Algoritmo | n | Media | Desvio | Mediana | IIQ | Minimo | Maximo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| im_c_moead | 31 | 0.0134 | 0.0087 | 0.0102 | 0.0098 | 0.0044 | 0.0416 |
| im_c_moead_mixed | 31 | 0.0054 | 0.0026 | 0.0057 | 0.0043 | 0.0007 | 0.0106 |
| im_c_moead_mixed_no_reeval | 31 | 0.0044 | 0.0020 | 0.0043 | 0.0011 | 0.0006 | 0.0102 |
| nsga2 | 31 | 0.0065 | 0.0028 | 0.0064 | 0.0032 | 0.0018 | 0.0126 |
| nsga3 | 31 | 0.0047 | 0.0032 | 0.0038 | 0.0046 | 0.0001 | 0.0123 |
| parego | 31 | 0.0050 | 0.0021 | 0.0048 | 0.0021 | 0.0014 | 0.0093 |
| qnehvi | 31 | 0.0031 | 0.0017 | 0.0031 | 0.0026 | 0.0001 | 0.0067 |
| random_search | 31 | 0.0236 | 0.0073 | 0.0238 | 0.0077 | 0.0104 | 0.0462 |
| reduced_grid | 31 | 0.0246 | 0.0004 | 0.0246 | 0.0001 | 0.0239 | 0.0253 |
| sms_emoa | 31 | 0.0044 | 0.0030 | 0.0040 | 0.0036 | 0.0006 | 0.0150 |

Friedman: estatistica 181.2278, 9 grau(s) de liberdade, 31 blocos, 0 com todos empatados; p sem correcao < 0.0001; metrica secundaria, nao sustenta conclusao sozinha.

Postos medios: im_c_moead 7.68, im_c_moead_mixed 4.74, im_c_moead_mixed_no_reeval 3.53, nsga2 5.60, nsga3 4.02, parego 4.45, qnehvi 2.65, random_search 9.23, reduced_grid 9.45, sms_emoa 3.66.

### IGD+ de quem escolhe pelo anuncio

| Algoritmo | n | Media | Desvio | Mediana | IIQ | Minimo | Maximo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| im_c_moead | 31 | 0.0515 | 0.0258 | 0.0434 | 0.0230 | 0.0125 | 0.1517 |
| im_c_moead_mixed | 31 | 0.0267 | 0.0136 | 0.0233 | 0.0175 | 0.0076 | 0.0634 |
| im_c_moead_mixed_no_reeval | 31 | 0.0306 | 0.0155 | 0.0292 | 0.0203 | 0.0098 | 0.0742 |
| nsga2 | 31 | 0.0407 | 0.0165 | 0.0397 | 0.0195 | 0.0133 | 0.0777 |
| nsga3 | 31 | 0.0379 | 0.0163 | 0.0370 | 0.0221 | 0.0090 | 0.0677 |
| parego | 31 | 0.0228 | 0.0130 | 0.0175 | 0.0175 | 0.0095 | 0.0628 |
| qnehvi | 31 | 0.0344 | 0.0173 | 0.0318 | 0.0209 | 0.0090 | 0.0747 |
| random_search | 31 | 0.0583 | 0.0209 | 0.0562 | 0.0242 | 0.0292 | 0.1083 |
| reduced_grid | 31 | 0.0637 | 0.0192 | 0.0595 | 0.0285 | 0.0288 | 0.1215 |
| sms_emoa | 31 | 0.0367 | 0.0163 | 0.0366 | 0.0192 | 0.0103 | 0.0661 |

Friedman: estatistica 156.8920, 9 grau(s) de liberdade, 31 blocos, 0 com todos empatados; p sem correcao < 0.0001; metrica secundaria, nao sustenta conclusao sozinha.

Postos medios: im_c_moead 7.81, im_c_moead_mixed 3.23, im_c_moead_mixed_no_reeval 4.05, nsga2 6.60, nsga3 5.13, parego 2.39, qnehvi 3.87, random_search 8.00, reduced_grid 9.13, sms_emoa 4.81.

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
| im_c_moead | 31 | 0.9866 | 0.0132 | 0.9864 | 0.0177 | 0.9577 | 1.0040 |
| im_c_moead_mixed | 31 | 0.9995 | 0.0059 | 1.0001 | 0.0069 | 0.9820 | 1.0094 |
| im_c_moead_mixed_no_reeval | 31 | 1.0025 | 0.0052 | 1.0034 | 0.0069 | 0.9878 | 1.0096 |
| nsga2 | 31 | 0.9976 | 0.0076 | 0.9996 | 0.0095 | 0.9797 | 1.0100 |
| nsga3 | 31 | 1.0018 | 0.0062 | 1.0018 | 0.0066 | 0.9836 | 1.0095 |
| parego | 31 | 1.0005 | 0.0060 | 1.0022 | 0.0075 | 0.9862 | 1.0097 |
| qnehvi | 31 | 1.0051 | 0.0031 | 1.0053 | 0.0042 | 0.9959 | 1.0106 |
| random_search | 31 | 0.9603 | 0.0215 | 0.9631 | 0.0209 | 0.8812 | 0.9915 |
| reduced_grid | 31 | 0.9468 | 0.0062 | 0.9478 | 0.0060 | 0.9263 | 0.9550 |
| sms_emoa | 31 | 1.0028 | 0.0069 | 1.0054 | 0.0061 | 0.9730 | 1.0097 |

### Parcela de falsos viaveis

| Algoritmo | n | Media | Desvio | Mediana | IIQ | Minimo | Maximo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| im_c_moead | 31 | 0.0039 | 0.0105 | 0.0000 | 0.0000 | 0.0000 | 0.0345 |
| im_c_moead_mixed | 31 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| im_c_moead_mixed_no_reeval | 31 | 0.0012 | 0.0064 | 0.0000 | 0.0000 | 0.0000 | 0.0357 |
| nsga2 | 31 | 0.0038 | 0.0100 | 0.0000 | 0.0000 | 0.0000 | 0.0303 |
| nsga3 | 31 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| parego | 31 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| qnehvi | 31 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| random_search | 31 | 0.0102 | 0.0196 | 0.0000 | 0.0132 | 0.0000 | 0.0800 |
| reduced_grid | 31 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| sms_emoa | 31 | 0.0008 | 0.0045 | 0.0000 | 0.0000 | 0.0000 | 0.0250 |

### Erro de crenca

| Algoritmo | n | Media | Desvio | Mediana | IIQ | Minimo | Maximo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| im_c_moead | 31 | 0.0075 | 0.0061 | 0.0056 | 0.0063 | -0.0036 | 0.0234 |
| im_c_moead_mixed | 31 | 0.0045 | 0.0033 | 0.0043 | 0.0046 | -0.0012 | 0.0129 |
| im_c_moead_mixed_no_reeval | 31 | 0.0051 | 0.0035 | 0.0053 | 0.0050 | -0.0035 | 0.0102 |
| nsga2 | 31 | 0.0063 | 0.0041 | 0.0069 | 0.0034 | -0.0039 | 0.0174 |
| nsga3 | 31 | 0.0063 | 0.0035 | 0.0067 | 0.0037 | -0.0035 | 0.0147 |
| parego | 31 | 0.0061 | 0.0041 | 0.0063 | 0.0050 | -0.0019 | 0.0165 |
| qnehvi | 31 | 0.0062 | 0.0030 | 0.0066 | 0.0048 | -0.0026 | 0.0108 |
| random_search | 31 | 0.0090 | 0.0065 | 0.0092 | 0.0078 | -0.0036 | 0.0217 |
| reduced_grid | 31 | 0.0095 | 0.0063 | 0.0102 | 0.0066 | -0.0114 | 0.0183 |
| sms_emoa | 31 | 0.0065 | 0.0046 | 0.0064 | 0.0036 | -0.0035 | 0.0241 |

### Erro de crenca sem a instabilidade

| Algoritmo | n | Media | Desvio | Mediana | IIQ | Minimo | Maximo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| im_c_moead | 31 | 0.0060 | 0.0048 | 0.0049 | 0.0054 | -0.0013 | 0.0215 |
| im_c_moead_mixed | 31 | 0.0048 | 0.0034 | 0.0043 | 0.0036 | -0.0012 | 0.0115 |
| im_c_moead_mixed_no_reeval | 31 | 0.0058 | 0.0033 | 0.0064 | 0.0036 | -0.0009 | 0.0132 |
| nsga2 | 31 | 0.0063 | 0.0044 | 0.0057 | 0.0046 | -0.0031 | 0.0160 |
| nsga3 | 31 | 0.0060 | 0.0038 | 0.0060 | 0.0039 | -0.0019 | 0.0147 |
| parego | 31 | 0.0061 | 0.0035 | 0.0062 | 0.0051 | 0.0001 | 0.0123 |
| qnehvi | 31 | 0.0069 | 0.0030 | 0.0068 | 0.0038 | 0.0016 | 0.0138 |
| random_search | 31 | 0.0064 | 0.0063 | 0.0059 | 0.0068 | -0.0043 | 0.0214 |
| reduced_grid | 31 | 0.0095 | 0.0044 | 0.0103 | 0.0056 | 0.0005 | 0.0161 |
| sms_emoa | 31 | 0.0065 | 0.0048 | 0.0064 | 0.0041 | -0.0074 | 0.0200 |

### Orcamento ate 95% do hipervolume da frente verdadeira

Quem nao chegou entra na mediana como mais tarde do que qualquer avaliacao.

| Algoritmo | Chegaram | Mediana |
| --- | --- | --- |
| im_c_moead | 29 de 31 | 119 |
| im_c_moead_mixed | 31 de 31 | 70 |
| im_c_moead_mixed_no_reeval | 31 de 31 | 57 |
| nsga2 | 31 de 31 | 108 |
| nsga3 | 31 de 31 | 85 |
| parego | 31 de 31 | 56 |
| qnehvi | 31 de 31 | 39 |
| random_search | 20 de 31 | 184 |
| reduced_grid | 0 de 31 | mais de 200 |
| sms_emoa | 30 de 31 | 77 |

### Tamanho de efeito A12 de Vargha-Delaney

Valor acima de 0,5 favorece o primeiro algoritmo do par, ja orientado para que maior seja melhor em toda metrica.

| Par | Hipervolume entregue | IGD+ contra a frente verdadeira | IGD+ de quem escolhe pelo anuncio | Taxa de entrega viavel |
| --- | --- | --- | --- | --- |
| im_c_moead vs im_c_moead_mixed | 0.1342 | 0.1353 | 0.1457 | 0.5000 |
| im_c_moead vs im_c_moead_mixed_no_reeval | 0.0666 | 0.0604 | 0.2133 | 0.5000 |
| im_c_moead vs nsga2 | 0.2310 | 0.2029 | 0.3725 | 0.5000 |
| im_c_moead vs nsga3 | 0.1176 | 0.1217 | 0.3392 | 0.5000 |
| im_c_moead vs parego | 0.1561 | 0.1072 | 0.1145 | 0.5000 |
| im_c_moead vs qnehvi | 0.0187 | 0.0187 | 0.2716 | 0.5000 |
| im_c_moead vs random_search | 0.8668 | 0.8460 | 0.6254 | 0.5000 |
| im_c_moead vs reduced_grid | 1.0000 | 0.9032 | 0.7107 | 0.5000 |
| im_c_moead vs sms_emoa | 0.0645 | 0.0884 | 0.3267 | 0.5000 |
| im_c_moead_mixed vs im_c_moead_mixed_no_reeval | 0.3538 | 0.3767 | 0.5806 | 0.5000 |
| im_c_moead_mixed vs nsga2 | 0.6483 | 0.6025 | 0.7575 | 0.5000 |
| im_c_moead_mixed vs nsga3 | 0.4048 | 0.4027 | 0.7097 | 0.5000 |
| im_c_moead_mixed vs parego | 0.5369 | 0.4516 | 0.3985 | 0.5000 |
| im_c_moead_mixed vs qnehvi | 0.2456 | 0.2414 | 0.6400 | 0.5000 |
| im_c_moead_mixed vs random_search | 0.9958 | 0.9990 | 0.9136 | 0.5000 |
| im_c_moead_mixed vs reduced_grid | 1.0000 | 1.0000 | 0.9501 | 0.5000 |
| im_c_moead_mixed vs sms_emoa | 0.3039 | 0.3684 | 0.6826 | 0.5000 |
| im_c_moead_mixed_no_reeval vs nsga2 | 0.7971 | 0.7347 | 0.6769 | 0.5000 |
| im_c_moead_mixed_no_reeval vs nsga3 | 0.5172 | 0.4849 | 0.6358 | 0.5000 |
| im_c_moead_mixed_no_reeval vs parego | 0.6805 | 0.6285 | 0.3392 | 0.5000 |
| im_c_moead_mixed_no_reeval vs qnehvi | 0.3928 | 0.3231 | 0.5656 | 0.5000 |
| im_c_moead_mixed_no_reeval vs random_search | 0.9979 | 1.0000 | 0.8730 | 0.5000 |
| im_c_moead_mixed_no_reeval vs reduced_grid | 1.0000 | 1.0000 | 0.9230 | 0.5000 |
| im_c_moead_mixed_no_reeval vs sms_emoa | 0.4412 | 0.4766 | 0.6082 | 0.5000 |
| nsga2 vs nsga3 | 0.2986 | 0.3174 | 0.4558 | 0.5000 |
| nsga2 vs parego | 0.3902 | 0.3455 | 0.1759 | 0.5000 |
| nsga2 vs qnehvi | 0.0968 | 0.1426 | 0.3902 | 0.5000 |
| nsga2 vs random_search | 0.9854 | 0.9958 | 0.7347 | 0.5000 |
| nsga2 vs reduced_grid | 1.0000 | 1.0000 | 0.8262 | 0.5000 |
| nsga2 vs sms_emoa | 0.1909 | 0.2794 | 0.4381 | 0.5000 |
| nsga3 vs parego | 0.5994 | 0.5630 | 0.2258 | 0.5000 |
| nsga3 vs qnehvi | 0.3434 | 0.3632 | 0.4246 | 0.5000 |
| nsga3 vs random_search | 0.9927 | 0.9969 | 0.7732 | 0.5000 |
| nsga3 vs reduced_grid | 1.0000 | 1.0000 | 0.8502 | 0.5000 |
| nsga3 vs sms_emoa | 0.4251 | 0.4781 | 0.4807 | 0.5000 |
| parego vs qnehvi | 0.1915 | 0.2206 | 0.7164 | 0.5000 |
| parego vs random_search | 0.9979 | 1.0000 | 0.9417 | 0.5000 |
| parego vs reduced_grid | 1.0000 | 1.0000 | 0.9657 | 0.5000 |
| parego vs sms_emoa | 0.2997 | 0.3944 | 0.7487 | 0.5000 |
| qnehvi vs random_search | 1.0000 | 1.0000 | 0.8231 | 0.5000 |
| qnehvi vs reduced_grid | 1.0000 | 1.0000 | 0.8835 | 0.5000 |
| qnehvi vs sms_emoa | 0.5989 | 0.6290 | 0.5536 | 0.5000 |
| random_search vs reduced_grid | 0.8096 | 0.5453 | 0.5911 | 0.5000 |
| random_search vs sms_emoa | 0.0208 | 0.0021 | 0.2102 | 0.5000 |
| reduced_grid vs sms_emoa | 0.0000 | 0.0000 | 0.1384 | 0.5000 |

