# ADR 0037: vale a frente anunciada, lida pela referência

- **Data:** 24/12/2026
- **Status:** aceita. Implementada em `src/mollm_bench/problem.py`, `src/mollm_bench/study.py`,
  `src/mollm_bench/proposed.py` e `src/mollm_bench/report.py`. Testada em mundos de resposta conhecida;
  NÃO MEDIDO em um estudo real, porque nenhum rodou ainda.

## Contexto

Uma revisão do desenho, feita antes de qualquer comparação entre algoritmos, apontou três defeitos na
avaliação. Os três foram reproduzidos com a suíte 0.8.0, e nenhum afeta as coletas nem os experimentos T01
a T06, que não passam por este código.

1. **O ranking premiava a promessa.** O hipervolume comparado era o que o algoritmo acreditava ter
   encontrado. Uma configuração inviável, sorteada uma vez em um bom momento, recebia hipervolume 2,25 e
   viabilidade de 100%. O valor entregue era zero.
2. **O limite era aplicado a cada sorteio.** O excesso era cortado em zero antes da média, então bastava um
   sorteio acima do teto para a configuração parecer inviável, mesmo com a média dentro dele. A referência
   aplica o teto à média. Quanto mais o algoritmo reavaliava, mais discordava da referência, o que pune
   justamente a busca consciente de ruído.
3. **A frente conferida não era a anunciada.** O protocolo manda reavaliar *essa mesma frente*. O executor
   reavaliava tudo o que o algoritmo devolvia, e uma configuração que ele próprio via como dominada podia
   salvar o resultado. Em um caso construído, o erro de crença saía zero em vez de 0,4.

## Decisão

1. **O limite vale para a média.** `Evaluation.margins` traz valor menos limite, com sinal, e quem soma
   sorteios tira a média antes de perguntar pela viabilidade. A referência, a conferência de cenário, o
   executor e o método proposto usam a mesma função, `mean_margins`.
2. **O anúncio é fechado antes de abrir a referência.** Das configurações que o algoritmo devolve, a frente
   anunciada são as que parecem viáveis e não dominadas nos sorteios dele. `RunResult.announced` guarda
   quais são.
3. **A entrega é essa frente, e só ela, lida pela referência,** sem as configurações que ali estouram um
   limite. `RunResult.false_feasible` conta quantas foram.
4. **Só a entrega é ranqueada:** hipervolume entregue, IGD+ e taxa de entrega viável. O hipervolume
   acreditado, a parcela de falsos viáveis e o erro de crença descrevem o método, sem posto e sem Â12.
5. **Quem não anuncia nada fica sem parcela de falsos viáveis.** Zero elogiaria quem não prometeu.
6. **Uma execução gravada antes desta decisão é recusada** na leitura, com o motivo.
7. **A suíte passa a 0.9.0,** porque o que o algoritmo recebe mudou.

## Consequências

- RQ1 passa a perguntar o que cada método entrega, e RQ2 continua medindo a distância até o que ele
  prometeu. As duas leituras saem lado a lado no relatório.
- A definição do erro de crença não muda. Mudam os valores, porque a frente conferida agora é a certa: no
  exemplo fictício do README, foi de 7,23 para 8,57 na busca aleatória e de 3,28 para 3,82 na que mede duas
  vezes.
- Um adaptador recebe margens com sinal, a convenção do pymoo, em que valor acima de zero viola. O teste
  usa um solver simulado; com o pymoo real, NÃO MEDIDO.
- Uma boa configuração que o algoritmo avaliou e não anunciou deixa de contar. Medir o que havia no arquivo
  dele continua possível a partir de `history`, como diagnóstico à parte.
- O método proposto somava margens em segundos, proporções e dólares. A escala foi corrigida na
  [ADR 0044](0044-metodo-proposto-orcamento-e-escala.md).

## Alternativas consideradas

1. **Dar crédito a tudo o que o algoritmo avaliou.** Rejeitada: quem usa o resultado recebe uma
   recomendação, e não o histórico da busca.
2. **Exigir que todo sorteio respeite o limite.** É uma regra mais prudente, mas é outra restrição. Teria de
   valer também para a referência e mudaria os cenários já publicados.
3. **Entregar ao algoritmo os valores brutos e os limites.** Equivalente, mas cada método teria de refazer a
   conta, e foi uma conta refeita que discordou.
4. **Manter o hipervolume acreditado no ranking, ao lado do entregue.** Rejeitada: dois rankings convidam a
   escolher o favorável depois de ver os dados.

## Sustentado por

- `tests/test_delivered.py`
- `docs/evidence/T04w-red.txt`
- `docs/evidence/T04w-mutacoes.txt`
- `docs/protocolo.md`
