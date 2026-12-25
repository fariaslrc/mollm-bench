# ADR 0046: como os cinco métodos das bibliotecas entram no estudo

- **Data:** 24/12/2026
- **Status:** regra escrita antes de comparar qualquer método. **Falta:** a implementação e a medição. Até aqui só foi
  medido o tempo do BoTorch; nenhum desempenho foi lido.

## Contexto

Faltam cinco dos dez métodos da [ADR 0039](0039-desenho-do-estudo.md): NSGA-II, NSGA-III e SMS-EMOA, do pymoo, e ParEGO
e qNEHVI, do BoTorch. A [ADR 0013](0013-adaptadores-de-solvers.md) decidiu que o contrato seria testado só com um solver
de mentira. Com a biblioteca instalada pela primeira vez, o adaptador do pymoo falhou na primeira chamada: a biblioteca
troca populações, e não listas de vetores. O teste passava porque o solver de mentira falava o formato que nós
imaginamos.

Os valores padrão também não servem a 200 avaliações. Com população 100, o NSGA-II teria duas gerações.

## Decisão

1. **Cada método roda pela biblioteca publicada**, com a versão exata no resultado. O que não estiver na tabela abaixo
   fica no valor padrão da biblioteca.
2. **Todos começam com 20 pontos**, o número de subproblemas do método proposto e a população do IM-C-MOEA/D
   ([ADR 0041](0041-porte-do-im-c-moead.md)). Nos do BoTorch, são os 20 primeiros pontos de uma sequência de Sobol.
3. **Todos aprendem com a configuração medida**, e não com o vetor pedido. Deixa de ser opção do adaptador.
4. **A regra dos pontos já lidos é a da [ADR 0045](0045-uma-regra-para-pontos-ja-lidos.md).** Os métodos do pymoo
   propõem um vetor, que cai na configuração menos lida mais próxima. Os do BoTorch avaliam a função de aquisição em
   todas as menos lidas e escolhem uma: não há vetor a ancorar.
5. **Cada execução cria um solver novo**, com a semente tirada do sorteio do algoritmo. A mesma semente repete a
   execução na mesma máquina. Entre máquinas, os métodos do BoTorch podem divergir no arredondamento.
6. **Um segundo comando testa os métodos com as bibliotecas de verdade.** O portão continua sem instalar nada. O módulo
   que fala com as bibliotecas cumpre o mesmo piso de cobertura, medido nesse comando.

| Método | O que é fixado aqui |
| --- | --- |
| NSGA-II | população 20 |
| NSGA-III | 20 direções de Das e Dennis (3 divisões), população 20 |
| SMS-EMOA | população 20, um filho por vez, como no artigo original; o padrão do pymoo é uma população inteira |
| ParEGO | `qLogNParEGO`, a única versão do BoTorch; pesos sorteados a cada passo |
| qNEHVI | `qNoisyExpectedHypervolumeImprovement`; ponto de referência inferido do que foi observado, a cada passo |

Para os dois métodos do BoTorch:

- **Modelo:** `MixedSingleTaskGP`, o da biblioteca para espaços mistos. Os parâmetros categóricos entram como
  categorias, sem ordem.
- **Ajuste:** um a cada avaliação, a partir do anterior, com teto de 50 iterações. São 180 ajustes por execução, e o que
  um não termina o seguinte continua.
- **Amostras:** 128, o padrão das funções de aquisição multiobjetivo da biblioteca.
- **Grandeza que não variou não é modelada.** Um limite que nunca se aplica, por exemplo, chega sempre como zero.
- **Limite sobre um objetivo já modelado usa o mesmo modelo.** A margem de latência é a latência menos uma constante.
- **Empate total.** Se nenhuma amostra vê melhora em ponto algum, a escolha é sorteada entre os menos lidos, em vez de
  seguir a ordem do catálogo.

O BoTorch recomenda a versão em log do qNEHVI por causa dos gradientes, que somem longe da frente. Aqui não há gradiente:
todas as configurações são avaliadas. No teste de tempo, as duas escolheram a mesma configuração nos dois pontos
comparados, e a versão em log levou cerca de dez vezes mais.

## A regra, escrita antes de medir

- **Entra no estudo o método que completar 200 avaliações** em duas situações: na tabela real da T06, nos três
  cenários, e em tabelas inventadas do tamanho do estudo. A real tem só 12 configurações, e por isso não basta.
- **Nas tabelas inventadas**, com 432 configurações, todos leem 200 distintas. Na real, as leituras se repartem por
  igual.
- **A mesma semente repete a execução**, leitura por leitura.
- **O desempenho nas tabelas inventadas é publicado seja qual for**, e nada na tabela acima muda por causa dele. Na
  tabela real, só se verifica se o método completa: o desempenho não é lido.

## Alternativas consideradas

1. **Reimplementar os cinco.** Rejeitada na ADR 0013, pelo viés a favor do método proposto.
2. **População padrão das bibliotecas.** Rejeitada: seriam duas gerações.
3. **Tratar os parâmetros categóricos como números no BoTorch.** Rejeitada: a ordem dos modelos e dos prompts é
   arbitrária, e a biblioteca tem um modelo próprio para isso.
4. **Propor em lotes no BoTorch, para gastar menos tempo.** Rejeitada: cada avaliação deixaria de usar o que as
   anteriores do lote ensinaram.
5. **Testar só com solvers de mentira.** Rejeitada: foi o que deixou o adaptador do pymoo quebrado passar.

## Sustentado por

- `src/mollm_bench/external.py`
- `src/mollm_bench/study.py`
