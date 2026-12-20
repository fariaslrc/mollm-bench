# ADR 0001: benchmark tabular com repetições preservadas

- **Data:** 20/12/2026
- **Status:** aceita. Implementada em `src/mollm_bench/problem.py`; a coleta real ainda não foi feita.

## Contexto

Avaliar uma configuração de pipeline de LLM custa dinheiro e minutos. Um estudo com 31 execuções
independentes, dez algoritmos, três cenários e três tarefas chega à casa das centenas de milhares de
avaliações. Em API ao vivo, isso é inviável em custo e irreprodutível em um ano, quando preços e
modelos tiverem mudado.

Benchmarks tabulares resolvem esse impasse em busca de arquiteturas neurais: mede-se uma vez,
publica-se a tabela, e a comunidade passa a comparar algoritmos sem custo. Falta o equivalente para
configuração de sistemas de LLM, e falta em toda a literatura de otimização cara um problema real
que seja ao mesmo tempo barato de repetir e genuinamente ruidoso.

## Decisão

A coleta executa `R` medições independentes por configuração canônica e armazena **todas**. A
função de avaliação devolve uma repetição sorteada por um gerador determinístico, nunca a média.
Cada repetição já carrega os quatro objetivos, pela definição de medição em `docs/problema.md`,
seção 2.1.

A média sobre as `R` repetições existe como verdade de referência, usada só na análise.

## Consequências

- O benchmark é ruidoso como o problema real, e permite estudar reavaliação sob orçamento.
- É reproduzível bit a bit: mesma semente, mesma sequência, sem rede.
- Permite medir otimismo, a distância entre a frente que o algoritmo acredita ter encontrado e a
  mesma frente avaliada contra a referência. Essa métrica não existe em benchmark ao vivo.
- O armazenamento cresce com `R`. Com `R = 10` e cem mil configurações por tarefa, a tabela fica na
  casa de centenas de megabytes, o que é aceitável e distribuível.
- A suíte fica presa ao momento da coleta. Mitigado por versionamento explícito do release.

## Alternativas consideradas

1. **Armazenar apenas a média.** Rejeitada: elimina o ruído, que é metade da dificuldade, e reduz a
   suíte a mais uma função determinística.
2. **Avaliação ao vivo com cache.** Rejeitada: o cache fica dependente da ordem em que os
   experimentos rodaram, e duas pessoas obtêm resultados diferentes.
3. **Modelo substituto treinado sobre a coleta, servido como se fosse o problema.** Rejeitada como
   definição do problema, porque confunde o objeto de estudo com uma das técnicas sob teste. Pode
   voltar como baseline.

## Sustentado por

- `src/mollm_bench/problem.py`
- `tests/test_problem.py`
- `docs/problema.md`
