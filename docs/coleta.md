# Coleta

Este documento é o contrato da coleta: o que o código garante, e o que continua sendo decisão de
quem roda.

Rótulo de evidência: o arcabouço está **PROVADO** contra um executor offline com números derivados
à mão (`tests/test_collect.py`). Custo real, tempo real e dificuldade real da suíte estão **NÃO
MEDIDOS**, porque nenhuma coleta contra provedor foi executada.

## As três peças

| Peça | Responsabilidade |
| --- | --- |
| `Task` | os itens e a regra de pontuação em [0, 1] |
| `Runner` | executar uma configuração em um item, sob uma semente; o único lugar que fala com um provedor |
| `measure` | reduzir uma passada completa aos quatro objetivos; `attempt_all` e `summarise` são as suas duas metades, para quem guarda as tentativas |

A separação existe para que todo o arcabouço seja testável offline, com `ScriptedRunner`, sem uma
chamada de rede nem um centavo gasto.

## Como os objetivos saem de uma medição

Para `k` sementes e `n` itens, a medição faz `k × n` tentativas.

- **erro:** um menos a qualidade média entre as sementes.
- **instabilidade:** desvio padrão populacional da qualidade por semente. Com uma só semente é
  zero, porque nada sobre variação foi observado.
- **custo por mil:** custo médio por tentativa, escalado para mil execuções.
- **latência p95:** percentil por posto mais próximo sobre todas as tentativas. A convenção está
  fixada no código e documentada, para que nenhuma análise precise adivinhá-la.
- **taxa de falha:** fração de tentativas que falharam. Uma falha pontua zero, e continua contando
  no custo e na latência, porque custou dinheiro e levou tempo.

## Antes de gastar

```python
from mollm_bench.collect import estimate_cost

estimate_cost(configurations=200, items=100, seeds=3, repetitions=5, cost_per_attempt=0.002)
```

A estimativa é grosseira de propósito. Ela serve para abortar uma coleta por ordem de grandeza, não
para prever a fatura ao centavo. O comando conta uma resposta por amostra; buscas adicionais ficam de fora, e
por isso ele diz "at least".

## O que coletar

Sem indicação, o comando mede uma grade de quatro configurações por modelo. Para um estudo, gere o catálogo e
passe o arquivo:

```
python -m mollm_bench.catalogue --models qwen2.5:3b llama3.1:8b --temperatures 0.3 0.7 --out catalogo.json
python -m mollm_bench.cli --configurations catalogo.json ...
```

O arquivo é uma lista de configurações completas. Se uma delas não puder ser medida, estiver repetida ou faltar
para algum modelo, o comando recusa tudo antes da primeira chamada. A composição do catálogo está na
[ADR 0042](adr/0042-catalogo-e-ruido.md).

## As sementes de cada repetição

A repetição `r` pergunta com as sementes de `--seeds` mais `(r - 1) × 100.000`. Sem isso, cada repetição
repetiria os sorteios da primeira. O manifesto grava o passo em `seed_step`. As sementes vão de 0 a 999.

## O release

Um diretório com `manifest.json`, `records.jsonl` e `attempts.jsonl`. O manifesto congela versão do esquema, versão
do espaço, tarefa, itens medidos, sementes e o passo entre repetições, modelos, **preços do dia** (entrada e saída) e data. Os registros são acrescentados ao
fim, uma linha por configuração, o que torna a coleta retomável e o arquivo auditável.

```python
from mollm_bench.release import already_collected, append_record, load_release, write_manifest
```

`already_collected` devolve as chaves canônicas já presentes, e é assim que uma coleta interrompida
retoma sem pagar de novo. A retomada só acontece nas mesmas condições: se a versão, a métrica, os
itens, as sementes, as repetições, os modelos ou os preços mudaram, o comando recusa antes da
primeira chamada e diz o que mudou
([ADR 0027](adr/0027-retomada-so-nas-mesmas-condicoes.md)). `load_release` recusa, com `IncompatibleRelease`, um release de esquema
desconhecido ou medido contra outra versão do espaço de busca.

`attempts.jsonl` guarda **cada tentativa**: a resposta extraída, a nota, o custo, a latência e o texto
inteiro de cada chamada ([ADR 0036](adr/0036-cada-tentativa-fica-no-release.md)). É dele que saem as médias
de `records.jsonl`, e `check_attempts` confere que uma coisa segue da outra. Com ele e o arquivo do
HotpotQA, dá para corrigir uma nota sem coletar de novo.

**Terminada a coleta, grave a régua do estudo:**

```
python -m mollm_bench.yardstick releases/o-release
```

O comando escreve `reference.json`, com o ponto de referência do hipervolume em cada cenário. Ele sai dos registros,
e não de execuções de algoritmos ([ADR 0043](adr/0043-analise-por-tarefa-e-cenario.md)). O relatório recusa um
release sem esse arquivo, ou que tenha recebido registros depois dele.

## A primeira tarefa

HotpotQA no modo distractor, pelas razões da [ADR 0005](adr/0005-primeira-tarefa-e-recuperacao-lexica.md).

```python
from mollm_bench.hotpotqa import HotpotQA, load_hotpot

items = load_hotpot("hotpot_dev_distractor_v1.json", limit=50, seed=1)
task = HotpotQA(items, metric="em")
```

O arquivo do dataset não é versionado aqui: baixe o JSON oficial e aponte o carregador para ele. A
amostragem é determinística sob semente, e o subconjunto medido pertence ao manifesto, porque um
número medido em 50 perguntas não é um número medido no conjunto inteiro.

A recuperação roda localmente sobre os parágrafos que o próprio item carrega:

```python
from mollm_bench.retrieval import retrieve

passages = retrieve(item.payload["paragraphs"], item.payload["question"],
                    retriever="bm25", top_k=5, chunk_size=512, reranker=True)
```

`dense` e `hybrid` exigem um embedder e são recusados sem ele, em vez de simulados. Enquanto não
houver um, **o primeiro release cobre um subespaço**, e isso precisa constar do manifesto.

## Do item à resposta

`PipelineRunner` fecha a cadeia: recupera, monta o prompt, conversa com o gerador e devolve uma
tentativa. Ele é um `Runner`, então entra direto em `measure`.

```python
from mollm_bench.pipeline import PipelineRunner

runner = PipelineRunner(generator)        # o gerador e o unico que fala com um provedor
attempt = runner.run(config, item, seed=1)
```

O comportamento de cada parâmetro está fixado na
[ADR 0006](adr/0006-montagem-de-prompt-e-laco-de-agente.md). Em resumo: `cot` e
`cot_self_consistency` usam o mesmo prompt, que pede uma linha `Reasoning:` antes da
resposta ([ADR 0030](adr/0030-cot-escreve-o-raciocinio-antes.md)), e diferem só no voto; os exemplos de few-shot são fixos
e versionados; o modelo responde `Answer:` com a resposta curta, sem frase
([ADR 0029](adr/0029-resposta-curta-pedida-no-prompt.md)), ou, quando há recuperação e resta um
passo, pede `SEARCH:` ([ADR 0025](adr/0025-busca-so-e-oferecida-com-recuperacao.md) e
[ADR 0026](adr/0026-sem-busca-no-ultimo-passo.md)); o laço acumula passagens até
`max_steps` gerações; o voto compara respostas normalizadas; e `samples` é ignorado em temperatura
zero, porque o espaço o desativa ali.

Custo e latência somam todas as gerações de uma tentativa, inclusive as que não levaram a lugar
nenhum. Uma falha reportada pelo provedor mantém o custo cobrado; uma exceção não tem consumo
conhecido, e nada lhe é atribuído.

## O gerador, o teto e a repetição

```python
from mollm_bench.providers import BudgetCap, HTTPGenerator, Pricing, Retrying

generator = Retrying(
    BudgetCap(
        HTTPGenerator(
            base_url="https://<seu-provedor>/v1",
            model="<modelo>",
            api_key_env="MOLLM_API_KEY",
            pricing=Pricing(input_per_1k=..., output_per_1k=...),
        ),
        limit_usd=20.0,
    ),
    attempts=3,
)
```

A credencial é lida de `MOLLM_API_KEY` a cada chamada, nunca guardada no objeto e nunca impressa.
O repositório não contém chave alguma, e o arreio não pede nenhuma: exporte a sua antes de coletar.

Três comportamentos valem conhecer antes de confiar a sua conta a isto, todos na
[ADR 0007](adr/0007-gerador-teto-de-gasto-e-repeticao.md):

- Resposta sem `usage` é erro, e não custo zero.
- O custo inclui os tokens de raciocínio, que o provedor cobra e não mostra em
  `completion_tokens`. A regra está na
  [ADR 0019](adr/0019-tokens-de-raciocinio-entram-no-custo.md).
- O teto contabiliza a chamada que o cruzou, porque esse dinheiro já saiu, e barra a próxima.
- `BudgetExhausted` sobe intacto pelo executor e pela medição. Ele para a coleta; não vira uma
  tentativa falha.

A latência medida inclui a sua rede. `f3` é latência observada no seu ponto de coleta, não latência
do provedor em abstrato, e isso pertence ao manifesto.

## O comando

O padrão é ensaio: sem `--yes`, ele imprime a estimativa e para, sem chamar nada e sem escrever
nada.

```
python -m mollm_bench.cli \
  --dataset hotpot_dev_distractor_v1.json \
  --release releases/pilot \
  --models <modelo-barato> <modelo-caro> \
  --price <modelo-barato>=0.0005,0.0015 \
  --price <modelo-caro>=0.003,0.015 \
  --items 50 --seeds 1 2 3 --repetitions 2 \
  --budget 15 \
  --base-url https://<seu-provedor>/v1 \
  --api-key-env MOLLM_API_KEY
```

Conferida a estimativa, repita o comando com `--yes` para coletar de verdade. Interromper é seguro:
o que já foi escrito permanece e a próxima execução retoma de onde parou.

Cada repetição concluída é guardada em `partial.jsonl`, e a retomada continua dela. **Só a repetição
em andamento se perde.** `records.jsonl` recebe apenas configurações completas, e o arquivo parcial é
apagado quando a coleta termina ([ADR 0028](adr/0028-cada-repeticao-e-gravada-ao-terminar.md)).
Coloque o teto acima do custo de uma repetição, ou nenhuma chegará ao fim.

## Camada gratuita

Uma chave gratuita serve para **provar a cadeia de ponta a ponta contra um provedor real**, que é o
maior risco aberto do projeto, e para coletas pequenas. Não serve para o release 1.0: a cota diária
inviabiliza o volume.

Três ajustes, pelas razões da [ADR 0009](adr/0009-camada-gratuita.md):

| Opção | Para que serve |
| --- | --- |
| `--price-basis list` | nada foi cobrado; os preços vêm da tabela publicada e o manifesto diz isso |
| `--per-minute N` | espera antes de chamar, em vez de ser recusado com 429 |
| `--daily-quota N` | o ensaio avisa quantos dias o plano levaria |
| `--no-seed` | para um endpoint que recusa o campo |

Exemplo de teste de fumaça, oito chamadas, com um endpoint compatível com chat completions:

```
export MOLLM_API_KEY=...
python -m mollm_bench.cli \
  --dataset hotpot_dev_distractor_v1.json \
  --release releases/smoke \
  --models <modelo-gratuito> \
  --price <modelo-gratuito>=0.0,0.0 \
  --items 2 --seeds 1 --repetitions 1 \
  --budget 1 --per-minute 5 --daily-quota 20 \
  --price-basis list \
  --base-url <base-url-do-provedor>
```

Confira a estimativa e o aviso de prazo, depois repita com `--yes`.

## Modelos locais

Ninguém cobra por um modelo que roda na própria máquina, e um custo zero apagaria um dos objetivos. O comando
recebe o tamanho do modelo e calcula o custo pela tabela publicada para ele, pelas razões da
[ADR 0040](adr/0040-custo-do-modelo-local.md):

```
python -m mollm_bench.cli \
  --dataset hotpot_dev_distractor_v1.json \
  --release releases/<nome> \
  --models qwen2.5:3b llama3.1:8b \
  --model-size qwen2.5:3b=3.09 --model-size llama3.1:8b=8.03 \
  --base-url http://127.0.0.1:11434/v1 \
  --budget 50
```

O tamanho é dado em bilhões de parâmetros. O `--budget` conta o custo calculado, então dê folga: ele pode
parar a coleta mesmo sem nenhum gasto real. O Ollama não exige chave, mas o comando lê a variável indicada em
`--api-key-env`; coloque nela qualquer texto.

## O relatório de cenários

Terminada a coleta, o comando diz o que cada cenário publicado faz ao que foi coletado:

```
scenario realtime: 3/4 feasible, 1 borderline
scenario batch: 4/4 feasible, 0 borderline
  warning: no limit excludes any configuration, so the scenario constrains nothing and its
  results are those of an unconstrained study
```

Três números por cenário. **Viáveis** é quanto passa, lido na média de referência. **Limítrofes**
é quanto muda de lado entre repetições, isto é, quanto da fronteira é decidido pelo ruído. O aviso
aparece quando o cenário não exclui ninguém ou exclui todo mundo: nos dois casos ele não restringe
coisa alguma e qualquer conclusão sobre restrições tirada dali seria falsa.

O aviso não interrompe nada. Um piloto de quatro configurações será degenerado em algum cenário
com toda a legitimidade; um release publicado é que não pode ser.

## A primeira execução real

Nenhuma chamada de verdade aconteceu até aqui. O roteiro curto para a primeira, com a camada
gratuita, está em [`ensaio.md`](ensaio.md): quatro configurações, entre quatro e oito chamadas, e
uma lista do que olhar depois.

## O que continua sendo decisão de quem roda

1. **Quais modelos.** O arcabouço não escolhe; o manifesto registra.
2. **Quantas sementes e quantas repetições.** O protocolo sugere, o orçamento decide.
3. **Chaves de API e gasto.** Ficam com quem roda a coleta. O repositório não guarda credencial e
   não executa coleta por conta própria.

## Exemplo completo, offline

`examples/offline_collection.py` coleta uma tarefa de brinquedo de ponta a ponta, escreve um
release e o carrega de volta como problema. Roda em menos de um segundo e não chama ninguém:

```
python examples/offline_collection.py
```

## FinQA e MBPP

As regras estão na [ADR 0054](adr/0054-finqa-e-mbpp.md). Os arquivos vêm dos repositórios oficiais, e os SHA-256 esperados
estão na [evidência](evidence/T18-arquivos.txt). Antes de coletar, o servidor precisa estar com 8.192 tokens de contexto:
`--context-length` só registra o valor, não o configura.

```
python -m mollm_bench.cli --task finqa --dataset data/raw/finqa/test.json --context-length 8192 ...
python -m mollm_bench.cli --task mbpp --dataset data/raw/mbpp/sanitized-mbpp.json \
  --examples data/raw/mbpp/mbpp.jsonl --context-length 8192 ...
```

O MBPP sai da coleta **sem nota**, porque a nota exige executar o que o modelo escreveu. Isso só acontece no fluxo
`grading` do GitHub Actions, iniciado à mão, com a pasta do release. Sem pasta, ele confere as soluções do próprio conjunto.
Depois, com os oito arquivos de vereditos baixados, a nota é aplicada em qualquer computador, sem executar programa:

```
python -m mollm_bench.grading apply releases/mbpp-sem-nota verdicts-*.jsonl --out releases/mbpp-01
```
