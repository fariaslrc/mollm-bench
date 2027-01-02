# Medições gravadas

Cada pasta é uma coleta feita com modelos reais, com o manifesto e uma linha por configuração. O
formato está no [guia da coleta](../docs/coleta.md).

**Só a `hotpotqa-01` é uma coleta completa.** As outras são pequenas, feitas para achar defeitos, estimar custo e medir
ruído: não servem para comparar modelos.

| Coleta | Suíte | Métrica | Para que serviu |
| --- | --- | --- | --- |
| [`ensaio`](ensaio) | 0.1.0 | acerto exato | primeira execução contra um provedor |
| [`ensaio-02`](ensaio-02) | 0.1.0 | acerto exato | repetição do ensaio, depois de corrigir o tempo limite e o custo |
| [`calibracao`](calibracao) | 0.1.0 | acerto exato | primeira estimativa de custo |
| [`calibracao-02`](calibracao-02) | 0.3.0 | F1 | estimativa refeita com os prompts corrigidos |
| [`calibracao-03`](calibracao-03) | 0.3.0 | F1 | dois modelos econômicos, base do [plano do piloto](../docs/piloto.md) |
| [`piloto`](piloto) | 0.3.0 | F1 antigo | 8 configurações e 30 perguntas, na camada gratuita, [o que mostrou](../docs/piloto.md#o-que-o-piloto-mostrou) |
| [`local-01`](local-01) | 0.8.0 | F1 | três modelos locais; primeira coleta que guarda todas as respostas, [experimento T06](../experiments/README.md) |
| [`local-01-corte`](local-01-corte) | 0.8.0 | F1 | 8 tentativas limitadas a 20 tokens, para registrar o corte |
| [`local-02`](local-02) | 0.12.0 | F1 | 24 configurações em quatro temperaturas, para medir o ruído, [experimento T07](../experiments/README.md) |
| [`hotpotqa-01`](hotpotqa-01) | 0.13.0 | F1 | as 432 configurações da primeira tarefa, com 5 repetições, [experimento T08](../experiments/README.md) |
| [`finqa-piloto`](finqa-piloto) | 0.15.0 | certo ou errado, a 1% | piloto do FinQA: 30 configurações, 50 perguntas, [experimento T09](../experiments/README.md) |
| [`mbpp-piloto-sem-nota`](mbpp-piloto-sem-nota) | 0.15.0 | ainda sem nota | piloto do MBPP: 30 configurações, 43 problemas; o código é de modelos e **não deve ser executado** fora de um ambiente isolado |
| [`mbpp-piloto`](mbpp-piloto) | 0.15.0 | passa em todos os testes | o mesmo piloto do MBPP, com a nota dada no contêiner |

As seis primeiras guardam só as médias. A partir da suíte 0.8.0, cada release traz também todas as respostas,
em `attempts.jsonl` ([ADR 0036](../docs/adr/0036-cada-tentativa-fica-no-release.md)); na `hotpotqa-01`, em
`attempts.jsonl.xz` ([ADR 0051](../docs/adr/0051-a-coleta-completa-fica-comprimida.md)). As respostas tratam de
perguntas do [HotpotQA](https://hotpotqa.github.io/), sob CC BY-SA 4.0.

Coletas de versões diferentes da suíte não se comparam. O custo é calculado a preço de tabela, porque a
camada gratuita não cobra. Na `local-01`, o custo é zero, porque não foi medido; na
`local-02` e na `hotpotqa-01`, é calculado pelo tamanho do modelo ([ADR 0040](../docs/adr/0040-custo-do-modelo-local.md)).
