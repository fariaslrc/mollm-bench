# ADR 0010: métricas do estudo

- **Data:** 20/12/2026
- **Status:** aceita. Implementada em `src/mollm_bench/metrics.py`. Qual frente é ranqueada está na
  [ADR 0037](0037-vale-a-frente-anunciada.md). A [ADR 0043](0043-analise-por-tarefa-e-cenario.md) fixa a regra do
  ponto de referência, a escala do IGD+ e o que conta no orçamento até o alvo.

## Contexto

O protocolo em `docs/protocolo.md` compara dez algoritmos em três perguntas de pesquisa. Sem uma
definição única e verificável de cada métrica, duas execuções honestas podem discordar por motivo
de convenção, e a comparação perde valor. Três pontos exigem decisão explícita.

1. **Hipervolume depende do ponto de referência.** Mudar a referência muda todos os números e a
   ordem entre algoritmos. Ela não pode ser derivada da frente que está sendo medida.
2. **IGD e IGD+ discordam onde a frente é melhor que o conjunto de referência.** IGD penaliza um
   ponto por ser bom demais; IGD+ não.
3. **A suíte tem uma verdade de referência que a busca não vê** (ADR 0001). Isso permite uma
   métrica que nenhum benchmark ao vivo oferece: a diferença entre o que o algoritmo acredita ter
   encontrado e o que de fato encontrou.

## Decisão

1. **A referência do hipervolume é escolhida uma vez e escrita no release**, não calculada a
   partir da frente medida. `nadir` existe para ajudar a escolhê-la na preparação do release, e
   nunca é chamada dentro de `hypervolume`.
2. **Um ponto que não é melhor que a referência em todos os objetivos contribui zero**, e é
   descartado antes do cálculo. A comparação é estrita: empatar com a referência não conta.
3. **O hipervolume é calculado por fatiamento recursivo (HSO)**, exato em qualquer número de
   objetivos, sem amostragem. Para os tamanhos deste estudo (frentes de dezenas de pontos, quatro
   objetivos) o custo é irrelevante, e um valor exato dispensa discutir variância do estimador.
4. **A proximidade é medida por IGD+, não IGD.** Só a falta conta: em cada objetivo, o excedente
   de uma frente melhor que o ponto de referência é zerado antes da distância.
5. **O orçamento até o alvo é contado em avaliações, a partir de um.** Um alvo nunca atingido é
   `None`, nunca o orçamento total. A diferença entre "atingiu na última" e "não atingiu" é o
   resultado em metade das comparações; apagá-la seria fabricar sucesso.
6. **O erro de crença é hipervolume acreditado menos hipervolume verdadeiro**, com sinal. Positivo
   é otimismo: o algoritmo parou acreditando numa frente melhor do que a verdade de referência diz.
   Negativo é azar na amostragem. O módulo do erro mediria confusão; o sinal mede viés, que é a
   pergunta da RQ2.
7. **Todos os objetivos são de minimização**, e as funções não aceitam mistura. A conversão, se um
   dia houver objetivo de maximização, acontece antes, na preparação dos dados.

## Consequências

- Comparar hipervolumes entre releases só é legítimo se a referência for a mesma. Ela passa a ser
  parte do release, como o manifesto.
- O erro de crença só existe porque a suíte guarda todas as repetições. Ele é a métrica que liga
  este benchmark à sua razão de ser, e não tem equivalente numa avaliação ao vivo.
- O fatiamento exato não escala para frentes de milhares de pontos em muitos objetivos. Se isso
  aparecer, a troca por um estimador é uma decisão nova, com sua própria ADR.

## Alternativas consideradas

1. **Referência derivada do nadir da frente medida.** Rejeitada: cada algoritmo seria medido
   contra uma caixa diferente, e o número deixaria de ser comparável.
2. **IGD simples.** Rejeitada: premia frentes que param perto do conjunto de referência e pune as
   que o superam, invertendo o que queremos medir.
3. **Hipervolume por Monte Carlo.** Rejeitada por ora: acrescenta variância de estimador a um
   estudo que já tem ruído de medição, sem ganho no tamanho de problema que temos.
4. **Erro de crença em módulo.** Rejeitada: perde a distinção entre otimismo sistemático e azar,
   que é exatamente o que a RQ2 pergunta.

## Sustentado por

- `src/mollm_bench/metrics.py`
- `tests/test_metrics.py`
- `docs/protocolo.md`
- `docs/evidence/T08-red-differential.txt`
