# ADR 0048: uma métrica para quem escolhe pelo que foi anunciado

- **Data:** 25/12/2026
- **Status:** aceita pelo autor em 25/12/2026, antes de qualquer comparação com dados reais. Implementada em
  `src/mollm_bench/metrics.py`, `src/mollm_bench/study.py` e `src/mollm_bench/report.py`. A fórmula foi conferida na
  versão publicada do artigo de Branke, e a regra de escolha foi corrigida no mesmo dia (abaixo). NÃO MEDIDO em dados
  reais.

## Contexto

O hipervolume entregue lê o conjunto anunciado inteiro pela referência. O erro de crença compara esse conjunto com o que
o método prometeu. Nenhum dos dois responde a uma pergunta prática: **quem escolhe uma única configuração, olhando os
valores anunciados, recebe o que queria?** Duas configurações boas, anunciadas com os valores trocados, entregam tudo
em hipervolume, e mesmo assim cada usuário leva a errada.

Branke já descreveu esse erro e propôs duas métricas que o cobram, a partir do R2 e do IGD+ (*Performance Metrics for
Multiobjective Optimization Under Noise*, IEEE TEVC, 2025, doi 10.1109/TEVC.2024.3438115; preprint arXiv:2302.14179).
Encontramos o trabalho ao escrever o manuscrito, depois de fixar o desenho e antes de coletar.

## Decisão

1. **O IGD+ sob ruído de Branke entra como métrica secundária.** Cada ponto da frente verdadeira representa um usuário.
   Ele escolhe a configuração anunciada que **promete** ficar mais perto do que quer, e a conta é feita com os valores
   **verdadeiros** dela. As duas distâncias contam só o que falta, como no IGD+.
2. **A escolha e a cobrança usam a mesma distância, a do IGD+.** A primeira versão desta ADR escolhia pela distância
   euclidiana. O artigo é ambíguo: as equações 5 a 7 trocam a distância da cobrança e não dizem se a da escolha muda. As
   propriedades 2 e 3, que ele demonstra, decidem: sem ruído a métrica volta a ser o IGD+, e nenhuma promessa vale mais
   do que a verdade. Com a escolha euclidiana, as duas falham, e um teste mostra um caso de cada.
3. **É a média sobre a frente, e não a soma.** Muda só a escala, e deixa o número comparável com o nosso IGD+.
4. **Tudo na escala da régua**, com zero no melhor valor da frente e um na referência
   ([ADR 0043](0043-analise-por-tarefa-e-cenario.md)).

Três convenções são nossas, porque o artigo não trata esses casos:

| Caso | Convenção | Motivo |
|---|---|---|
| A escolhida estoura um limite na referência | conta como o ponto de referência | não entrega nada, e é ali que o hipervolume acaba |
| O método não anunciou nada | a mesma | o usuário fica sem nada |
| Duas promessas que o atendem igualmente | média do que elas entregam | o usuário não tem por que preferir uma, e a ordem do catálogo não pode decidir |

## Consequências

- **A métrica principal e o teste principal não mudam.** São os mesmos nove testes com Holm. Esta métrica tem Friedman
  sem correção, rotulado como secundário, e não sustenta conclusão sozinha.
- **Ela não decide a hipótese da reavaliação** ([ADR 0047](0047-o-que-a-reavaliacao-custa-e-rende.md)). O critério
  continua sendo o erro de crença. Usá-la ali depois dos dados seria escolher a régua pelo resultado.
- Ao contrário do IGD+ comum, ela existe em toda execução, mesmo na que não entrega nada viável.
- O artigo cita Branke como origem e declara as três convenções.

## Limitações

- O usuário é um modelo: um para cada ponto da frente verdadeira, todos com o mesmo peso.
- Uma escolha viável pode ser pior do que a referência em algum objetivo e custar mais do que não receber nada.
- Quando mais de uma configuração promete tudo o que o usuário quer, elas empatam em zero, e ele fica com a média.

## Alternativas consideradas

1. **Só citar.** Rejeitada: a pergunta é diferente das nossas, e a métrica sai dos dados que já guardamos.
2. **O R2 sob ruído.** Rejeitada por ora: exige escolher uma família de preferências e a distribuição dos pesos, mais uma
   decisão a defender.
3. **Trocar a métrica principal.** Rejeitada: o hipervolume entregue foi fixado na
   [ADR 0039](0039-desenho-do-estudo.md), e nada aqui mostra que ele responda mal à RQ1.
4. **Escolher pela distância euclidiana.** Rejeitada depois de ler a versão publicada, pelo motivo da decisão 2.
5. **Deixar indefinida quando a escolha é inviável.** Rejeitada: apagaria justamente a pior promessa.

## Sustentado por

- `src/mollm_bench/metrics.py`
- `src/mollm_bench/study.py`
- `src/mollm_bench/report.py`
- `tests/test_metrics.py`
- `tests/test_delivered.py`
- `tests/test_report.py`
- `docs/evidence/T17g-red.txt`
