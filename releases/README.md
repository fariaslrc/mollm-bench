# Medições gravadas

Cada pasta é uma coleta feita com modelos reais, com o manifesto e uma linha por configuração. O
formato está no [guia da coleta](../docs/coleta.md).

**Nada aqui é resultado para comparar modelos.** São coletas pequenas, feitas para achar defeitos e
estimar custo.

| Coleta | Suíte | Métrica | Para que serviu |
| --- | --- | --- | --- |
| [`ensaio`](ensaio) | 0.1.0 | acerto exato | primeira execução contra um provedor |
| [`ensaio-02`](ensaio-02) | 0.1.0 | acerto exato | repetição do ensaio, depois de corrigir o tempo limite e o custo |
| [`calibracao`](calibracao) | 0.1.0 | acerto exato | primeira estimativa de custo |
| [`calibracao-02`](calibracao-02) | 0.3.0 | F1 | estimativa refeita com os prompts corrigidos |
| [`calibracao-03`](calibracao-03) | 0.3.0 | F1 | dois modelos econômicos, base do [plano do piloto](../docs/piloto.md) |
| [`local-01`](local-01) | 0.8.0 | F1 | três modelos locais; primeira coleta que guarda todas as respostas, [experimento T06](../experiments/README.md) |
| [`local-01-corte`](local-01-corte) | 0.8.0 | F1 | 8 tentativas limitadas a 20 tokens, para registrar o corte |
| [`local-02`](local-02) | 0.12.0 | F1 | 24 configurações em quatro temperaturas, para medir o ruído, [experimento T07](../experiments/README.md) |

As cinco primeiras guardam só as médias. A partir da suíte 0.8.0, cada release traz também todas as respostas,
em `attempts.jsonl` ([ADR 0036](../docs/adr/0036-cada-tentativa-fica-no-release.md)). As respostas tratam de
perguntas do [HotpotQA](https://hotpotqa.github.io/), sob CC BY-SA 4.0.

Coletas de versões diferentes da suíte não se comparam. O custo é calculado a preço de tabela, porque a
camada gratuita não cobra. Na `local-01`, o custo é zero, porque não foi medido; na
`local-02`, é calculado pelo tamanho do modelo ([ADR 0040](../docs/adr/0040-custo-do-modelo-local.md)).
