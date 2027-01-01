# Resultados da primeira tarefa

Lidos em 01/01/2027, depois de as execuções serem [conferidas e seladas](../evidence/T17h-conferencia-dez.txt)
e de o autor aceitar os critérios. Nenhum método mudou por causa deles.

**É uma tarefa de três.** Os três cenários usam a mesma tabela de medições e não são confirmações
independentes uns dos outros. Nada aqui encerra as hipóteses do estudo.

## O método proposto não é o melhor

Postos médios do hipervolume entregue, 31 sementes, 200 avaliações. Menor é melhor.

| Método | `batch` | `low_budget` | `realtime` |
| --- | --- | --- | --- |
| ParEGO | **2,71** | 4,45 | 4,77 |
| NSGA-III | 3,35 | 4,35 | 4,24 |
| SMS-EMOA | 3,89 | **2,55** | 3,44 |
| Proposto, sem reavaliação | 4,24 | 3,35 | 3,34 |
| **Proposto** | 4,74 | 4,87 | 4,61 |
| qNEHVI | 5,10 | 4,23 | **2,65** |
| NSGA-II | 5,45 | 5,26 | 5,79 |
| IM-C-MOEA/D | 7,61 | 7,00 | 7,42 |
| Busca aleatória | 8,39 | 9,23 | 8,94 |
| Grade reduzida | 9,52 | 9,71 | 9,81 |

O teste de Friedman rejeita nos três cenários (p de Holm < 0,0001). A diferença crítica de Nemenyi é
2,43, e com ela:

- o método proposto supera a busca aleatória e a grade reduzida nos três cenários;
- supera o IM-C-MOEA/D, de onde veio, em `batch` e em `realtime`. Em `low_budget` a diferença é 2,13 e
  não basta;
- não se distingue de nenhum dos outros seis, nem para melhor nem para pior. Isso não prova que sejam
  iguais;
- o primeiro colocado muda a cada cenário.

Há pouco espaço para separar os métodos: 200 avaliações são quase metade das 432 configurações, e nove
dos dez métodos entregam em média mais de 95% do hipervolume possível em todos os cenários.

## Com 50 avaliações, ParEGO e qNEHVI ficam à frente

Este regime descreve e não sustenta conclusão, como diz o protocolo. O qNEHVI entrega de 0,962 a 0,972 do
hipervolume possível, o ParEGO de 0,939 a 0,965 e o método proposto de 0,880 a 0,912. Pelos postos, a
distância para o qNEHVI passa da diferença crítica nos três cenários, e a distância para o ParEGO, em
`batch`. É o regime mais parecido com o uso real, em que cada avaliação custa dinheiro.

## O que cada componente rendeu

Diferença entre o método proposto e a versão sem o componente, com Holm sobre as nove tabelas do desenho.

| Componente | Mede-se por | `batch` | `low_budget` | `realtime` | Situação |
| --- | --- | --- | --- | --- | --- |
| Modelo inverso | entrega, maior é melhor | +0,0104 | +0,0085 | +0,0108 | apoiado nas três tabelas (p de Holm até 0,0016) |
| Instabilidade como objetivo | entrega, maior é melhor | +0,0030 | +0,0040 | +0,0037 | sem resposta (p de Holm a partir de 0,13) |
| Reavaliação | erro de crença, menor é melhor | -0,0000 | -0,0009 | -0,0006 | sem resposta (p de Holm a partir de 0,07) |

Pela regra, as três questões seguem **em aberto** até haver nove tabelas, porque nenhuma foi contrariada.
A reavaliação tem um preço pequeno: cerca de 0,002 de entrega a menos, com o intervalo de 95% abaixo de
zero em `low_budget` e em `realtime`. Até aqui ela custa e ainda não mostrou o que rende.

## De onde vêm os números

| O quê | Onde |
| --- | --- |
| Relatório completo, 200 avaliações | [`hotpotqa-01-200.md`](hotpotqa-01-200.md) |
| Relatório completo, 50 avaliações | [`hotpotqa-01-50.md`](hotpotqa-01-50.md) |
| Ablações | [`hotpotqa-01-ablacoes.md`](hotpotqa-01-ablacoes.md) |
| Conferência que não usa a suíte (pymoo e scipy), 200 avaliações | [programa](../evidence/T17h-resultados.py), [saída](../evidence/T17h-resultados-conferencia.txt) |

A conferência refez médias, postos, Friedman, reavaliação e ablações, e concorda com os relatórios. Os
valores de p por permutação variam na terceira casa, porque o sorteio é outro. Uma segunda
conferência cobre a entrega, os postos e o erro de crença dos dez métodos nos dois orçamentos
([programa](../evidence/T12e-conferencia.py), [saída](../evidence/T12e-conferencia.txt)). Os arquivos das execuções, com 70 MB, ainda não estão no repositório.
