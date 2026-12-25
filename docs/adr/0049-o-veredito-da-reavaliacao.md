# ADR 0049: o veredito da reavaliação

- **Data:** 25/12/2026
- **Status:** proposta, à espera do sim do autor. Implementada em `src/mollm_bench/reevaluation.py` e no relatório.
  Escrita antes de abrir os resultados do T07 e antes de qualquer comparação entre métodos com dados reais. NÃO MEDIDO em
  dados reais.

## Contexto

O [protocolo](../protocolo.md), seção 6, diz o que derruba a hipótese sobre a reavaliação
([ADR 0047](0047-o-que-a-reavaliacao-custa-e-rende.md)). Faltava o relatório fazer essa conta. Ao programá-la, três
pontos ficaram sem resposta no texto. Decidir depois de ver os dados abriria a porta para escolher a resposta.

## Decisão

1. **O intervalo da entrega** é o de 95% por reamostragem dos pares: 10.000 sorteios com reposição das diferenças, uma
   por semente, e os percentis 2,5 e 97,5 das médias. Ele informa o preço da regra e não decide nada.
2. **Uma tabela fora do desenho é descrita, e nunca julgada.** O desenho é de 200 avaliações e exatamente as sementes 1 a
   31. O regime de 50 avaliações responde a outra pergunta. Acrescentar sementes até uma tabela passar não é o teste que
   foi escrito.
3. **Com menos de nove tabelas julgadas, a hipótese fica em aberto**, salvo se alguma já a contraria. A correção de Holm
   conta sempre nove testes, como se os que faltam não dissessem nada. As tabelas que chegarem depois só podem baixar o p
   corrigido das que já existem, e por isso uma contradição é definitiva.

O relatório escreve a conclusão em uma frase, e a tabela que a sustenta logo abaixo. A seção só aparece quando o método e
a sua ablação rodaram.

## Consequências

- O veredito sai do mesmo comando que gera as outras tabelas. Nenhum número é digitado à mão.
- Dar mais sementes ao par da reavaliação, opção citada na ADR 0047, exige mudar `PLANNED_SEEDS` e o protocolo antes dos
  dados.
- **Conferência:** nas 20 comparações da T17e, a média e o p do código novo são iguais aos publicados. Com as mesmas dez
  tabelas por nível de ruído, a hipótese é apoiada em 2 com a latência em 6% e em 5 com 35%, também como antes
  ([evidência](../evidence/T17f-veredito.txt)).

## Limitações

- O teste supõe que, sem efeito, a diferença de cada semente poderia ter o sinal trocado. As 31 sementes leem a mesma
  tabela: o resultado vale para aquela tabela, e não para outras tarefas.
- Com 10.000 sorteios, o menor p possível é 1/10.001. Depois de Holm com nove testes, fica perto de 0,0009, bem abaixo
  de 0,05.
- O intervalo por percentis tende a ser um pouco estreito em amostras pequenas.

## Alternativas consideradas

- **Teste de Wilcoxon pareado:** compara postos, e a hipótese é sobre a média do erro de crença. Rejeitada.
- **Julgar com as tabelas que existirem:** a hipótese poderia cair ou se sustentar conforme a ordem da coleta. Rejeitada.
- **Recusar o relatório fora do desenho:** impediria ver ensaios e o regime de 50 avaliações. Rejeitada.

## Sustentado por

- `src/mollm_bench/reevaluation.py`
- `src/mollm_bench/analysis.py`
- `src/mollm_bench/report.py`
- `tests/test_reevaluation.py`
- `tests/test_analysis.py`
- `docs/evidence/T17f-veredito.txt`
- `docs/evidence/T17f-conferencia.py`
