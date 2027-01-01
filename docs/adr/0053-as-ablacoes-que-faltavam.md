# ADR 0053: as duas ablações que faltavam, antes de abrir os resultados

- **Data:** 31/12/2026
- **Status:** o autor pediu a implementação antes de abrir os resultados; o desenho abaixo é proposta e espera a sua
  confirmação. Implementada em `src/mollm_bench/proposed.py` e `src/mollm_bench/ablations.py`. O critério foi gravado
  no git antes de qualquer execução das ablações. Detalha a seção 6 do [protocolo](../protocolo.md).

## Contexto

O protocolo promete quatro ablações, e só a da reavaliação existia. As 1.860 execuções dos dez métodos estão completas e
seladas por SHA-256 ([evidência](../evidence/T17h-conferencia-dez.txt)), e ninguém leu o desempenho. Depois de ler, não
seria mais possível dizer que as ablações foram desenhadas às cegas.

O protocolo fala em tirar "o modelo substituto, mantendo o restante" e "a modelagem inversa, mantendo o substituto". O
método proposto tem um modelo só, o inverso. As duas são a mesma ablação.

## Decisão

1. **Sem o modelo inverso** (`im_c_moead_mixed_no_inverse`). A proposta passa a ser a configuração atual do subproblema,
   com o mesmo ruído gaussiano. É o que o método já faz quando a vizinhança tem menos de três configurações distintas:
   nada novo entra no lugar do modelo.
2. **Sem a instabilidade como objetivo** (`im_c_moead_mixed_no_instability`). A busca decide só por erro, custo e
   latência. Os pesos passam a ser os de três objetivos com cinco divisões, 21 subproblemas, o reticulado mais próximo
   dos 20 atuais. O começo continua sendo o das mesmas 20 configurações: o 21º subproblema recebe uma já lida.
3. **Nada mais muda:** ruído, começo, orçamento, limites, reavaliação e a regra dos pontos já lidos. O código recusa tirar
   dois componentes de uma vez.
4. **As duas são lidas pela mesma régua dos dez métodos**, com os quatro objetivos.
5. **Ficam fora dos dez**, com arquivo e comando próprios, e não entram no teste principal
   ([ADR 0039](0039-desenho-do-estudo.md)).

## O critério, escrito antes das execuções

- **Comparação:** hipervolume entregue do método proposto menos o da versão sem o componente, semente a semente, com 200
  avaliações e as sementes 1 a 31.
- **Teste:** permutação dos sinais, bilateral, 10.000 sorteios. Holm a 5% sobre as nove tabelas do desenho, em uma família
  para cada componente.
- **Em cada tabela, o componente** é apoiado se a diferença é positiva e o p corrigido fica abaixo de 0,05; é
  contrariado se ela é negativa com o mesmo p; e fica sem resposta nos outros casos.
- **No conjunto, ele não se justifica** se for contrariado em alguma tabela ou se não for apoiado em nenhuma das nove.
  Com menos de nove tabelas julgadas, a questão fica em aberto, salvo se alguma já o contraria.
- **Ao lado, sem decidir:** a diferença de entrega sem a instabilidade na conta e a diferença do erro de crença.

O resultado vai para o artigo seja qual for, e o método dos dez não muda por causa dele.

## Consequências

- **A ablação da instabilidade parte em desvantagem:** ela é julgada também por um objetivo que não vê. Um resultado a
  favor do componente diz que vale a pena informar a busca, e não que o objetivo é importante para quem usa o pipeline. A
  entrega medida só com erro, custo e latência mostra o outro lado: o que se paga nos demais para cuidar da instabilidade.
- Sem o modelo inverso, some também a direção dos pesos na proposta. As duas coisas são o mesmo componente.
- São 186 execuções, no notebook.

## Alternativas consideradas

1. **Zerar a instabilidade e manter os 20 pesos de quatro objetivos.** Rejeitada: só restariam 13 direções distintas, e a
   diferença misturaria a falta do objetivo com a perda de diversidade.
2. **Pôr um sorteio uniforme no lugar do modelo inverso.** Rejeitada: trocaria um componente por outro, em vez de tirá-lo.
3. **Tirar a instabilidade também da régua.** Rejeitada como critério: as duas versões responderiam a outro problema. Fica
   ao lado.
4. **Incluir as duas entre os dez.** Rejeitada: o pós-teste vai até dez tratamentos, e o desenho estava fixado.

## Sustentado por

- `src/mollm_bench/proposed.py`
- `src/mollm_bench/ablations.py`
- `scripts/comparison.py`
- `tests/test_ablations.py`
- `docs/evidence/T17i-red.txt`
