# ADR 0046: como os cinco métodos das bibliotecas entram no estudo

- **Data:** 24/12/2026
- **Status:** implementada em `src/mollm_bench/solvers.py`. A regra foi escrita antes de comparar qualquer método, e os
  cinco a cumpriram: entram no estudo. **Falta:** a coleta completa. Nada aqui é resultado com dados reais.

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
   *(Trocado pela [ADR 0052](0052-todos-partem-do-mesmo-lugar.md): todos começam pelas mesmas 20 configurações.)*
3. **Todos aprendem com a configuração medida**, e não com o vetor pedido. Deixa de ser opção do adaptador.
4. **A regra dos pontos já lidos é a da [ADR 0045](0045-uma-regra-para-pontos-ja-lidos.md).** Os métodos do pymoo
   propõem um vetor, que cai na configuração menos lida mais próxima. Os do BoTorch avaliam a função de aquisição em
   todas as menos lidas e escolhem uma: não há vetor a ancorar.
5. **Cada execução cria um solver novo**, com a semente tirada do sorteio do algoritmo. A mesma semente repete a
   execução na mesma máquina, o que só passou a valer para o NSGA-III com a [ADR 0052](0052-todos-partem-do-mesmo-lugar.md). Entre máquinas, os métodos do BoTorch podem divergir no arredondamento.
6. **Um segundo comando testa os métodos com as bibliotecas de verdade.** O portão continua sem instalar nada. O módulo
   que fala com as bibliotecas cumpre o mesmo piso de cobertura, medido nesse comando.

| Método | O que é fixado aqui |
| --- | --- |
| NSGA-II | população 20 |
| NSGA-III | 20 direções de Das e Dennis (3 divisões), população 20 |
| SMS-EMOA | população 20, um filho por vez, como no artigo original; o padrão do pymoo é uma população inteira |
| ParEGO | `qLogNParEGO`, a única versão do BoTorch; pesos sorteados a cada passo |
| qNEHVI | `qNoisyExpectedHypervolumeImprovement`, com a forma em log onde ela não distingue as opções; ponto de referência inferido do que foi observado, a cada passo |

Para os dois métodos do BoTorch:

- **Modelo:** `MixedSingleTaskGP`, o da biblioteca para espaços mistos. Os parâmetros categóricos entram como
  categorias, sem ordem.
- **Ajuste:** um a cada avaliação, a partir do anterior, com teto de 50 iterações. São 180 ajustes por execução, e o que
  um não termina o seguinte continua.
- **Amostras:** 128, o padrão das funções de aquisição multiobjetivo da biblioteca.
- **Grandeza que não variou não é modelada.** Um limite que nunca se aplica, por exemplo, chega sempre como zero.
- **Limite sobre um objetivo já modelado usa o mesmo modelo.** A margem de latência é a latência menos uma constante.
- **Empate no melhor valor** é sorteado entre as empatadas, em vez de seguir a ordem do catálogo.
- **Pontos já dominados** saem do conjunto de comparação da função de aquisição (`prune_baseline`), como a biblioteca
  recomenda. É o que deixa o tempo aceitável.

### A forma simples e a forma em log do qNEHVI

O BoTorch recomenda a forma em log por causa dos gradientes, que somem longe da frente. Aqui não há gradiente: todas as
configurações são avaliadas. Sobra um caso em que a forma simples falha: quando nenhuma amostra vê melhora, ela é zero
em todas as opções. A primeira versão desta ADR mandava sortear. **A regra mudou ainda em 24/12/2026, antes de ler
qualquer desempenho dos métodos do BoTorch:** nesse caso decide a forma em log, que continua distinguindo as opções. O
sorteio enfraqueceria um concorrente sem motivo.

A forma em log leva várias vezes mais tempo por passo. O critério para não usá-la sempre também foi escrito antes do fim
da comparação: **a forma simples fica se, em execuções inteiras, as duas escolherem a mesma configuração em todos os
passos comparados.** Se divergirem, vale a forma em log em todos os passos.

## A regra, escrita antes de medir

- **Entra no estudo o método que completar 200 avaliações** em duas situações: na tabela real da T06, nos três
  cenários, e em tabelas inventadas do tamanho do estudo. A real tem só 12 configurações, e por isso não basta.
- **Nas tabelas inventadas**, com 432 configurações, todos leem 200 distintas. Na real, as leituras se repartem por
  igual.
- **A mesma semente repete a execução**, leitura por leitura.
- **O desempenho nas tabelas inventadas é publicado seja qual for**, e nada na tabela acima muda por causa dele. Na
  tabela real, só se verifica se o método completa: o desempenho não é lido.

## O que foi medido

Os números e os comandos estão na [evidência](../evidence/T17b-metodos-das-bibliotecas.txt).

- **As duas formas do qNEHVI** escolheram a mesma configuração em 97 de 97 passos comparados, em seis execuções
  inteiras. Fica a forma simples. Ela foi zero em todas as opções em 86 de 1.080 passos, e neles decidiu a forma em log.
- **Tabela real da T06:** os cinco completaram as 200 avaliações nos três cenários, com as leituras repartidas por igual.
- **Tabelas inventadas de 432 configurações:** os cinco completaram as 200 avaliações, todas em configurações distintas.
- **Desempenho nas inventadas:** o método proposto entregou 0,982 da frente verdadeira, abaixo dos cinco (de 0,985, no
  NSGA-II, a 0,998, no qNEHVI). Sem a reavaliação, ele entregou 0,994. São seis execuções por método, pouco para
  ordenar diferenças de milésimos, mas o sinal não favorece o método proposto nem a sua reavaliação.
- **Unidade dos limites:** suspeitamos que somar segundos com taxas prejudicasse os concorrentes. Margens relativas ao
  limite não melhoraram a média de nenhum deles, e as margens ficaram como estavam.

## Consequências

- Os dez métodos da ADR 0039 rodam.
- **A vantagem do método proposto não pode ser suposta.** Se o quadro se repetir com dados reais, o artigo o relata, e a
  reavaliação não se justifica (protocolo, seção 6). Mudar o método por causa destes números seria uma decisão à parte,
  tomada e escrita antes da coleta completa.
- **O qNEHVI domina o tempo do estudo.** Uma execução levou de 35 a 66 minutos, com seis em paralelo. A essa média
  (44 minutos), as 279 execuções do desenho, 31 sementes em três tarefas e três cenários, somam cerca de 207 horas de
  processo. Com seis em paralelo, é um dia e meio nesta máquina. É estimativa, não medição.
- `solvers.py` fica fora da medição de cobertura do portão, que não instala nada. O mesmo piso vale no segundo comando,
  `scripts/solvers.sh`, que tem o seu próprio job na integração contínua.
- Entre máquinas, uma execução do BoTorch pode divergir no arredondamento. O que se publica é a história de cada uma.

## Limitações

- As tabelas inventadas são três, com dois limites e uma semente.
- As duas formas do qNEHVI foram comparadas a cada dez passos, e não em todos.
- Enquanto nada é viável, o BoTorch aconselha uma função de aquisição própria, `qLogProbabilityOfFeasibility`. Ela não é
  usada: nas tabelas inventadas, todas as execuções acharam uma configuração viável até a 18ª avaliação, ainda dentro
  dos 20 pontos iniciais.

## Alternativas consideradas

1. **Reimplementar os cinco.** Rejeitada na ADR 0013, pelo viés a favor do método proposto.
2. **População padrão das bibliotecas.** Rejeitada: seriam duas gerações.
3. **Tratar os parâmetros categóricos como números no BoTorch.** Rejeitada: a ordem dos modelos e dos prompts é
   arbitrária, e a biblioteca tem um modelo próprio para isso.
4. **Propor em lotes no BoTorch, para gastar menos tempo.** Rejeitada: cada avaliação deixaria de usar o que as
   anteriores do lote ensinaram.
5. **Testar só com solvers de mentira.** Rejeitada: foi o que deixou o adaptador do pymoo quebrado passar.

## Sustentado por

- `src/mollm_bench/solvers.py`
- `src/mollm_bench/external.py`
- `src/mollm_bench/study.py`
- `tests/test_solvers.py`
- `tests_solvers/test_libraries.py`
- `scripts/solvers.sh`
- `scripts/solvers-versions.txt`
- `scripts/check_coverage.py`
- `.github/workflows/gate.yml`
- `docs/evidence/T17b-red.txt`
- `docs/evidence/T17b-metodos-das-bibliotecas.txt`
- `docs/evidence/T17b-mutacoes.txt`
