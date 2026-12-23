# Coleta piloto

O plano da primeira coleta com dados de verdade, em duas etapas: calibrar por centavos, depois
decidir o piloto com custo medido. A calibração parou no meio e o piloto não rodou.

## O que o piloto responde

- Quanto custa e quanto demora cada configuração em perguntas reais do HotpotQA.
- Se recuperação (`bm25`) e raciocínio (`cot`) mudam erro, custo e latência em dois modelos.
- Quanto as medidas variam entre repetições, que é o ruído que a suíte existe para guardar.

Não responde qual algoritmo de otimização é melhor. São 8 configurações, pouco para isso.

## O desenho

| Item | Valor |
| --- | --- |
| Modelos | `gemini-3.8-flash` e `gemini-3.5-flash-lite` |
| Configurações | 4 por modelo: `zero_shot` e `cot`, com e sem `bm25` |
| Perguntas | 30 do HotpotQA distractor, amostra fixa |
| Sementes e repetições | 3 e 3 |
| Tentativas | 2.160 (8 × 30 × 3 × 3) |
| Métrica | F1 de tokens, decidida em 23/12/2026 |

F1 porque o acerto exato dá zero a respostas quase iguais ao gabarito: "from 1945 to 1951" contra
"1945 to 1951" vale 0 no acerto exato e 0,86 em F1. O erro medido passa a ser 1 menos o F1 médio, e
não se compara com os releases em acerto exato.

## Preços

Tabela oficial do Gemini, camada paga, em USD por milhão de tokens, lida em 22/12/2026.
A saída inclui os tokens de raciocínio.

| Modelo | Entrada | Saída |
| --- | --- | --- |
| `gemini-3.8-flash`, até 31/12/2026 | 0,75 | 3,75 |
| `gemini-3.8-flash`, a partir de 01/01/2027 | 1,50 | 7,50 |
| `gemini-3.5-flash-lite` | 0,30 | 2,50 |

Fonte: https://ai.google.dev/gemini-api/docs/pricing

## Custo estimado

O que decide a conta é quanto o modelo raciocina, e isso está **NÃO MEDIDO**: o ensaio rodou com
preço zero e não guarda contagem de tokens. Por isso são três cenários, e não um número.

| Cenário | Chamadas por tentativa | Tokens de saída por chamada | Calibração | Piloto em dezembro | Piloto em janeiro |
| --- | --- | --- | --- | --- | --- |
| Baixo | 1,1 | 300 | 0,05 | 2,80 | 4,55 |
| Médio | 1,4 | 1.200 | 0,23 | 12,17 | 19,57 |
| Alto | 2,0 | 4.000 | 1,02 | 55,34 | 88,70 |

Valores em USD, sem impostos nem câmbio. A conta supõe entrada de 110 tokens sem recuperação e
750 com `bm25`. Medido depois nas 30 perguntas do piloto, com o prompt mais longo (`cot`): 391 e
2.327 caracteres em média, perto de 98 e 582 tokens a 4 caracteres por token. A conta está um pouco
acima do real, e a entrada pesa pouco no total.

A estimativa que o próprio comando imprime para o piloto, USD 3,94, supõe uma chamada de mil
tokens por tentativa. Não use esse número para decidir.

## Etapa 1: calibração

40 tentativas, teto de USD 2. Sem `--yes`, o comando só mostra o plano.

```
python -m mollm_bench.cli --dataset data/raw/hotpot_dev_distractor_v1.json --release releases/calibracao-02 --models gemini-3.8-flash gemini-3.5-flash-lite --price gemini-3.8-flash=0.00075,0.00375 --price gemini-3.5-flash-lite=0.0003,0.0025 --items 5 --seeds 1 --repetitions 1 --budget 2 --metric f1 --base-url https://generativelanguage.googleapis.com/v1beta/openai --api-key-env GEMINI_API_KEY --no-seed --notes "calibracao de custo; nao e resultado"
```

O custo do piloto sai daí: a média de `cost_per_1k` das 8 configurações, vezes 2,16.

## O que a calibração mostrou, em 22 e 23/12/2026

Ficou pela metade: 4 das 8 configurações, todas do `gemini-3.5-flash-lite`.

| Configuração | Erro (EM) | Falha | USD por mil | Latência p95 |
| --- | --- | --- | --- | --- |
| `zero_shot`, sem recuperação | 1,00 | 100% | 0,094 | 5,1 s |
| `zero_shot`, `bm25` | 0,80 | 60% | 0,479 | 6,0 s |
| `cot`, sem recuperação | 1,00 | 100% | 0,097 | 3,2 s |
| `cot`, `bm25` | 0,80 | 20% | 0,668 | 5,6 s |

São 5 perguntas por linha: servem para achar defeito, não para comparar configurações.

1. **A chave é da camada gratuita.** O `gemini-3.8-flash` respondeu 503 duas vezes e depois 429, com
   a cota `GenerateRequestsPerDayPerProjectPerModel-FreeTier`, de 20 chamadas por dia. O custo dele
   segue NÃO MEDIDO.
2. **Sem recuperação, a busca nunca podia dar certo. Corrigido em 23/12/2026**, na versão 0.2.0
   ([ADR 0025](adr/0025-busca-so-e-oferecida-com-recuperacao.md)). O prompt oferecia `SEARCH:` com o
   recuperador desligado, e o modelo esgotava os 2 passos pedindo. Nas mesmas 5 perguntas e nas duas
   variantes, as falhas caíram de 10 em 10 para 0 em 10. O acerto exato seguiu zero, com F1 médio
   perto de 0,3.
3. **Com `bm25`, a busca era oferecida até no último passo. Corrigido em 23/12/2026**, na versão
   0.3.0 ([ADR 0026](adr/0026-sem-busca-no-ultimo-passo.md)). Nas mesmas 5 perguntas, as falhas
   caíram de 3 para 0 em `zero_shot` e de 1 para 0 em `cot`.
4. **O acerto exato é severo aqui.** "her gaoler's family" contra o gabarito "the Queen's gaoler"
   vale zero. A métrica `f1`, já disponível, daria crédito parcial.

**Decisão: calibrar de novo antes do piloto.** Os números acima vêm do prompt antigo. A métrica
passa a ser F1. Falta usar uma chave com cobrança. As 10 tentativas refeitas sem recuperação custaram
USD 0,46 por mil, a preço de tabela, contra menos de 0,10 antes: responder custa mais que pedir
busca. Com `bm25`, foram USD 0,64 (`zero_shot`) e 0,90 (`cot`). Nesse ritmo, a parte do Flash-Lite
no piloto ficaria perto de USD 0,67.

## A decisão

| Custo projetado | O que fazer |
| --- | --- |
| até USD 25 | rodar o piloto como está |
| de 25 a 60 | reduzir para 20 perguntas, o que corta um terço |
| acima de 60 | parar e rever: outro modelo, ou limitar o raciocínio, o que exige mudar o código |

Pare também se alguma configuração falhar em mais de 1 das 5 tentativas, ou se um modelo recusar a
chamada. O `gemini-3.5-flash-lite` está na tabela de preços e respondeu na calibração.

## Etapa 2: piloto

O mesmo comando, com `--release releases/piloto --items 30 --seeds 1 2 3 --repetitions 3`, notas
próprias e `--budget` 25% acima do projetado.

- **O teto vale por execução.** Ao retomar, a contagem recomeça do zero: desconte o que já gastou.
- **Interromper custa uma configuração.** O release grava ao fim de cada uma (270 tentativas), e a
  que ficou pela metade é perdida.
- **O preço muda em 01/01/2027.** Depois disso, passe `gemini-3.8-flash=0.0015,0.0075`. Não
  misture os dois preços no mesmo release.
- **Tempo:** as chamadas são uma por vez. A 5 s por tentativa são 3 horas; a 15 s, 9; a 40 s, 24.

## Limites conhecidos

- **Cenário `realtime`:** exige 2 s. No ensaio gratuito, as medidas de latência ficaram entre 51 e
  159 s. É provável que ele exclua todas as configurações do `gemini-3.8-flash`.
- **Cenário `low_budget`:** exige até USD 1 por mil execuções. Só o `gemini-3.5-flash-lite` no
  cenário baixo chega perto, com 0,98.
- **Instabilidade:** as 8 configurações usam temperatura 0, então ela deve sair baixa. As
  sementes não chegam ao provedor (`--no-seed`) e funcionam como repetição.
- **30 perguntas são poucas:** diferenças pequenas de erro entre configurações não são conclusivas.

## Antes de começar

1. Chave do Gemini em projeto com cobrança ativa, e um limite de gasto no próprio console.
2. ~~O arquivo do HotpotQA~~: já está em `data/raw/`, que o git ignora.

### De onde veio o HotpotQA

O servidor da página oficial (`curtis.ml.cmu.edu`) não existe mais no DNS em 22/12/2026. O arquivo
vem da cópia no Hugging Face, `hotpotqa/hotpot_qa`, licença CC BY-SA 4.0, revisão
`1908d6afbbead072334abe2965f91bd2709910ab`, `distractor/validation-00000-of-00001.parquet`.

- Parquet, conferido contra o hash publicado:
  `c20b638ca82b21d04fe12e14ff417ad05153d4d215a65de54497fca4e972f7c6`
- JSON convertido, no formato original:
  `58bda41b62a200a411b8694571b187c7ac895b7a43a551428624efa20fe4aef7`

São 7.405 perguntas. Não foi possível comparar com o arquivo original da CMU.
