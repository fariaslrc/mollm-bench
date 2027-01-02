<div align="center">
<img src="docs/img/banner.svg" width="100%" alt="MOLLM-Bench. Qual configuração de um pipeline de LLM escolher? Qualidade, custo, latência e estabilidade.">
</div>

# MOLLM-Bench

[![gate](https://github.com/fariaslrc/mollm-bench/actions/workflows/gate.yml/badge.svg)](https://github.com/fariaslrc/mollm-bench/actions/workflows/gate.yml)

[English](README.md) | **Português**

Escolher modelo, prompt, recuperação, temperatura e número de passos é decidir entre qualidade,
custo, latência e estabilidade. Com cinco modelos são 225.680 configurações distintas, e medir cada
uma custa dinheiro. O MOLLM-Bench trata essa escolha como otimização multiobjetivo cara, restrita e
ruidosa: mede uma vez com modelos reais, guarda cada repetição e deixa qualquer algoritmo de
busca ser avaliado depois, sem gastar com API.

> **Estado:** a suíte funciona de ponta a ponta e a primeira das três tarefas está medida. Há
> [resultados dessa tarefa](docs/resultados/README.md), e **as conclusões do estudo esperam as outras duas**. Veja [o que já foi medido](#o-que-já-foi-medido).

## Início rápido

Você precisa de Python 3.11 ou mais novo. Não há dependências, chave de API nem custo.

1. Baixe o repositório:

   ```sh
   git clone https://github.com/fariaslrc/mollm-bench.git
   cd mollm-bench
   ```

2. Rode `python examples/explorer_demo.py`. Ele imprime o caminho de uma página HTML.
3. Abra a página, mova os tetos de latência, falha e custo, e veja quais configurações continuam na
   frente de Pareto.

![Explorador da frente de Pareto: custo por mil execuções contra erro, com três tetos ajustáveis](docs/img/explorador-dados-ficticios.png)

*O explorador com os **dados fictícios** do exemplo. Marca cheia está na frente de Pareto; marca
vazia é viável, mas dominada.*

| Comando | Efeito |
| --- | --- |
| `python examples/explorer_demo.py` | Gera o explorador interativo |
| `python examples/offline_collection.py` | Faz uma coleta inteira, da medição ao release em disco |
| `python examples/study_report.py` | Roda um estudo inteiro, dos algoritmos às tabelas, figuras e testes estatísticos |
| `python scripts/experiments.py check` | Refaz os números publicados a partir dos dados brutos |
| `bash scripts/gate.sh` | Confere estilo, testes e cobertura mínima, como o CI. Antes: `pip install -e ".[dev]"` |

Os exemplos rodam sem rede e com números inventados, pelo mesmo código da coleta real. Para medir um
provedor de verdade, siga o [guia da coleta](docs/coleta.md).

## Arquitetura

```mermaid
flowchart LR
    A["Configuração<br/>modelo, prompt, busca"] --> B["① Coleta<br/>modelos reais, uma vez"]
    B --> C[("② Release<br/>todas as repetições")]
    C --> D["③ Oráculo<br/>sorteia uma repetição"]
    D <--> E["④ Algoritmo<br/>com orçamento fixo"]
    C --> F["Verdade de referência<br/>média das repetições"]
    E --> G["⑤ Avaliação<br/>métricas e estatística"]
    F --> G
```

1. **Coleta.** Executa cada configuração sobre as mesmas perguntas, com várias sementes e
   repetições. É a única etapa que gasta. [Comando](src/mollm_bench/cli.py) · [Provedor](src/mollm_bench/providers.py)
2. **Release.** Um diretório com o manifesto, que congela preços e condições, e todas as repetições.
   [Formato](src/mollm_bench/release.py)
3. **Oráculo.** Devolve uma repetição sorteada, com o ruído que um engenheiro veria, e conta o
   orçamento. [Estudo](src/mollm_bench/study.py)
4. **Algoritmo.** Decide o que medir e devolve as configurações em que acredita.
   [Método proposto](src/mollm_bench/proposed.py) · [Métodos de bibliotecas](src/mollm_bench/solvers.py) ·
   [Adaptadores](src/mollm_bench/external.py)
5. **Avaliação.** Compara o que o algoritmo acredita com a média de todas as repetições. É assim que
   se mede o quanto ele **se deixou enganar pelo ruído**. [Métricas](src/mollm_bench/metrics.py) ·
   [Estatística](src/mollm_bench/analysis.py)

### Objetivos e cenários

Cada configuração tem quatro objetivos, todos de minimização: erro, custo por mil execuções,
latência p95 e instabilidade entre sementes. Três cenários fixam os limites:

| Cenário | Latência p95 | Taxa de falha | Custo por mil |
| --- | --- | --- | --- |
| `realtime` | até 2 s | até 2% | sem limite |
| `batch` | até 30 s | até 5% | sem limite |
| `low_budget` | até 30 s | até 5% | até USD 1 |

A formalização completa está em [docs/problema.md](docs/problema.md).

## O que torna a medição confiável

Cada garantia aponta para o código que a cumpre, o teste que a protege e a decisão que a explica.

| Garantia | Objetivo | Como funciona | Código · Teste · Decisão |
| --- | --- | --- | --- |
| **Simulação por padrão** | Não gastar sem querer | Sem `--yes`, o comando só mostra o plano e o custo estimado. | [código](src/mollm_bench/cli.py) · [teste](tests/test_cli.py) · [ADR 0008](docs/adr/0008-comando-de-coleta.md) |
| **Teto de gasto** | Limitar cada execução | Atingido o limite em dólares, a coleta para e preserva as repetições concluídas. | [código](src/mollm_bench/providers.py) · [teste](tests/test_cli.py) · [ADR 0007](docs/adr/0007-gerador-teto-de-gasto-e-repeticao.md) |
| **Trava de condições** | Não misturar medições | A retomada é recusada se mudarem modelos, preços, perguntas, sementes, limite de resposta ou versão da suíte. | [código](src/mollm_bench/release.py) · [teste](tests/test_cli.py) · [ADR 0027](docs/adr/0027-retomada-so-nas-mesmas-condicoes.md) |
| **Gravação por repetição** | Perder pouco em uma queda | Cada repetição é salva ao terminar. Só a que estava em andamento se perde. | [código](src/mollm_bench/release.py) · [teste](tests/test_cli.py) · [ADR 0028](docs/adr/0028-cada-repeticao-e-gravada-ao-terminar.md) |
| **Recusa não é falha** | Não culpar o modelo pelo provedor | Cota esgotada, sobrecarga, espera estourada e conexão derrubada param a coleta e não entram como erro do modelo. | [código](src/mollm_bench/providers.py) · [teste](tests/test_providers.py) · [ADR 0017](docs/adr/0017-recusa-do-provedor-nao-e-falha-do-modelo.md) |
| **Verdade escondida** | Avaliar sem vazamento | O algoritmo só recebe repetições sorteadas. A média de referência fica fora do alcance do oráculo. | [código](src/mollm_bench/study.py) · [teste](tests/test_study.py) · [ADR 0012](docs/adr/0012-execucao-do-estudo.md) |
| **Vale o que foi entregue** | Não premiar promessa | O algoritmo é ranqueado pela frente que anunciou, lida pela média de referência e sob os mesmos limites. | [código](src/mollm_bench/study.py) · [teste](tests/test_delivered.py) · [ADR 0037](docs/adr/0037-vale-a-frente-anunciada.md) |
| **Mesmo ruído para todos** | Comparar em pares | Na mesma semente, dois algoritmos que medem o mesmo ponto encontram o mesmo ruído. | [código](src/mollm_bench/study.py) · [teste](tests/test_study.py) · [ADR 0012](docs/adr/0012-execucao-do-estudo.md) |
| **Repetir é decisão** | Não gastar orçamento por acidente | Uma proposta cai entre as configurações menos lidas. Só relê um ponto quem tem uma regra para isso. | [código](src/mollm_bench/study.py) · [teste](tests/test_external.py) · [ADR 0045](docs/adr/0045-uma-regra-para-pontos-ja-lidos.md) |
| **Cenário conferido** | Restrição que restringe | Ao fim da coleta, a suíte avisa se um cenário aceita ou recusa todas as configurações. | [código](src/mollm_bench/scenarios.py) · [teste](tests/test_scenarios.py) · [ADR 0011](docs/adr/0011-cenarios-nomeados.md) |
| **Estatística conferida** | Não errar na conta | Friedman, Holm, Nemenyi e tamanho de efeito são testados contra valores conhecidos. | [código](src/mollm_bench/analysis.py) · [teste](tests/test_analysis.py) · [ADR 0020](docs/adr/0020-analise-estatistica.md) |
| **Régua fora da disputa** | Não medir um método pelos outros | O ponto de referência e a frente verdadeira saem do release, antes de qualquer execução. | [código](src/mollm_bench/yardstick.py) · [teste](tests/test_yardstick.py) · [ADR 0043](docs/adr/0043-analise-por-tarefa-e-cenario.md) |
| **Nada digitado à mão** | Rastrear cada número | As tabelas e figuras do estudo saem de um comando, a partir dos resultados gravados. | [código](src/mollm_bench/report.py) · [teste](tests/test_report.py) · [ADR 0021](docs/adr/0021-figuras-em-svg-escritas-aqui.md) |

## Avalie o seu algoritmo

Um algoritmo é uma classe com nome, versão e um método `search`. Ele gasta o orçamento no oráculo e
devolve as configurações em que acredita. Da raiz do repositório, depois de `pip install -e .`:

```python
import sys

sys.path.insert(0, "examples")
from study_report import build_problem  # um mundo fictício, para começar

from mollm_bench.scenarios import SCENARIOS_V1
from mollm_bench.study import RandomSearch, run
from mollm_bench.yardstick import yardstick_of


class LookTwice:
    """Olha metade das configurações, duas vezes cada, em vez de muitas uma vez só."""

    name = "look_twice"
    version = "1"

    def search(self, oracle):
        chosen = oracle.rng.sample(oracle.candidates, oracle.budget // 2)
        for config in chosen * 2:
            oracle.evaluate(config)
        return chosen


problem = build_problem(SCENARIOS_V1["realtime"])
ruler = yardstick_of(problem)
for algorithm in (RandomSearch(), LookTwice()):
    runs = [run(algorithm, problem, budget=8, seed=seed) for seed in range(1, 1001)]
    errors = [abs(ruler.share(one.believed) - ruler.share(one.truth)) for one in runs]
    print(algorithm.name, round(sum(errors) / len(errors), 2))
```

```text
random_search 0.49
look_twice 0.15
```

O número é o **erro de crença** médio, em módulo: a distância entre a frente que o método acredita
ter encontrado e o que ela vale de verdade, como parte do máximo que a tabela permite. Neste mundo
fictício, em que uma única configuração é a melhor em tudo, repetir a medição reduz o engano de 49%
para 15%. Se isso vale com dados reais é uma das perguntas do estudo.

Se o seu algoritmo propõe vetores, encaixe-os em `oracle.least_read()`, como fazem os métodos do estudo
que propõem vetores: são as configurações que a execução leu menos vezes.

## O que já foi medido

| Parte | Estado |
| --- | --- |
| Espaço de busca, problema tabular e cenários | pronto |
| Primeira tarefa, HotpotQA | medida por inteiro, com fim em 31/12/2026: 432 configurações de três modelos locais, 50 perguntas, 2 sementes e 5 repetições, em 216.000 tentativas com todas as respostas guardadas ([`hotpotqa-01`](releases/README.md)) |
| Comparação dos dez métodos | feita na primeira tarefa: 1.860 execuções, com 31 sementes. O primeiro colocado muda a cada cenário ([resultados](docs/resultados/README.md)) |
| Coleta retomável, com teto de gasto | pronta e usada contra um provedor real |
| Métricas, testes estatísticos, tabelas e figuras | prontos, conferidos contra valores conhecidos |
| Método proposto | supera a busca aleatória e a grade nos três cenários, e **não se distingue** de ParEGO, qNEHVI, NSGA-II, NSGA-III e SMS-EMOA com 200 avaliações. Com 50, regime que só descreve, ParEGO e qNEHVI ficam à frente ([resultados](docs/resultados/README.md)) |
| Ablações do método proposto | medidas na primeira tarefa: o modelo inverso ajuda nos três cenários; a instabilidade como objetivo e a reavaliação seguem sem resposta. Pela regra do estudo, as três questões ficam em aberto até a medição das outras tarefas ([ablações](docs/resultados/hotpotqa-01-ablacoes.md)) |
| IM-C-MOEA/D, o método de origem | portado do MATLAB e conferido: propõe os mesmos pontos do código publicado ([ADR 0041](docs/adr/0041-porte-do-im-c-moead.md)) |
| NSGA-II, NSGA-III, SMS-EMOA, ParEGO e qNEHVI | rodam pelas bibliotecas publicadas, pymoo e BoTorch, e completam o orçamento do estudo ([ADR 0046](docs/adr/0046-metodos-das-bibliotecas.md)) |
| Efeito do prompt de resposta curta | medido em três modelos locais: F1 de 0,274 para 0,459 em 60 perguntas ([experimento T02](experiments/README.md)) |
| Raciocínio escrito antes da resposta (`cot`) | medido em três modelos locais: presente em 99% a 100% das tentativas, contra 0% a 11% na versão anterior ([experimento T03](experiments/README.md)) |
| Respostas que não terminam | observadas em um modelo local: 25 de 665 chamadas repetiam trechos sem fim; a suíte agora limita a resposta e conta o corte como falha ([experimento T04](experiments/README.md)) |
| Redação do `cot` diante dessa repetição | mantida: no modelo que se repetia, 4 falhas em 600 tentativas, contra 1 em 600 do `zero_shot` ([experimento T05](experiments/README.md)) |
| Coleta que guarda todas as respostas | conferida em três modelos locais: 480 tentativas, com uma interrupção proposital, e nenhuma perdida ([experimento T06](experiments/README.md)) |
| Piloto com dois modelos hospedados | terminado em 02/01/2027, com 2.160 tentativas; é da fase inicial e não entra no artigo ([números](docs/piloto.md#o-que-o-piloto-mostrou)) |
| Segunda e terceira tarefas, FinQA e MBPP | piloto coletado em 02/01/2027; as duas passaram no critério escrito antes dos dados; faltam as coletas completas ([ADR 0054](docs/adr/0054-finqa-e-mbpp.md)) |
| Artigo | em redação: a seção de resultados da primeira tarefa está escrita; faltam a discussão e a conclusão ([rascunho](paper)) |

A suíte guarda cada repetição porque a mesma configuração não erra sempre o mesmo. Na coleta completa, em
temperatura 0, o erro mudou entre as 5 repetições em 48 de 96 configurações
([evidência](docs/evidence/T15c-coleta-completa.txt)).

<details>
<summary>Limites do que está sendo medido</summary>

- **Uma tarefa de três:** os três cenários usam a mesma tabela de medições e não são confirmações
  independentes uns dos outros.
- **Modelos:** `qwen2.5:3b`, `qwen2.5:7b` e `llama3.1:8b`, abertos e executados localmente. Nenhum
  modelo maior ou comercial entrou na comparação.
- **Custo:** é calculado pelo tamanho do modelo, e não pago
  ([ADR 0040](docs/adr/0040-custo-do-modelo-local.md)).
- **Latência:** foi medida em uma única máquina, com uma RTX 3060, e não representa a de um serviço
  hospedado.
- **Cenários:** das 432 configurações, cabem nos limites 432 no `batch`, 395 no `low_budget` e 259 no
  `realtime`. O `batch`, portanto, não restringe nada nesta tarefa, e os limites não mudam depois de ver
  os dados ([ADR 0052](docs/adr/0052-todos-partem-do-mesmo-lugar.md)).
- **Orçamento:** 200 avaliações são quase metade da tabela, o que deixa pouco espaço para separar os
  métodos.

</details>

## Repositório

| Caminho | O que há ali |
| --- | --- |
| [`src/mollm_bench/`](src/mollm_bench) | A suíte, só com a biblioteca padrão do Python |
| [`examples/`](examples) | Demonstrações sem rede, com dados fictícios |
| [`tests/`](tests) | Um arquivo de teste por módulo, mais os testes da estrutura e deste README |
| [`tests_solvers/`](tests_solvers) | Os métodos das bibliotecas contra as bibliotecas de verdade, em um [comando à parte](CONTRIBUTING.md) |
| [`releases/`](releases) | Medições gravadas com modelos reais. A `hotpotqa-01` é a coleta completa; as outras são ensaios, calibrações e conferências |
| [`experiments/`](experiments/README.md) | Experimentos como rodaram, com programa, instruções e saídas brutas |
| [`docs/adr/`](docs/adr) | Cada decisão, com as alternativas rejeitadas e o motivo |
| [`docs/evidence/`](docs/evidence) | Saídas guardadas que sustentam as alegações |
| [`paper/`](paper) | O artigo em preparação |

| Documento | O que responde |
| --- | --- |
| [docs/problema.md](docs/problema.md) | Como o problema é formalizado: espaço, objetivos, restrições e ruído |
| [docs/protocolo.md](docs/protocolo.md) | Como o estudo será feito: perguntas, algoritmos, métricas e estatística |
| [docs/coleta.md](docs/coleta.md) | O que a coleta garante, e o formato do release |
| [docs/piloto.md](docs/piloto.md) | O plano da coleta piloto, com calibração e custos |
| [docs/reproducibilidade.md](docs/reproducibilidade.md) | De onde vem cada número, como conferir e como repetir |
| [docs/ensaio.md](docs/ensaio.md) | O roteiro da primeira execução contra um provedor |
| [WORKPLAN.md](WORKPLAN.md) | Tarefas, prazos e periódicos alvo |

## Como contribuir

Cada mudança trata de um assunto, começa por um teste que falha e termina com o portão aprovado. O
[guia de contribuição](CONTRIBUTING.md) descreve o fluxo, e o [CI](.github/workflows/gate.yml) roda o
mesmo comando que você roda localmente.

Os documentos estão em português. Código, commits e mensagens de ferramenta estão em inglês.

## Autor e licença

Lucas Rodolfo Celestino de Farias ([@fariaslrc](https://github.com/fariaslrc)).

O código está sob a [licença MIT](LICENSE). O HotpotQA, usado na coleta, tem licença própria
(CC BY-SA 4.0) e não é distribuído aqui.
