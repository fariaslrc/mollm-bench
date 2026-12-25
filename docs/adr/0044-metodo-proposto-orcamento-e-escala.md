# ADR 0044: o método proposto não repete medição por acidente nem depende da unidade

- **Data:** 24/12/2026
- **Status:** aceita. Implementada em `src/mollm_bench/proposed.py`, antes de qualquer comparação entre algoritmos.
  A regra abaixo foi gravada antes de medir a versão corrigida, no commit `ece70ef`. Medida só em tabelas inventadas;
  NÃO MEDIDO em dados reais.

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
   o que foi medido. Enquanto nenhum ponto parece viável, todos contam nessa conta.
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

## O que foi medido

Seis tabelas, dois limites e cinco sementes: 60 execuções por método, com 200 avaliações cada
([evidência](../evidence/T17c-metodo-proposto.txt)).

| Método | Fração da frente verdadeira | Configurações lidas | Mais leituras de um ponto |
| --- | --- | --- | --- |
| Busca aleatória do estudo | 0,934 | 161 | 4 |
| Busca aleatória sem repetição (diagnóstico) | 0,957 | 200 | 1 |
| IM-C-MOEA/D, como publicado | 0,840 | 78 | 31 |
| IM-C-MOEA/D nas menos lidas (diagnóstico) | 0,939 | 200 | 1 |
| Proposto, versão 1 | 0,881 | 47 | 91 |
| **Proposto, versão 2** | **0,983** | 179 | 2 |
| Proposto, versão 2, sem reavaliação | 0,989 | 200 | 1 |

- **Estrutura:** cumprida.
- **Unidade:** 0 de 60 execuções mudam, contra 60 de 60 antes. Na primeira rodada mudavam 8 em 120, todas por empate
  exato entre duas configurações, decidido pelo arredondamento.
- **Desempenho:** a versão 2 entrega mais do que a busca aleatória em 52 de 60 execuções, e do que a aleatória sem
  repetição, em 49.

Os empates revelaram um defeito compartilhado: no Python 3.11, 13 de 60 execuções do proposto e 7 de 60 do
IM-C-MOEA/D tomariam outro caminho com a mesma semente. Em `nearest`, distâncias que diferem em menos de 1e-12 agora
são empate, e ele vai para a primeira do catálogo, como a [ADR 0013](0013-adaptadores-de-solvers.md) já prometia.

## Consequências

- Execuções da versão 1 não se comparam com as da versão 2. Nenhuma foi publicada como resultado.
- A ablação passa a isolar a regra: a única diferença é reler ou não o líder.
- **Reavaliar pode não compensar.** Sem a regra, o método entregou mais em 41 de 60 execuções, por 0,005 em média. É o
  risco que a [ADR 0015](0015-metodo-proposto.md) já declarava, e só a coleta responde, porque o ruído aqui é
  inventado. A regra não muda por causa deste número. *(A causa está na
  [ADR 0047](0047-o-que-a-reavaliacao-custa-e-rende.md).)*
- A escala da busca usa a mesma definição de amplitude da régua ([ADR 0043](0043-analise-por-tarefa-e-cenario.md)),
  mas sai do que o método viu, e não da referência.
- **O alvo do modelo inverso fica perto do ideal em todos os objetivos**, enquanto o ótimo de Tchebycheff fica longe
  nos que pesam pouco. Um alvo coerente com ele não fez diferença na simulação, e por isso não entrou.

**Resolvido na [ADR 0045](0045-uma-regra-para-pontos-ja-lidos.md), com a regra valendo para todos (T17d).** Quando
esta decisão foi tomada, só o método proposto evitava pontos já lidos. Parte da vantagem
dele viria da suíte, e não da busca, e um revisor apontaria isso. A repetição nasce de encaixar um vetor contínuo em
uma tabela, então a recomendação é dar a mesma regra aos métodos que propõem vetores e sortear a busca aleatória sem
reposição. O IM-C-MOEA/D continuaria propondo os mesmos vetores do original: mudaria só onde eles caem.

## Alternativas consideradas

1. **Contar a repetição como reavaliação legítima.** Era a leitura da ADR 0013. Rejeitada para este método: o ponto
   relido era o mais próximo do vetor, e não o que a regra escolheu, e o teto deixava de valer.
2. **Sortear uma configuração nova quando a proposta repete.** Rejeitada: descartaria a informação do modelo inverso.
3. **Escala pela amplitude de tudo o que foi medido.** Rejeitada: uma configuração inviável de 40 s encolheria as
   diferenças de latência entre as que cumprem o limite de 2 s.
4. **Escala pela população, como no IM-C-MOEA/D.** Rejeitada: a população pode guardar titulares inviáveis,
   com o mesmo efeito.
5. **Dividir cada violação pelo limite.** Rejeitada: o método não conhece os limites, só as margens.

## Sustentado por

- `src/mollm_bench/proposed.py`
- `src/mollm_bench/external.py`
- `tests/test_proposed.py`
- `tests/test_external.py`
- `docs/evidence/T16-metodo-proposto.txt`
- `docs/evidence/T17c-red.txt`
- `docs/evidence/T17c-metodo-proposto.py`
- `docs/evidence/T17c-metodo-proposto.txt`
- `docs/evidence/T17c-mutacoes.txt`
