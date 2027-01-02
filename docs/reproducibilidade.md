# Reprodutibilidade e rastreabilidade

Este documento diz o que dá para repetir a partir deste repositório, com que comando, e de onde vem
cada número publicado. Também diz o que **não** dá.

## Conferir sem gastar nada

Basta Python 3.11 ou mais novo, sem rede, chave ou placa de vídeo.

```sh
python scripts/experiments.py check
```

O comando compara cada arquivo de [`experiments/`](../experiments) com o SHA-256 gravado e recalcula, a
partir dos dados brutos, os números listados abaixo. Ele faz parte do portão: se um número do texto
deixar de bater com os dados, o CI reprova.

## De onde vem cada número

| Afirmação | Onde está escrita | Dados brutos | Recalculada pelo comando |
| --- | --- | --- | --- |
| T01: 240 tentativas, nenhuma falha | registro da T01 | [`T01_resultado.json`](../experiments/T01/saida/T01_resultado.json) | sim |
| T02: F1 de 0,279 para 0,459, e a tabela por modelo | [evidência](evidence/T04n-resposta-curta-medida.txt), [ADR 0029](adr/0029-resposta-curta-pedida-no-prompt.md) | [`T02_resultado.json`](../experiments/T02/saida/T02_resultado.json) | sim, exceto os intervalos de 95% |
| T03: raciocínio escrito, F1 e falhas por modelo, e a regra da redação | [evidência](evidence/T04o-cot-medido.txt), [ADR 0030](adr/0030-cot-escreve-o-raciocinio-antes.md) | [`T03_resultado.json`](../experiments/T03/saida/T03_resultado.json) | a tabela da evidência e a regra, sim; os intervalos de 95%, não |
| T04: chamadas sem fim por redação, e onde a repetição começa | [evidência](evidence/T04q-repeticao-sem-fim.txt), [ADR 0032](adr/0032-limite-de-tokens-por-resposta.md) | [`T04_resultado.json`](../experiments/T04/saida/T04_resultado.json) | a tabela, a repetição e os tamanhos, sim; a velocidade, não |
| T05: falhas, raciocínio e F1 por redação, e a regra da ADR 0033 | [evidência](evidence/T04r-cot-firme-medido.txt), [ADR 0033](adr/0033-cot-e-a-repeticao-sem-fim.md) | [`T05_resultado.json`](../experiments/T05/saida/T05_resultado.json) | a tabela, a regra e a decisão, sim; os intervalos de 95% são só comparados com o arquivo |
| T04t: F1 publicado e F1 oficial das mesmas respostas | [evidência](evidence/T04t-f1-oficial.txt), [ADR 0035](adr/0035-f1-igual-ao-do-avaliador-oficial.md) | os resultados da T01, da T02, da T03 e da T05 | a tabela, sim; a comparação com o arquivo oficial, não |
| Calibração: erro, falha, custo e latência | [plano do piloto](piloto.md) | [`calibracao-03`](../releases/calibracao-03) | sim |
| Piloto: erro, falha, custo e latência | [plano do piloto](piloto.md) | [`piloto`](../releases/piloto), que não guarda as respostas | a tabela e o total, sim; a nota, não |
| Release da suíte 0.8.0 em diante: todas as médias | `records.jsonl` de cada release | `attempts.jsonl`, ao lado ([ADR 0036](adr/0036-cada-tentativa-fica-no-release.md)) | sim |
| T06: tentativas guardadas, interrupção, corte e respostas repetidas | [evidência](evidence/T04v-coleta-local.txt), [ADR 0036](adr/0036-cada-tentativa-fica-no-release.md) | [`local-01`](../releases/local-01) e [`local-01-corte`](../releases/local-01-corte) | sim, exceto a nota, que precisa do HotpotQA, e a recusa, que está no registro |
| T08: conferência, falhas, faixas, ruído e cenários das 432 configurações | [evidência](evidence/T15c-coleta-completa.txt), [ADR 0042](adr/0042-catalogo-e-ruido.md) | [`hotpotqa-01`](../releases/hotpotqa-01) | sim, exceto a nota, que precisa do HotpotQA ([programa](evidence/T15c-conferencia.py)), e os tempos da seção 6 |
| T17h e T17i: os dez métodos e as ablações na primeira tarefa | [resultados](resultados/README.md) | as execuções, 70 MB, ainda fora do repositório; refazem-se com a suíte 0.14.0 e as sementes 1 a 31 | não; conferida por [outro programa](evidence/T17h-resultados.py), e por [este](evidence/T12e-conferencia.py) nos dois orçamentos |
| Triagem: 100 incluídos em 323, concordância e kappa | [ADR 0024](adr/0024-o-artigo-mora-aqui-e-sai-do-papernization.md), [log](../paper/prisma.md) | `T12-triagem-*.jsonl` em [`docs/evidence/`](evidence) | sim |
| Segunda busca: 289 incluídos em 1.185, concordância e kappa | [ADR 0024](adr/0024-o-artigo-mora-aqui-e-sai-do-papernization.md), [busca](evidence/T12d-busca-wos.md) | [decisões](evidence/T12d-triagem-wos.jsonl) | sim |

Os intervalos da T02, da T03 e da T05 foram calculados pelo programa do experimento e estão no arquivo de
resultado. Para refazê-los, repita o experimento.

O comando prova que o texto corresponde aos dados. Não prova que os dados foram bem medidos: para isso,
leia as ressalvas de cada experimento e repita a medição.

## Repetir um experimento

T01 a T08 rodam em modelos locais, sem custo de API. A máquina original da T01 à T07 tem uma RTX 2060 de 6 GB,
32 GB de memória, Windows 11, Python 3.12.10 e Ollama 0.40.25 (na T07, 0.40.26). A T08 rodou em outra, com uma RTX 3060
de 12 GB, Windows 11, Python 3.13.17 e Ollama 0.40.26, e levou mais de três dias.

1. Baixe o `hotpot_dev_distractor_v1.json` do [site do HotpotQA](https://hotpotqa.github.io/). São cerca
   de 46 MB, sob CC BY-SA 4.0.
2. Monte o pacote em um clone completo, porque as versões da suíte saem do histórico do git:

   ```sh
   python scripts/experiments.py prepare T02 --dataset CAMINHO/hotpot_dev_distractor_v1.json --to ../t02
   ```

   O comando recusa um conjunto de dados diferente do que foi medido.
3. Rode o programa, dizendo onde gravar:

   ```sh
   python ../t02/comparar_prompts.py --results ../t02/saida --work ../t02/trabalho
   ```

   Na T01, o programa se chama `teste_maquina.py`; na T04, `diagnosticar_timeouts.py`; na T05, `medir_cot.py`; na T06,
   `coletar.py`; na T07, `medir_ruido.py`; na T08, `coletar.py`.

**Não espere números idênticos.** OBSERVADO na T01: mesmo em temperatura 0, repetir a pergunta mudou o
texto da resposta em 18, 9 e 3 de 40 casos, conforme o modelo. Latência e energia dependem da máquina.
Compare a direção e o tamanho do efeito.

Os identificadores dos modelos usados estão no campo `digest` dos resultados. O programa baixa o modelo
pelo nome; se o Ollama tiver trocado o arquivo por trás do nome, o `digest` mostra.

## Repetir uma coleta em um provedor

O [guia da coleta](coleta.md) e o [plano do piloto](piloto.md) trazem os comandos. Aqui a repetição é
**mais fraca**: o provedor pode mudar ou retirar um modelo sem aviso, e a camada gratuita distorce a
latência. O que se preserva são as medições gravadas em [`releases/`](../releases).

## Da decisão ao código

| Para saber | Procure |
| --- | --- |
| Por que algo é assim | [`docs/adr/`](adr): cada decisão cita os arquivos que a sustentam |
| Que tarefa gerou uma mudança | o código da tarefa no commit, como `(T04n)`, e a linha dela no [WORKPLAN](../WORKPLAN.md) |
| Que o teste falhou antes da correção | os arquivos `*-red.txt` em [`docs/evidence/`](evidence) |
| Com que código um experimento rodou | [`experiments/manifest.json`](../experiments/manifest.json) |

## O que não está aqui, e por quê

| Fora do repositório | Motivo |
| --- | --- |
| O HotpotQA | tem distribuição própria; o SHA-256 identifica o arquivo |
| Os resumos dos trabalhos triados | são de terceiros; os DOIs levam a eles |
| O código do PlatEMO e do GPML | tem licença própria; `scripts/matlab/imcmoead` grava as execuções a partir de uma cópia sua |
| Chaves de API | nunca entram no repositório |
