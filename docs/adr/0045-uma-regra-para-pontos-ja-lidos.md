# ADR 0045: a regra para pontos já lidos é da suíte e vale para todos

- **Data:** 24/12/2026
- **Status:** aceita pelo autor, antes de qualquer comparação. Implementada em `src/mollm_bench/study.py` e
  `src/mollm_bench/external.py`. A regra abaixo foi gravada antes de medir, no commit `df65995`. NÃO MEDIDO em dados
  reais.

## Contexto

A [ADR 0044](0044-metodo-proposto-orcamento-e-escala.md) fez o método proposto parar de reler configurações por
acidente. Os outros continuaram: o vetor de um solver contínuo cai na configuração medida mais próxima, mesmo que já
lida, e a busca aleatória sorteia com reposição. Na mesma simulação, só essa diferença valia cerca de 0,10 da frente
verdadeira para o IM-C-MOEA/D e 0,02 para a busca aleatória.

A repetição não é uma escolha desses métodos. Um solver contínuo quase nunca propõe duas vezes o mesmo vetor: é a
tabela que junta vetores vizinhos no mesmo ponto. Corrigir isso em um método só daria a ele uma vantagem que vem da
suíte, e não da busca.

## Decisão

1. **A suíte diz onde uma proposta pode cair:** entre as configurações menos lidas da execução. Enquanto houver uma
   nunca lida, a proposta cai em uma nunca lida. Quando a tabela acaba, as leituras se repartem por igual.
2. **A regra tem uma implementação só**, no oráculo, usada pelos adaptadores, pela busca aleatória e pelo método
   proposto. A busca aleatória passa a sortear sem reposição.
3. **Reler por decisão continua permitido.** O oráculo aceita qualquer configuração medida. Quem relê precisa ter uma
   regra para isso, como a reavaliação do líder no método proposto.
4. **O porte do IM-C-MOEA/D não muda por dentro.** Recebendo as mesmas respostas, ele propõe os mesmos vetores. Muda
   só onde eles caem na tabela.
5. **A busca aleatória e o IM-C-MOEA/D passam a se identificar como versão 2**, para que execuções antigas não se
   misturem com as novas.

*(A [ADR 0052](0052-todos-partem-do-mesmo-lugar.md) acrescenta um começo comum a todos os métodos que aprendem e troca
as versões.)*

## A regra, escrita antes de medir

- **Estrutura.** Com 200 avaliações e 432 configurações, todo método sem regra própria de releitura lê 200 distintas.
- **O método proposto não muda.** As suas execuções são idênticas às de antes, leitura por leitura.
- **O porte não muda.** A conferência contra o código original continua igual.
- **Desempenho.** Antes e depois são publicados seja qual for o resultado, em seis tabelas inventadas que ninguém viu.
  Nada é ajustado por eles.

O efeito sobre o IM-C-MOEA/D e a busca aleatória já era conhecido nas tabelas da T17c quando esta decisão foi tomada.
Ela diminui a vantagem do método proposto, que é do mesmo autor.

## O que foi medido

Seis tabelas novas, dois limites e cinco sementes, com o código de antes e o de depois
([evidência](../evidence/T17d-regra-comum.txt)).

| Método | Antes | Depois | Lidas antes | Lidas depois | O proposto entrega mais em |
| --- | --- | --- | --- | --- | --- |
| Busca aleatória | 0,940 | 0,962 | 161 | 200 | 48 de 60 (antes, 56) |
| Grade reduzida | 0,827 | 0,827 | 200 | 200 | 60 de 60 |
| IM-C-MOEA/D | 0,843 | 0,953 | 76 | 200 | 53 de 60 (antes, 60) |
| Proposto | 0,989 | 0,989 | 180 | 180 | |
| Proposto, sem reavaliação | 0,991 | 0,991 | 200 | 200 | |

As três verificações foram cumpridas: 200 leituras distintas, 60 de 60 execuções do proposto idênticas e a conferência
do porte sem mudança.

## Consequências

- **O que sobra de diferença entre os métodos é da busca.** A maior parte da distância do IM-C-MOEA/D vinha da tabela.
- **O estudo compara cada método com esta adaptação à tabela**, e o artigo precisa dizer isso. No código publicado do
  IM-C-MOEA/D, repetir um ponto é possível.
- Só o método proposto relê pontos, porque só ele tem uma regra para isso. Um método externo que queira reler por causa
  do ruído precisa de um adaptador próprio.
- **A proposta passa a cair mais longe do vetor pedido**, e a distância cresce durante a execução: no IM-C-MOEA/D, de
  0,35 para 0,72 nas últimas 50 propostas. Por isso, um solver externo precisa aprender com a configuração medida, e
  não com o vetor que pediu. O IM-C-MOEA/D já fazia isso. Desde a [ADR 0046](0046-metodos-das-bibliotecas.md), vale
  para todos.
- O exemplo do README mudou de número e passou a usar 1.000 sementes, porque 31 não bastavam naquele mundo.

## Alternativas consideradas

1. **Deixar como estava e declarar a limitação.** Rejeitada: a comparação principal mediria em parte a suíte.
2. **Dar a regra só ao método proposto**, como característica dele. Rejeitada: a repetição não é escolha dos outros.
3. **Devolver a leitura anterior sem cobrar orçamento.** Rejeitada: sob ruído, o solver receberia sempre o mesmo
   sorteio, e um que convergiu repetiria o ponto sem gastar nada, em uma execução que não termina.
4. **Descartar a proposta repetida e pedir outra.** Rejeitada: um solver que convergiu proporia o mesmo ponto sem fim.

## Sustentado por

- `src/mollm_bench/study.py`
- `src/mollm_bench/external.py`
- `src/mollm_bench/imcmoead.py`
- `src/mollm_bench/proposed.py`
- `tests/test_study.py`
- `tests/test_external.py`
- `tests/test_imcmoead.py`
- `docs/evidence/T17d-red.txt`
- `docs/evidence/T17d-regra-comum.py`
- `docs/evidence/T17d-regra-comum.txt`
- `docs/evidence/T17d-mutacoes.txt`
