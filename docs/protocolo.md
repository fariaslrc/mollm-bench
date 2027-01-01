# Protocolo experimental

O protocolo é fixado **antes** da coleta. Mudá-lo depois de ver resultados é a forma mais comum de
produzir um artigo que não se sustenta, e a mais difícil de detectar na revisão.

Rótulo de evidência desta versão: **NÃO MEDIDO**. Nada abaixo foi executado ainda; o que existe é a
definição contra a qual os resultados serão produzidos.

## 1. Perguntas de pesquisa

O desenho abaixo foi fixado em 24/12/2026, antes de qualquer comparação, na
[ADR 0039](adr/0039-desenho-do-estudo.md).

**RQ2, a pergunta central.** Quanto cada método promete além do que entrega, por causa do ruído? É a diferença
entre a frente que o algoritmo *acredita* ter encontrado e a mesma frente lida pela média de referência.

**Hipótese da RQ2, escrita em 25/12/2026, antes dos dados.** A reavaliação do líder reduz o erro de crença do método
proposto e não aumenta a sua entrega. Ela nasceu de tabelas inventadas, e o critério que pode derrubá-la está na
seção 6 ([ADR 0047](adr/0047-o-que-a-reavaliacao-custa-e-rende.md)).

**RQ1, em apoio.** Métodos evolucionários, bayesianos e baseados em modelo inverso entregam frentes melhores
do que busca aleatória, sob orçamento fixo de avaliações, em um problema real, caro, restrito e ruidoso?

**RQ3, fora deste artigo.** A transferência de conhecimento entre tarefas fica para um trabalho próprio.

A RQ2 é o que distingue este trabalho de uma comparação de algoritmos a mais, e só é respondível porque a
suíte guarda as repetições.

## 2. Algoritmos comparados

| Grupo | Métodos | Situação em 24/12/2026 |
| --- | --- | --- |
| Referência trivial | busca aleatória, grade reduzida | implementados |
| Evolucionário clássico | NSGA-II, NSGA-III, SMS-EMOA | rodam pelo pymoo 0.6.2 ([ADR 0046](adr/0046-metodos-das-bibliotecas.md)) |
| Bayesiano | ParEGO, qNEHVI | rodam pelo BoTorch 0.19.0 ([ADR 0046](adr/0046-metodos-das-bibliotecas.md)) |
| Baseado em modelo inverso | IM-C-MOEA/D | implementado; porte conferido contra o original ([ADR 0041](adr/0041-porte-do-im-c-moead.md)) |
| Proposto | IM-C-MOEA/D adaptado a espaço misto, com reavaliação consciente de ruído | implementado |
| Ablação | o proposto com a reavaliação desligada | implementada |

São dez, o limite do pós-teste. Um método só entra depois de completar uma execução real com as restrições e o
orçamento do estudo.

Implementações de terceiros entram pela versão publicada da biblioteca, com a versão registrada no
resultado. Reimplementar baseline é fonte conhecida de viés a favor do método proposto. A exceção é o
IM-C-MOEA/D, que só existe em MATLAB: o porte recebe os sorteios gravados do original e precisa propor os
mesmos pontos.

Todos satisfazem o mesmo protocolo `Algorithm` de `src/mollm_bench/study.py`: recebem um oráculo
que conta, recusa além do orçamento e não dá caminho até a verdade de referência, e devolvem as
configurações em que acreditam. As de terceiros entram por adaptadores atrás do extra opcional
`solvers`, para que o pacote continue sem dependência de execução e o portão continue offline. Um
vetor proposto por um solver contínuo é ancorado no ponto medido mais próximo entre os menos lidos, regra
que vale para todos ([ADR 0045](adr/0045-uma-regra-para-pontos-ja-lidos.md)), e a versão da
biblioteca vai para o campo `version` de cada execução. O que cada método das bibliotecas usa, e o que
fica no valor padrão delas, está na tabela da [ADR 0046](adr/0046-metodos-das-bibliotecas.md). Busca aleatória e grade reduzida já estão
implementadas. O método proposto e a sua ablação estão em `src/mollm_bench/proposed.py`, com as escolhas na
[ADR 0015](adr/0015-metodo-proposto.md). Ele só relê uma configuração pela regra de reavaliação, e as suas
escolhas não dependem da unidade dos objetivos ([ADR 0044](adr/0044-metodo-proposto-orcamento-e-escala.md)).
As convenções estão nas ADRs
[0012](adr/0012-execucao-do-estudo.md) e [0013](adr/0013-adaptadores-de-solvers.md).

## 3. Orçamento e execuções

- **Orçamento:** 200 avaliações por execução, mais um regime curto de 50 para a análise de
  convergência inicial.
- **Execuções independentes:** 31 por par algoritmo e cenário, com sementes 1 a 31 fixadas. Numa
  semente, a mesma leitura da mesma configuração dá a mesma resposta a qualquer método, o que torna legítima a
  comparação pareada entre eles ([ADR 0052](adr/0052-todos-partem-do-mesmo-lugar.md)).
- **Começo:** os oito métodos que aprendem leem primeiro as mesmas 20 configurações, sorteadas da tabela pela semente. A
  grade percorre o catálogo em passos regulares, do tamanho que o orçamento pede.
- **Catálogo:** 144 pipelines, iguais para os três modelos, em um total de 432 configurações. É mais do que o
  dobro do orçamento, para que nenhum método leia mais da metade da tabela.
- **Ruído:** cada repetição usa sementes próprias. O catálogo usa as temperaturas 0, 0,3, 0,7 e 1,0.
  As três acima de zero passaram em um teste curto, com regra escrita antes dos dados
  ([ADR 0042](adr/0042-catalogo-e-ruido.md)).
- **Repetições:** 5 por configuração, cada uma com 50 perguntas e 2 sementes. A referência é a média das cinco e inclui
  o sorteio que o método viu. Por isso, o erro de crença que vem do erro de um único sorteio aparece reduzido a 80%, e o
  artigo declara essa redução.
- **Máquina:** a coleta de uma tarefa começa e termina no mesmo computador, porque a latência é dele. A primeira tarefa
  roda no PC_UFPE, e não na RTX 2060 do teste de ruído. O artigo informa as duas máquinas, e o programa exige os mesmos
  arquivos de modelo nas duas.
- **Modelos:** locais como base, e Gemini como verificação externa, em tabelas separadas.
- **Cenários:** `realtime`, `batch` e `low_budget`, com os limiares e a justificativa em
  [`problema.md`](problema.md) e na [ADR 0011](adr/0011-cenarios-nomeados.md). Um cenário que
  não exclui ninguém, ou exclui todo mundo, invalida qualquer conclusão sobre restrições, e a
  suíte avisa ao fim da coleta quando isso acontece. Aconteceu com o `batch` na primeira tarefa: ele fica, com os
  limites publicados antes da coleta, e o artigo o declara sem restrição ativa. Os cenários de uma tarefa se sobrepõem
  e não contam como confirmações independentes.
- **Tarefas:** no mínimo três, de famílias distintas (raciocínio, recuperação e geração de código),
  para que a conclusão não dependa de um domínio só. A primeira é o HotpotQA. O autor escolheu o FinQA e o MBPP para as
  outras duas, e um piloto com critério escrito antes pode reprová-las ([ADR 0054](adr/0054-finqa-e-mbpp.md)).

## 4. Métricas

| Métrica | Para que serve | Observação |
| --- | --- | --- |
| Hipervolume entregue, RQ1, **métrica principal** | qualidade global da frente anunciada, lida pela referência | fração do hipervolume da frente verdadeira da tabela; o ponto de referência fica 10% além do pior valor dela, e é gravado no release |
| IGD+ | proximidade e cobertura | distância até a frente verdadeira da tabela, com todos os objetivos na mesma escala |
| IGD+ de quem escolhe pelo anúncio | o erro de escolher pelos valores prometidos | IGD+ sob ruído, de Branke: cada ponto da frente verdadeira é um usuário, que escolhe pelo prometido e recebe o verdadeiro; escolha que estoura um limite não entrega nada ([ADR 0048](adr/0048-metrica-de-quem-escolhe-pelo-anuncio.md)) |
| Taxa de entrega viável | respeito às restrições | fração das execuções que anuncia ao menos uma solução viável na referência |
| Parcela de falsos viáveis | promessa que estoura um limite | fração das configurações anunciadas que a referência reprova; sem anúncio, fica indefinida |
| Orçamento até o alvo | custo para ser útil | avaliações até o método entregar, se parasse ali, 95% do hipervolume da frente verdadeira |
| Hipervolume acreditado | o que o algoritmo prometeu | descrito ao lado do entregue, nunca ranqueado |
| Erro de crença | efeito do ruído, RQ2 | hipervolume da frente reportada pelo algoritmo menos o hipervolume dessa mesma frente reavaliada contra a média de referência |
| Erro de crença sem a instabilidade | de onde vem o otimismo | a mesma conta com erro, custo e latência; sai sempre ao lado do anterior |

Como a suíte mede todas as configurações, a frente verdadeira de cada tabela é conhecida e não depende de quais
métodos foram comparados ([ADR 0043](adr/0043-analise-por-tarefa-e-cenario.md)).

O erro de crença é a métrica própria deste trabalho e precisa ser defendida no artigo: ela mede
otimismo, isto é, o quanto o algoritmo se deixou enganar por repetições favoráveis. O sinal importa:
positivo é otimismo, negativo é azar na amostragem.

Só a entrega é ranqueada: o que o algoritmo prometeu descreve o método, e a razão está na
[ADR 0037](adr/0037-vale-a-frente-anunciada.md). O cálculo está em `src/mollm_bench/metrics.py`, com as convenções fixadas na
[ADR 0010](adr/0010-metricas-do-estudo.md): todos os objetivos são de minimização, o hipervolume é
exato por fatiamento recursivo, um ponto que não supera a referência em todos os objetivos
contribui zero, o orçamento é contado em avaliações a partir de um e um alvo nunca atingido é
ausência, não o orçamento total. O orçamento é contado sobre o que o método entregaria, e não sobre os sorteios
que viu.

## 5. Análise estatística

- **Métrica principal:** hipervolume entregue com 200 avaliações. As demais são secundárias.
- Friedman em cada tarefa e em cada cenário, com as 31 sementes como blocos. Os nove testes principais são
  corrigidos por Holm, com α = 0,05. Enquanto faltarem tarefas, os testes que ainda não existem contam como se nada
  dissessem: o que for rejeitado agora continua rejeitado no fim.
- Pós-teste de Nemenyi, com diagrama de diferença crítica, só onde o teste corrigido rejeita. A rejeição diz que algum
  método difere de outro; quais, só os pares dizem.
- O erro de crença é descrito com a sua dispersão, sem ranking.
- Cada conclusão vale para a tabela medida. Entre tarefas, o artigo descreve se o resultado se repete.
- Tamanho de efeito Â12 de Vargha-Delaney para todo par destacado no texto, e só onde a métrica existe em todas as
  execuções do par.
- Nenhuma conclusão apoiada apenas em média; a dispersão entre as 31 execuções entra em toda tabela.

O cálculo está em `src/mollm_bench/analysis.py`, só com a biblioteca padrão, com as convenções das ADRs
[0020](adr/0020-analise-estatistica.md) e [0043](adr/0043-analise-por-tarefa-e-cenario.md): o bloco é a semente,
dentro de uma tarefa e um cenário, o posto é tomado dentro do bloco, empate reparte os postos que ocupa e a
estatística é corrigida para eles ([ADR 0038](adr/0038-friedman-com-correcao-de-empates.md)), a cauda qui-quadrado
é a gama incompleta regularizada presa às formas fechadas de um, dois e quatro graus de liberdade,
as constantes de Nemenyi são a tabela publicada de dois a dez tratamentos, e um desenho
desbalanceado é recusado em vez de remendado por média.

## 6. Ablações

1. Sem o modelo inverso, o único modelo do método: a proposta é a configuração atual, perturbada.
2. Com reavaliação desligada, para isolar o ganho do tratamento de ruído.
3. Com `f4` removido dos objetivos da busca, para medir o que a instabilidade como objetivo acrescenta.

Toda ablação remove exatamente um elemento. Evidência diferencial: se a versão sem o elemento vence,
o elemento não se justifica, e isso entra no artigo.

**O modelo inverso e a instabilidade são julgados pela entrega**, com o critério escrito em 31/12/2026, antes de abrir
qualquer resultado ([ADR 0053](adr/0053-as-ablacoes-que-faltavam.md)). Em cada tabela do desenho, compara-se o hipervolume
entregue com e sem o componente, com o mesmo teste e a mesma correção descritos abaixo, em uma família de nove para cada um.
Um componente não se justifica se for contrariado em alguma tabela ou se não for apoiado em nenhuma. Rodam fora dos dez
métodos, com `python -m mollm_bench.ablations`.

**A reavaliação é julgada pelo erro de crença, e não pela entrega.** É a única exceção à frase acima, decidida em
25/12/2026, antes dos dados. Se a versão sem ela entregar mais, o artigo relata essa diferença como o preço da regra.

- **Comparação:** o método proposto menos a versão sem reavaliação, com a mesma semente, em cada tarefa e cenário.
- **Teste:** permutação dos sinais das 31 diferenças, sobre a média, bilateral, com 10.000 sorteios. Os nove testes do
  erro de crença são corrigidos por Holm, com α = 0,05, em uma família separada da principal.
- **Em cada tabela, a hipótese** é apoiada se o erro de crença cai e o p corrigido fica abaixo de 0,05, é contrariada se
  ele sobe com o mesmo p, e fica sem resposta nos outros casos.
- **No conjunto, ela cai** se for contrariada em alguma tabela ou se não for apoiada em nenhuma. Nesse caso, a reavaliação
  não se justifica, e o artigo diz isso. Fora daí, o artigo informa em quantas das nove tabelas ela foi apoiada.
- **Só decide a tabela do desenho:** 200 avaliações e exatamente as sementes 1 a 31. As outras são descritas e não
  julgadas. Com menos de nove julgadas, a hipótese fica em aberto, salvo se alguma já a contraria
  ([ADR 0049](adr/0049-o-veredito-da-reavaliacao.md)).
- **A parte da entrega** é relatada com a diferença média e o intervalo de 95%, por 10.000 reamostras dos pares. Uma diferença que não se distingue de
  zero não prova que a entrega é igual.
- O erro de crença sem a instabilidade e o IGD+ de quem escolhe pelo anúncio saem ao lado e não decidem.

## 7. Ameaças à validade

- **Validade interna:** hiperparâmetros dos baselines. Mitigação: usar os valores recomendados pelos
  autores originais, declarados em tabela, sem ajuste a favor do método proposto. A exceção é o tamanho do
  começo: os métodos com população e os bayesianos partem de 20 pontos. As populações originais gastariam metade das
  200 avaliações, ou mais, antes de o método aprender algo. O IM-C-MOEA/D usa ainda 2 grupos.
- **Validade interna:** o IM-C-MOEA/D e o método proposto têm o mesmo autor. Mitigação: o porte é conferido
  contra o código publicado, e os parâmetros foram fixados antes de qualquer comparação.
- **Validade externa:** a suíte mede modelos de um momento específico. Mitigação: versionar o
  release da suíte e repetir a coleta em uma segunda geração de modelos antes da submissão.
- **Validade interna:** um solver contínuo compete sobre o conjunto medido, não sobre o espaço
  declarado, porque sua proposta é ancorada no ponto medido mais próximo. A limitação vale para
  todos os métodos igualmente, e precisa estar no artigo. Nenhum método relê um ponto por acidente, e o preço é
  que a proposta cai mais longe do vetor pedido à medida que a tabela é lida.
- **Validade de construto:** métricas automáticas de qualidade não são qualidade percebida.
  Mitigação: declarar isso como limitação e não extrapolar para afirmações sobre utilidade final.
- **Validade de construto:** o custo dos modelos locais é calculado a partir de uma tabela pública, e não pago.
  Mitigação: declarar a tabela, a data e a versão da suíte ([ADR 0040](adr/0040-custo-do-modelo-local.md)).
- **Reprodutibilidade:** toda figura e toda tabela do artigo saem de um script versionado; nenhum
  número é digitado à mão. O script é um comando:

  ```
  python -m mollm_bench.report <execucoes.jsonl> --release <release/> --out resultados/
  ```

  Ele escreve `tables.md` e as figuras em SVG. Recusa um release sem o ponto de referência do hipervolume, que
  `python -m mollm_bench.yardstick <release/>` grava, e recusa execuções que não foram feitas sobre ele. As
  convenções estão na
  [ADR 0021](adr/0021-figuras-em-svg-escritas-aqui.md): figura montada como objeto antes de virar
  arquivo, SVG escrito aqui para que duas versões difiram por um diff legível, formas em vez de
  cores, números em todo eixo, e métrica indefinida em alguma execução reportada com a sua
  dispersão mas nunca ranqueada. Um exemplo completo da saída está em
  [`docs/evidence/T10b-exemplo/`](evidence/T10b-exemplo/), anterior à
  [ADR 0037](adr/0037-vale-a-frente-anunciada.md); `python examples/study_report.py` gera o atual.
- **Leitura por quem tem outro teto:** os três cenários publicados fixam limites; quem lê o artigo
  costuma ter os seus. O explorador responde a isso em uma página só, sem rede e sem dependência:

  ```
  python -m mollm_bench.explorer <release/> --out explorador.html --scenario batch
  ```

  Mover um teto muda quem é viável e quem forma a frente. Todo estado é calculado em Python e
  embutido na página; o navegador não refaz conta nenhuma, de modo que viabilidade e dominância
  continuam tendo uma implementação só, a que o portão verifica. A escada de tetos é finita e cada
  degrau é um valor que foi medido, pelo mesmo motivo que `check_scenario` recusa um limite que não
  exclui ninguém. As decisões estão na
  [ADR 0023](adr/0023-explorador-com-estado-pre-computado.md), e um exemplo está em
  [`docs/evidence/T11-exemplo/`](evidence/T11-exemplo/).
- **Projeção:** toda figura de frente mostra dois dos quatro objetivos. A legenda do artigo precisa
  dizer quais, e que os outros dois estão escondidos ali.

## 8. Critério de parada do estudo

O estudo termina quando as duas perguntas têm resposta sustentada por evidência rotulada, mesmo que
a resposta seja negativa. Um resultado negativo bem medido continua sendo contribuição, e a
suíte continua sendo contribuição independentemente de qual algoritmo vence.
