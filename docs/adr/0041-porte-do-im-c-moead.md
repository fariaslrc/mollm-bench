# ADR 0041: o IM-C-MOEA/D entra por um porte conferido contra o original

- **Data:** 24/12/2026
- **Status:** aceita. Implementada em `src/mollm_bench/imcmoead.py`. É a exceção que a
  [ADR 0013](0013-adaptadores-de-solvers.md) não previa e a [ADR 0039](0039-desenho-do-estudo.md) mandava registrar.

## Contexto

O método proposto parte do IM-C-MOEA/D (Farias e Araújo, IEEE SMC 2024), e sem ele no estudo faltaria a
comparação mais óbvia. O código publicado é MATLAB, no PlatEMO, e o autor confirma que não existe versão em
Python. A regra da casa é rodar a biblioteca publicada, porque reescrever um baseline costuma favorecer o
método proposto. Aqui o cuidado é maior: o autor dos dois métodos é o mesmo.

## Decisão

1. **O método é portado para Python**, só com a biblioteca padrão. O porte segue o código publicado, commit
   `d0427d9` do PlatEMO.
2. **A conferência é número a número.** O código original roda no MATLAB sem alteração, e cada sorteio,
   proposta e resposta é gravado. O porte recebe os mesmos sorteios e as mesmas respostas e precisa propor os
   mesmos pontos. O portão refaz isso sem MATLAB, a partir de `tests/data/imcmoead_tape.json`.
3. **O porte não corrige o original.** Um comportamento chama atenção: dentro de uma geração, cada filho é
   comparado com a população do início dela. Se dois filhos servem ao mesmo lugar, fica o último, e não o
   melhor. Na tabela da T06, isso aconteceu em 19% das trocas. Está mantido, porque é o método publicado.
4. **População 20 e 2 grupos, fixados antes de qualquer comparação.** Vinte é o número de subproblemas do
   método proposto. Dois grupos mantêm a razão do original, de dez pontos por grupo (100 para 10).
5. **O método aprende com a configuração medida**, e não com o vetor que propôs. É o que o PlatEMO faz com
   variáveis discretas e o que o método proposto já fazia. Desde a
   [ADR 0045](0045-uma-regra-para-pontos-ja-lidos.md), a proposta cai entre as configurações menos lidas, como em
   todos os métodos; o que ele propõe, dadas as mesmas respostas, não mudou.

## O que foi conferido

| Verificação | Resultado |
|---|---|
| Fórmula direta contra o processo gaussiano do original | 1.000 casos, diferença relativa máxima de 1e-9 |
| Execuções na fita do repositório | 6 de 6 iguais |
| Execuções extras, usadas para corrigir o porte | 60, das quais 12 divergiam; agora, 60 de 60 iguais |
| Execuções inéditas, gravadas depois da correção | 60 de 60 iguais, 14.199 pontos, diferença máxima de 2,3e-10 |
| Agrupamentos com pontos repetidos | 3.000 de 3.000 iguais |
| Execuções na tabela real da T06, com o orçamento do estudo | 93 de 93 completas, 200 avaliações cada |

As 12 divergências vinham do desempate entre vizinhos à mesma distância, com 84 pontos ou mais: o `sum` do
Python 3.12 em diante corrige o arredondamento, e o MATLAB não. Detalhes na
[evidência](../evidence/T17a-porte.txt).

## Consequências

- **Os valores padrão do original não servem a este orçamento.** Com população 100 e 10 grupos, 200 avaliações
  dão pouco mais de uma geração. Com 20 e 2, são nove, e os modelos inversos geram 87% dos pontos, contra 72%
  no padrão. É uma exceção à regra do protocolo de usar os valores do autor, e o artigo precisa declarar.
- NÃO MEDIDO: se 20 e 2 dão o melhor resultado. A escolha não olhou o hipervolume de nenhum método.
- O modelo inverso do original também é linear, porque o processo gaussiano usa núcleo linear. A
  [ADR 0015](0015-metodo-proposto.md) dizia que o do método proposto era mais fraco nesse ponto; foi corrigida.
- O original não normaliza os objetivos antes do modelo inverso. Um objetivo de valores pequenos, como o
  custo, pesa pouco nele. O porte herda isso.
- NÃO VERIFICADO: se o texto do artigo de 2024 traz parâmetros diferentes dos do código. A referência aqui é
  o código.
- Um objetivo igual em todos os pontos, como o custo quando nada é cobrado, não influi na busca. O porte e o
  original coincidem nesse caso, que está na fita.
- **Crédito e licença.** O PlatEMO permite o uso em pesquisa e pede citação, e o operador do original adapta
  código do IM-MOEA, segundo o próprio cabeçalho. Nenhum arquivo deles está neste repositório. O artigo cita
  o método e o PlatEMO.

## Como regravar

Com MATLAB, Statistics Toolbox, PlatEMO e o GPML que vem com o método:

```
record_tape('PASTA_DO_PLATEMO', 'PASTA_DO_GPML', 'tests/data/imcmoead_tape.json')
```

Regravar no mesmo ambiente produz o mesmo arquivo, byte a byte.

## Alternativas consideradas

1. **Rodar o original no MATLAB.** Rejeitada: quem não tem MATLAB não refaria os resultados, e o oráculo, que
   conta o orçamento e sorteia o ruído, precisaria existir em duas linguagens.
2. **Retirar o método.** Rejeitada: o proposto é uma adaptação dele, e a comparação é a primeira que um
   revisor pediria.
3. **Portar e comparar só o desempenho médio.** Rejeitada: um erro pequeno passaria. As 12 divergências só
   apareceram porque a conferência é ponto a ponto.
4. **Corrigir a troca descrita na decisão 3.** Rejeitada: deixaria de ser o método publicado.

## Sustentado por

- `src/mollm_bench/imcmoead.py`
- `src/mollm_bench/external.py`
- `tests/test_imcmoead.py`
- `tests/data/imcmoead_tape.json`
- `scripts/matlab/imcmoead/record_tape.m`
- `docs/evidence/T17a-porte.txt`
- `docs/evidence/T17a-red.txt`
- `docs/evidence/T17a-mutacoes.txt`
