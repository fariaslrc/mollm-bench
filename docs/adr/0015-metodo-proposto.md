# ADR 0015: o método proposto

- **Data:** 21/12/2026
- **Status:** aceita para a implementação. Em `src/mollm_bench/proposed.py`. **NÃO MEDIDO:** nenhum
  resultado contra baselines foi produzido; isso depende de um release coletado. A escala dos objetivos e o
  destino de cada proposta foram corrigidos na [ADR 0044](0044-metodo-proposto-orcamento-e-escala.md), que
  criou a versão 2.

## Contexto

O método proposto é o que o artigo precisa defender: IM-C-MOEA/D adaptado a espaço misto, com
reavaliação consciente de ruído. Três pressões o definem, e as três vêm do problema, não da
literatura.

Com quatro objetivos, dominância de Pareto pura perde resolução: quase todo ponto é não dominado e
a busca deixa de ter direção. Com orçamento de duzentas avaliações, não há espaço para explorar sem
modelo. E com ruído em cada avaliação, a frente que o algoritmo *acredita* ter encontrado não é a
frente que ele encontrou, que é exatamente o que a RQ2 pergunta.

## Decisão

1. **Decomposição com látice de Das e Dennis e agregação de Tchebycheff.** Quatro objetivos com
   três divisões dão vinte subproblemas, cantos incluídos, para que nenhum extremo da frente fique
   sem quem aponte para ele. Tchebycheff, e não soma ponderada, porque soma ponderada não alcança
   região não convexa da frente.

2. **Nenhum objetivo é gratuito.** Peso exatamente zero deixaria um subproblema ignorar um
   objetivo, e o ponto para onde ele converge seria ilimitado ali. Um piso mantém o objetivo vivo,
   que é a leitura usual de Tchebycheff com peso nulo.

3. **Restrição resolvida por viabilidade primeiro.** Ponto viável ganha de qualquer inviável, por
   melhores que sejam seus objetivos. Entre inviáveis, ganha quem viola menos, o que dá direção de
   volta à região viável a uma busca presa fora dela. Empate não troca o titular: rodar a população
   sem melhorar só custa orçamento.

4. **Modelo inverso linear com ridge, por vizinhança.** Dentro de uma vizinhança a relação entre
   espaço de objetivos e espaço de decisão é próxima o bastante de linear para valer um modelo, e
   linear é o único tipo que este pacote ajusta sem dependência. O ridge não é detalhe: pontos de
   uma vizinhança ficam quase colineares justamente quando a busca vai bem, e sem ele o sistema é
   singular nesse momento. Sistema singular **levanta erro**, em vez de devolver um número que
   parece resposta.

5. **A reavaliação é a regra que distingue o método.** Quando o titular de um subproblema lidera a
   sua vizinhança e ainda tem menos sorteios que o teto, o turno é gasto nele. Só o líder vale um
   segundo sorteio: é o ponto que vai ser reportado, e é dele que um sorteio de sorte teria
   comprado a posição. O teto impede que o método gaste o orçamento comprando certeza sobre o que
   já sabe.

6. **A ablação é o mesmo método com a regra desligada**, e carrega outro nome no resultado. Uma
   ablação que reporta sob o mesmo nome do método é ilegível numa tabela.

7. **A semeadura não paga duas vezes pelo mesmo ponto.** Com menos pontos medidos que
   subproblemas, a semeadura percorre o catálogo em ciclo; entregar o mesmo ponto a um segundo
   subproblema é atribuição, não medição. Pagar de novo gastaria o orçamento antes de a busca
   começar.

8. **Tudo acontece sobre o conjunto medido.** O vetor que o modelo inverso produz é ancorado no
   ponto medido mais próximo, pelo mesmo caminho dos adaptadores (ADR 0013). Desde a
   [ADR 0044](0044-metodo-proposto-orcamento-e-escala.md), entre os menos lidos.

## Consequências

- O método é determinístico por semente e não lê a verdade de referência em nenhum ponto.
- A reavaliação consome orçamento que um método sem ruído gastaria explorando. Se a RQ2 estiver
  errada, essa troca aparece como desvantagem, e o estudo vai mostrar isso. É o risco honesto do
  trabalho.
- O modelo inverso é linear, sem dependência, dentro de vizinhança pequena e com o ridge sustentando o
  caso degenerado. Trocar por um modelo melhor é decisão nova, com ADR própria. Uma versão anterior deste
  texto dizia que ele era fraco perto do processo gaussiano do original. No código do IM-C-MOEA/D, esse
  processo usa núcleo linear, então os dois são lineares ([ADR 0041](0041-porte-do-im-c-moead.md)).
- A regra da semeadura não tem assinatura de caixa-preta além do caminho que a execução toma. O
  teste que a sustenta é esse, e a evidência diferencial mostra qual teste cai sem ela.

## Alternativas consideradas

1. **NSGA-II puro sobre o conjunto medido.** Rejeitada como proposta: é baseline, e com quatro
   objetivos perde resolução exatamente onde o problema é difícil.
2. **Soma ponderada em vez de Tchebycheff.** Rejeitada: não alcança frente não convexa.
3. **Restrição como penalidade.** Rejeitada, de novo (ADR 0002): a penalidade é mais um peso
   arbitrário.
4. **Reavaliar todo ponto um número fixo de vezes.** Rejeitada: gasta orçamento igual em pontos que
   não disputam nada; o líder é quem decide o resultado.
5. **Nunca reavaliar e confiar na média da população.** Rejeitada: é a ablação, e é justamente a
   hipótese que o estudo quer testar, não assumir.

## Sustentado por

- `src/mollm_bench/proposed.py`
- `tests/test_proposed.py`
- `docs/evidence/T09-red-differential.txt`
- `docs/protocolo.md`
