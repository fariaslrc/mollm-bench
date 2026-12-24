# Protocolo experimental

O protocolo é fixado **antes** da coleta. Mudá-lo depois de ver resultados é a forma mais comum de
produzir um artigo que não se sustenta, e a mais difícil de detectar na revisão.

Rótulo de evidência desta versão: **NÃO MEDIDO**. Nada abaixo foi executado ainda; o que existe é a
definição contra a qual os resultados serão produzidos.

## 1. Pergunta de pesquisa

**RQ1.** Algoritmos evolucionários multiobjetivo assistidos por modelo substituto encontram frentes
melhores do que busca aleatória e do que otimização bayesiana multiobjetivo, sob orçamento fixo de
avaliações, em um problema real, caro, restrito e ruidoso?

**RQ2.** Quanto o ruído degrada cada método, medido como a distância entre a frente que o algoritmo
*acredita* ter encontrado e a frente avaliada contra a verdade de referência?

**RQ3.** A modelagem inversa com preservação topológica transfere conhecimento entre tarefas da
suíte, reduzindo o orçamento necessário em uma tarefa nunca vista?

RQ2 e RQ3 são o que distingue este trabalho de uma comparação de algoritmos a mais. RQ2 só é
respondível porque a suíte guarda as repetições; RQ3 é a ponte direta com a tese e com o pós-doc.

## 2. Algoritmos comparados

| Grupo | Métodos |
| --- | --- |
| Referência trivial | busca aleatória, busca em grade reduzida |
| Evolucionário clássico | NSGA-II, NSGA-III, MOEA/D, SMS-EMOA |
| Bayesiano | ParEGO, qEHVI |
| Assistido por substituto | SO-SA-NSDE |
| Baseado em modelo inverso | IM-MOEA/D, IM-C-MOEA/D |
| Adaptação de pesos | MOEA/D-UR |
| Proposto | IM-C-MOEA/D adaptado a espaço misto, com reavaliação consciente de ruído |
| Ablação | o proposto com a reavaliação desligada |

Implementações de terceiros entram pela versão publicada da biblioteca, com a versão registrada no
resultado. Reimplementar baseline é fonte conhecida de viés a favor do método proposto.

Todos satisfazem o mesmo protocolo `Algorithm` de `src/mollm_bench/study.py`: recebem um oráculo
que conta, recusa além do orçamento e não dá caminho até a verdade de referência, e devolvem as
configurações em que acreditam. As de terceiros entram por adaptadores atrás do extra opcional
`solvers`, para que o pacote continue sem dependência de execução e o portão continue offline. Um
vetor proposto por um solver contínuo é ancorado no ponto medido mais próximo, e a versão da
biblioteca vai para o campo `version` de cada execução. Busca aleatória e grade reduzida já estão
implementadas. O método proposto e a sua ablação estão em `src/mollm_bench/proposed.py`, com as escolhas na
[ADR 0015](adr/0015-metodo-proposto.md). As convenções estão nas ADRs
[0012](adr/0012-execucao-do-estudo.md) e [0013](adr/0013-adaptadores-de-solvers.md).

## 3. Orçamento e execuções

- **Orçamento:** 200 avaliações por execução, mais um regime curto de 50 para a análise de
  convergência inicial.
- **Execuções independentes:** 31 por par algoritmo e cenário, com sementes 1 a 31 fixadas. Numa
  semente, todos os métodos encontram o mesmo ruído, o que torna legítima a comparação pareada
  entre eles.
- **Cenários:** `realtime`, `batch` e `low_budget`, com os limiares e a justificativa em
  [`problema.md`](problema.md) e na [ADR 0011](adr/0011-cenarios-nomeados.md). Um cenário que
  não exclui ninguém, ou exclui todo mundo, invalida qualquer conclusão sobre restrições, e a
  suíte avisa ao fim da coleta quando isso acontece.
- **Tarefas:** no mínimo três, de famílias distintas (raciocínio, recuperação e geração de código),
  para que a conclusão não dependa de um domínio só.

## 4. Métricas

| Métrica | Para que serve | Observação |
| --- | --- | --- |
| Hipervolume entregue, RQ1 | qualidade global da frente anunciada, lida pela referência | ponto de referência fixado pelo nadir da união de todas as frentes, documentado no release |
| IGD+ | proximidade e cobertura | referência é a melhor frente conhecida, união dos não dominados de todos os métodos |
| Taxa de entrega viável | respeito às restrições | fração das execuções que anuncia ao menos uma solução viável na referência |
| Parcela de falsos viáveis | promessa que estoura um limite | fração das configurações anunciadas que a referência reprova; sem anúncio, fica indefinida |
| Orçamento até o alvo | custo para ser útil | avaliações até atingir 95% do hipervolume final da melhor frente conhecida |
| Hipervolume acreditado | o que o algoritmo prometeu | descrito ao lado do entregue, nunca ranqueado |
| Erro de crença | efeito do ruído, RQ2 | hipervolume da frente reportada pelo algoritmo menos o hipervolume dessa mesma frente reavaliada contra a média de referência |

A última linha é a métrica própria deste trabalho e precisa ser defendida no artigo: ela mede
otimismo, isto é, o quanto o algoritmo se deixou enganar por repetições favoráveis. O sinal importa:
positivo é otimismo, negativo é azar na amostragem.

Só a entrega é ranqueada: o que o algoritmo prometeu descreve o método, e a razão está na
[ADR 0037](adr/0037-vale-a-frente-anunciada.md). O cálculo está em `src/mollm_bench/metrics.py`, com as convenções fixadas na
[ADR 0010](adr/0010-metricas-do-estudo.md): todos os objetivos são de minimização, o hipervolume é
exato por fatiamento recursivo, um ponto que não supera a referência em todos os objetivos
contribui zero, o orçamento é contado em avaliações a partir de um e um alvo nunca atingido é
ausência, não o orçamento total.

## 5. Análise estatística

- Friedman sobre os postos médios por execução, com α = 0,05.
- Pós-teste de Nemenyi, com diagrama de diferença crítica.
- Tamanho de efeito Â12 de Vargha-Delaney para todo par destacado no texto.
- Nenhuma conclusão apoiada apenas em média; a dispersão entre as 31 execuções entra em toda tabela.

As quatro estão implementadas em `src/mollm_bench/analysis.py`, só com a biblioteca padrão, com as
convenções fixadas na [ADR 0020](adr/0020-analise-estatistica.md): o bloco é o par cenário e
semente, o posto é tomado dentro do bloco, empate reparte os postos que ocupa e a
estatística é corrigida para eles ([ADR 0038](adr/0038-friedman-com-correcao-de-empates.md)), a cauda qui-quadrado
é a gama incompleta regularizada presa às formas fechadas de um, dois e quatro graus de liberdade,
as constantes de Nemenyi são a tabela publicada de dois a dez tratamentos, e um desenho
desbalanceado é recusado em vez de remendado por média.

## 6. Ablações

1. Sem o modelo substituto, mantendo o restante.
2. Sem a modelagem inversa, mantendo o substituto.
3. Com reavaliação desligada, para isolar o ganho do tratamento de ruído.
4. Com `f4` removido dos objetivos, para medir o que a instabilidade como objetivo acrescenta.

Toda ablação remove exatamente um elemento. Evidência diferencial: se a versão sem o elemento vence,
o elemento não se justifica, e isso entra no artigo.

## 7. Ameaças à validade

- **Validade interna:** hiperparâmetros dos baselines. Mitigação: usar os valores recomendados pelos
  autores originais, declarados em tabela, sem ajuste a favor do método proposto.
- **Validade externa:** a suíte mede modelos de um momento específico. Mitigação: versionar o
  release da suíte e repetir a coleta em uma segunda geração de modelos antes da submissão.
- **Validade interna:** um solver contínuo compete sobre o conjunto medido, não sobre o espaço
  declarado, porque sua proposta é ancorada no ponto medido mais próximo. A limitação vale para
  todos os métodos igualmente, e precisa estar no artigo.
- **Validade de construto:** métricas automáticas de qualidade não são qualidade percebida.
  Mitigação: declarar isso como limitação e não extrapolar para afirmações sobre utilidade final.
- **Reprodutibilidade:** toda figura e toda tabela do artigo saem de um script versionado; nenhum
  número é digitado à mão. O script é um comando:

  ```
  python -m mollm_bench.report <execucoes.jsonl> --out resultados/ --reference 1.0 60.0 10.0 1.0
  ```

  Ele escreve `tables.md` e as figuras em SVG, e recusa rodar sem o ponto de referência do
  hipervolume, que pertence ao release. As convenções estão na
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

O estudo termina quando as três perguntas têm resposta sustentada por evidência rotulada, mesmo que
a resposta seja negativa. Um resultado negativo bem medido em RQ3 continua sendo contribuição, e a
suíte continua sendo contribuição independentemente de qual algoritmo vence.
