# ADR 0044: o método proposto não repete medição por acidente nem depende da unidade

- **Data:** 24/12/2026
- **Status:** proposta. A regra abaixo foi escrita antes de medir a versão corrigida.

## Contexto

O diagnóstico da T16 ([evidência](../evidence/T16-metodo-proposto.txt)) mostrou dois defeitos na versão 1 do
método, em tabelas inventadas:

1. **O orçamento volta a pontos já medidos.** O vetor proposto cai na configuração medida mais próxima, e nada
   impede que ela já tenha sido lida. Em 20 execuções de 200 avaliações, o método leu 46 configurações distintas em
   média, e em uma delas o mesmo ponto foi lido 91 vezes. O teto de duas leituras só valia para o líder.
2. **A unidade decide.** O valor de Tchebycheff, o modelo inverso e a soma das violações misturam segundos, dólares
   e proporções. Trocar a unidade mudou 10 de 10 execuções.

O primeiro defeito também esvazia a ablação do protocolo. A versão "sem reavaliação" leu 50 configurações distintas
e chegou a ler um ponto 124 vezes: ela reavaliava por acidente, e a comparação não isolava a regra.

## Decisão

1. **Uma proposta vai para a configuração mais próxima entre as menos lidas.** Enquanto houver uma nunca lida, a
   proposta cai em uma nunca lida. Quando a tabela acaba, o que não acontece no estudo, o orçamento se reparte por
   igual.
2. **A única releitura é a do líder**, com o mesmo teto. A versão sem reavaliação passa a não reler nada.
3. **Os objetivos são lidos em uma escala própria da busca:** zero no melhor valor da frente em que ela acredita, um
   no pior. Se a frente não varia em um objetivo, vale a amplitude do que parece viável; se nem isso varia, a de tudo
   o que foi medido. Sem nenhum ponto viável, a escala vem de tudo o que foi medido.
4. **Cada violação é dividida pela maior já vista naquele limite.** A viabilidade não muda: só a comparação entre dois
   pontos inviáveis.
5. **O modelo inverso aprende e é consultado nessa escala.** O passo deixa de ser 0,15 de cada unidade e passa a ser
   0,15 da amplitude de cada objetivo.
6. **O método passa a se identificar como versão 2** em cada execução gravada.

## A regra, escrita antes de medir

- **Estrutura.** Com algo por medir, nenhuma configuração é lida mais do que o teto, e a versão sem reavaliação lê
  200 configurações distintas com 200 avaliações.
- **Unidade.** Multiplicar um objetivo e o seu limite por uma constante positiva não muda nenhuma escolha. Com
  potências de dois, a igualdade é exata. Com outras constantes, uma diferença só é aceita se for um empate decidido
  pelo arredondamento, e será explicada.
- **Parâmetros.** Nenhum valor muda: três divisões, vizinhança de quatro, ridge de 1e-6, teto de duas leituras e passo
  de 0,15.
- **Desempenho.** A simulação compara antes e depois e é publicada seja qual for o resultado. Ela não escolhe nada.
  Se o método continuar atrás da busca aleatória, isso é registrado, e outra mudança volta para o autor.

A simulação usa as duas tabelas inventadas da T16 e outras quatro, que ninguém tinha visto.
