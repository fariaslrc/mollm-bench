# MOLLM-Bench

[![gate](https://github.com/fariaslrc/mollm-bench/actions/workflows/gate.yml/badge.svg)](https://github.com/fariaslrc/mollm-bench/actions/workflows/gate.yml)

**Português** | [English](README.en.md)

**Qual configuração de um pipeline de LLM escolher, quando qualidade, custo, latência e estabilidade
puxam para lados diferentes?**

Modelo, prompt, recuperação, temperatura, número de passos: são 225.680 combinações distintas com
cinco modelos, e medir cada uma custa dinheiro. O MOLLM-Bench trata essa escolha como otimização
multiobjetivo cara, restrita e ruidosa. A suíte mede uma vez contra um provedor real, guarda cada
repetição em disco e deixa qualquer algoritmo de busca ser avaliado depois, sem gastar com API.

![Explorador da frente de Pareto: custo por mil execuções contra erro, com três tetos ajustáveis](docs/img/explorador-dados-ficticios.png)

*O explorador interativo, com **dados fictícios** do exemplo. Marca cheia está na frente de Pareto;
marca vazia é viável, mas dominada.*

## Experimente em um minuto

Precisa só de Python 3.11 ou mais novo. Não há dependências, chave nem custo.

```
git clone https://github.com/fariaslrc/mollm-bench.git
cd mollm-bench
python examples/explorer_demo.py
```

O comando imprime o caminho de uma página HTML. Abra-a, mova os tetos de latência, falha e custo, e
veja quais configurações continuam na frente. Há outros dois exemplos, também sem rede:

| Comando | O que mostra |
| --- | --- |
| `python examples/offline_collection.py` | uma coleta inteira, da medição ao release em disco |
| `python examples/study_report.py` | um estudo inteiro, dos algoritmos às tabelas, figuras e testes estatísticos |

Os números dos exemplos são inventados. O código por onde eles passam é o mesmo da coleta real.

## Como funciona

```mermaid
flowchart LR
    A["Configuração<br/>modelo, prompt, busca..."] --> B["Coleta<br/>provedor real, uma vez"]
    B --> C[("Release<br/>todas as repetições")]
    C --> D["Oráculo<br/>sorteia uma repetição"]
    D <--> E["Algoritmo<br/>com orçamento fixo"]
    C --> F["Verdade de referência<br/>média das repetições"]
    E --> G["Avaliação<br/>e estatística"]
    F --> G
```

O algoritmo vê uma repetição sorteada, com o ruído que um engenheiro veria. A média de todas elas
fica escondida e só entra na avaliação. É isso que permite medir o quanto um método **se deixou
enganar pelo ruído**, e não apenas o quanto a sua frente parece boa.

Cada configuração tem quatro objetivos, todos de minimização: erro, custo por mil execuções,
latência p95 e instabilidade entre sementes. Três cenários fixam os limites:

| Cenário | Latência p95 | Taxa de falha | Custo por mil |
| --- | --- | --- | --- |
| `realtime` | até 2 s | até 2% | sem limite |
| `batch` | até 30 s | até 5% | sem limite |
| `low_budget` | até 30 s | até 5% | até USD 1 |

## Avalie o seu algoritmo

Um algoritmo é uma classe com nome, versão e um método `search`. Ele gasta o orçamento no oráculo e
devolve as configurações em que acredita. Da raiz do repositório, com `pip install -e .`:

```python
import sys

sys.path.insert(0, "examples")
from study_report import REFERENCE, build_problem  # um mundo fictício, para começar

from mollm_bench.scenarios import SCENARIOS_V1
from mollm_bench.study import RandomSearch, run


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
for algorithm in (RandomSearch(), LookTwice()):
    runs = [run(algorithm, problem, budget=8, seed=seed) for seed in range(1, 32)]
    errors = [abs(result.belief_error(REFERENCE)) for result in runs]
    print(algorithm.name, round(sum(errors) / len(errors), 2))
```

```
random_search 7.23
look_twice 3.28
```

O número é o **erro de crença** médio, em módulo: a distância entre a frente que o método acredita ter
encontrado e o que ela vale de verdade. Neste mundo fictício, repetir a medição reduz o engano pela
metade. Saber se isso vale com dados reais é uma das perguntas do estudo.

## Em que pé está

| Parte | Estado |
| --- | --- |
| Espaço de busca, problema tabular e cenários | pronto |
| Coleta retomável, com teto de gasto | pronta e testada contra um provedor real, em ensaios pequenos |
| Métricas, testes estatísticos, tabelas e figuras | prontos, conferidos contra valores conhecidos |
| Método proposto e a sua ablação | implementados, **sem resultado medido** |
| Coleta piloto com o HotpotQA | em preparação: [plano e custos](docs/piloto.md) |
| Estudo comparativo e artigo | a fazer |

**Ainda não há resultado para citar.** Os ensaios já feitos têm cinco perguntas por configuração e
servem para achar defeito, não para comparar modelos. Os números entram aqui quando o piloto rodar.

## O que sustenta o código

- **Sem dependências de execução.** Do cálculo de hipervolume aos testes de Friedman e Nemenyi, só a
  biblioteca padrão do Python.
- **Nada gasta por acidente.** A coleta só simula, a menos que receba `--yes`, e respeita um teto em
  dólares.
- **Uma coleta interrompida continua de onde parou**, e se recusa a misturar medições feitas em
  condições diferentes.
- **Cada decisão tem registro** em [docs/adr/](docs/adr/), com as alternativas rejeitadas e o motivo.
- **Cada alegação tem rótulo:** provado, observado ou não medido.

Um comando confere estilo, testes e cobertura mínima, e é o mesmo que o CI roda:

```
pip install -e ".[dev]"
bash scripts/gate.sh
```

## Para ir mais fundo

| Documento | O que responde |
| --- | --- |
| [docs/problema.md](docs/problema.md) | Como o problema é formalizado: espaço, objetivos, restrições e ruído |
| [docs/protocolo.md](docs/protocolo.md) | Como o estudo será feito: perguntas, algoritmos, métricas e estatística |
| [docs/coleta.md](docs/coleta.md) | O que a coleta garante, e o formato do release |
| [docs/piloto.md](docs/piloto.md) | O plano da primeira coleta com dados reais, com custos |
| [docs/ensaio.md](docs/ensaio.md) | O roteiro da primeira execução contra um provedor |
| [paper/](paper/) | O artigo em preparação, produzido com uma ferramenta própria, o Papernization ([ADR 0024](docs/adr/0024-o-artigo-mora-aqui-e-sai-do-papernization.md)) |
| [WORKPLAN.md](WORKPLAN.md) | Tarefas, prazos e periódicos alvo |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Como contribuir e o que o portão verifica |

## Autor

Lucas Rodolfo Celestino de Farias ([@fariaslrc](https://github.com/fariaslrc)).

O código está sob a [licença MIT](LICENSE). O HotpotQA, usado na coleta, tem licença própria
(CC BY-SA 4.0) e não é distribuído aqui.

Os documentos estão em português. Código, commits e mensagens de ferramenta estão em inglês.
