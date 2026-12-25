# ADR 0045: a regra para pontos já lidos é da suíte e vale para todos

- **Data:** 24/12/2026
- **Status:** proposta, aprovada pelo autor antes de qualquer comparação. A regra abaixo foi escrita antes de medir.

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

## A regra, escrita antes de medir

- **Estrutura.** Com 200 avaliações e 432 configurações, todo método sem regra própria de releitura lê 200 distintas.
- **O método proposto não muda.** As suas execuções são idênticas às de antes, leitura por leitura.
- **O porte não muda.** A conferência contra o código original continua igual.
- **Desempenho.** Antes e depois são publicados seja qual for o resultado, em seis tabelas inventadas que ninguém viu.
  Nada é ajustado por eles.

O efeito sobre o IM-C-MOEA/D e a busca aleatória já era conhecido nas tabelas da T17c quando esta decisão foi tomada.
Ela diminui a vantagem do método proposto, que é do mesmo autor.
