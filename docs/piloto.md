# Coleta piloto

O plano da primeira coleta com dados de verdade, em duas etapas: calibrar por centavos, depois
decidir o piloto com custo medido. A calibração terminou em 23/12/2026 e projeta **USD 0,96** para o
piloto, a preço de tabela. O piloto começou no mesmo dia e terminou em 02/01/2027:
os números estão em [O que o piloto mostrou](#o-que-o-piloto-mostrou).

## O que o piloto responde

- Quanto custa e quanto demora cada configuração em perguntas reais do HotpotQA.
- Se recuperação (`bm25`) e raciocínio (`cot`) mudam erro, custo e latência em dois modelos.
- Quanto as medidas variam entre repetições, que é o ruído que a suíte existe para guardar.

Não responde qual algoritmo de otimização é melhor. São 8 configurações, pouco para isso.

## O desenho

| Item | Valor |
| --- | --- |
| Modelos | `gemini-3.1-flash-lite` e `gemini-3.5-flash-lite` |
| Configurações | 4 por modelo: `zero_shot` e `cot`, com e sem `bm25` |
| Perguntas | 30 do HotpotQA distractor, amostra fixa |
| Sementes e repetições | 3 e 3 |
| Tentativas | 2.160 (8 × 30 × 3 × 3) |
| Métrica | F1 de tokens, decidida em 23/12/2026 |

F1 porque o acerto exato dá zero a respostas quase iguais ao gabarito: "from 1945 to 1951" contra
"1945 to 1951" vale 0 no acerto exato e 0,86 em F1. O erro medido passa a ser 1 menos o F1 médio, e
não se compara com os releases em acerto exato.

**Por que não o `gemini-3.8-flash`.** Ele era o segundo modelo até 23/12/2026. Com a chave gratuita,
não atendeu nenhuma de 5 chamadas de uma palavra: 503 ou mais de 60 s de espera. Os modelos `3.7`,
`3.6` e `3.5-flash` também não responderam, em 2 tentativas cada. Se uma chave com cobrança muda
isso, NÃO MEDIDO. A troca tem um preço: os dois modelos são da mesma linha econômica, e o contraste
entre qualidade e custo tende a ser menor. O estudo completo precisa de um modelo mais forte.

## Preços

Tabela oficial do Gemini, camada paga, em USD por milhão de tokens, lida em 23/12/2026.
A saída inclui os tokens de raciocínio.

| Modelo | Entrada | Saída |
| --- | --- | --- |
| `gemini-3.1-flash-lite` | 0,25 | 1,50 |
| `gemini-3.5-flash-lite` | 0,30 | 2,50 |

Fonte: https://ai.google.dev/gemini-api/docs/pricing

## Etapa 1: calibração

40 tentativas, teto de USD 2. Sem `--yes`, o comando só mostra o plano.

```
python -m mollm_bench.cli --dataset data/raw/hotpot_dev_distractor_v1.json --release releases/calibracao-03 --models gemini-3.1-flash-lite gemini-3.5-flash-lite --price gemini-3.1-flash-lite=0.00025,0.0015 --price gemini-3.5-flash-lite=0.0003,0.0025 --items 5 --seeds 1 --repetitions 1 --budget 2 --metric f1 --price-basis list --per-minute 12 --base-url https://generativelanguage.googleapis.com/v1beta/openai --api-key-env GEMINI_API_KEY --no-seed --notes "calibracao de custo; nao e resultado"
```

Com uma chave que cobra, use `--price-basis billed`. O custo do piloto sai daí: a média de `cost_per_1k` das 8 configurações, vezes 2,16.

## O que a calibração mostrou, em 23/12/2026

Suíte 0.3.0, métrica F1, camada gratuita, custo a preço de tabela.

| Modelo | Configuração | Erro | Falha | USD por mil | Latência p95 |
| --- | --- | --- | --- | --- | --- |
| `3.1-flash-lite` | `zero_shot`, sem recuperação | 0,87 | 0% | 0,055 | 4,7 s |
| `3.1-flash-lite` | `zero_shot`, `bm25` | 0,77 | 0% | 0,302 | 3,7 s |
| `3.1-flash-lite` | `cot`, sem recuperação | 0,81 | 0% | 0,221 | 82,8 s |
| `3.1-flash-lite` | `cot`, `bm25` | 0,55 | 0% | 0,578 | 109,7 s |
| `3.5-flash-lite` | `zero_shot`, sem recuperação | 0,47 | 0% | 0,380 | 4,8 s |
| `3.5-flash-lite` | `zero_shot`, `bm25` | 0,59 | 0% | 0,601 | 7,0 s |
| `3.5-flash-lite` | `cot`, sem recuperação | 0,63 | 0% | 0,594 | 4,6 s |
| `3.5-flash-lite` | `cot`, `bm25` | 0,62 | 0% | 0,810 | 7,4 s |

São 5 perguntas por linha: servem para achar defeito, não para comparar configurações.

1. **O custo cabe com folga.** A projeção é de USD 0,31 para o `3.1-flash-lite` e 0,64 para o
   `3.5-flash-lite`.
2. **A mesma configuração não se repete, nem em temperatura 0.** O `3.5-flash-lite` em `zero_shot`
   sem recuperação errou 0,65 à noite e 0,47 pela manhã, nas mesmas 5 perguntas. É o ruído que as
   repetições do piloto existem para medir.
3. **A latência da camada gratuita não é confiável.** Houve respostas de mais de 80 s em um modelo
   que costuma responder em segundos. Com 5 tentativas, o p95 é o pior caso.
4. **As falhas causadas pelo prompt sumiram.** A primeira calibração, em 22/12/2026, falhou de 20% a
   100% das vezes. As causas e as correções estão nas ADRs
   [0025](adr/0025-busca-so-e-oferecida-com-recuperacao.md) e
   [0026](adr/0026-sem-busca-no-ultimo-passo.md).

**Decisão: o piloto pode rodar**, pela regra abaixo, com uma chave que tenha cobrança. O motivo não é
o preço: é que a latência é um dos quatro objetivos, e a camada gratuita a distorce.

**Mudança, no mesmo dia: o piloto roda na camada gratuita.** A chave usada não tem cobrança, e a
escolha foi seguir assim, sem custo. O que isso muda:

- **Latência:** só pode ser citada com ressalva. As três primeiras repetições de uma mesma
  configuração deram p95 de 23,4 s, 17,3 s e 5,8 s.
- **Cota:** são 500 chamadas por dia no `3.1-flash-lite`, então a coleta leva alguns dias e as
  repetições de uma configuração podem vir de dias diferentes.
- **Custo:** o manifesto registra `list`, preço de tabela, porque nada é cobrado.

## A decisão

| Custo projetado | O que fazer |
| --- | --- |
| até USD 25 | rodar o piloto como está |
| de 25 a 60 | reduzir para 20 perguntas, o que corta um terço |
| acima de 60 | parar e rever: outro modelo, ou limitar o raciocínio, o que exige mudar o código |

Pare também se alguma configuração falhar em mais de 1 das 5 tentativas, ou se um modelo recusar a
chamada.

## Etapa 2: piloto

O mesmo comando, com `--release releases/piloto --items 30 --seeds 1 2 3 --repetitions 3`, notas
próprias e `--budget` 25% acima do projetado.

- **O teto vale por execução.** Ao retomar, a contagem recomeça do zero: desconte o que já gastou.
- **Retome com o código do commit `f8f77c6`, suíte 0.3.0.** O repositório já está na 0.12.0, que
  muda o prompt ([ADR 0029](adr/0029-resposta-curta-pedida-no-prompt.md) e
  [ADR 0030](adr/0030-cot-escreve-o-raciocinio-antes.md)), limita a resposta
  ([ADR 0032](adr/0032-limite-de-tokens-por-resposta.md)), corrige o F1
  ([ADR 0035](adr/0035-f1-igual-ao-do-avaliador-oficial.md)) e recusa esta retomada. O erro do piloto sai com
  o F1 antigo, com a ressalva descrita na ADR 0035.
- **Interromper custa uma repetição.** Cada uma (90 tentativas) é guardada ao terminar, e só a que
  estava em andamento é perdida.
- **Tempo:** as chamadas são uma por vez. A calibração levou 15 minutos para 40 tentativas; nesse
  ritmo, o piloto levaria perto de 13 horas. O computador precisa ficar acordado.

## O que o piloto mostrou

Terminou em 02/01/2027, com as 2.160 tentativas, no [release `piloto`](../releases/piloto). Cada linha traz a média das 3
repetições; entre parênteses, a menor e a maior. A latência é a faixa dos três p95.

| Modelo | Configuração | Erro | Falha | USD por mil | Latência p95 |
| --- | --- | --- | --- | --- | --- |
| `3.1-flash-lite` | `zero_shot`, sem recuperação | 0,643 (0,640 a 0,649) | 0% | 0,042 | 5,8 a 23,4 s |
| `3.5-flash-lite` | `zero_shot`, sem recuperação | 0,431 (0,415 a 0,448) | 0% | 0,412 | 8,6 a 12,8 s |
| `3.1-flash-lite` | `zero_shot`, `bm25` | 0,489 (0,489 a 0,489) | 0% | 0,194 | 14,9 a 24,5 s |
| `3.5-flash-lite` | `zero_shot`, `bm25` | 0,333 (0,330 a 0,337) | 0% | 0,378 | 4,4 a 10,1 s |
| `3.1-flash-lite` | `cot`, sem recuperação | 0,562 (0,556 a 0,571) | 0% | 0,214 | 22,6 a 29,0 s |
| `3.5-flash-lite` | `cot`, sem recuperação | 0,394 (0,390 a 0,397) | 0% | 0,597 | 4,6 a 5,9 s |
| `3.1-flash-lite` | `cot`, `bm25` | 0,316 (0,303 a 0,335) | 0% | 0,431 | 3,3 a 13,5 s |
| `3.5-flash-lite` | `cot`, `bm25` | 0,277 (0,268 a 0,285) | 0% | 0,701 | 5,4 a 13,3 s |

1. **Nas 30 perguntas, a recuperação e o raciocínio reduziram o erro** nos dois modelos, e juntos deram o menor erro de
   cada um. É uma descrição destas perguntas, sem teste estatístico.
2. **As duas escolhas têm preço.** O `cot` custou mais em todos os pares. O `bm25` também, menos no `3.5-flash-lite` com
   `zero_shot`, em que saiu um pouco mais barato.
3. **Nenhuma tentativa falhou.** O total foi de USD 0,80 a preço de tabela, contra 0,96 projetados. Nada foi cobrado.
4. **A latência não serve para conclusões.** O p95 da mesma configuração chegou a variar quatro vezes entre repetições, na
   camada gratuita. Nenhuma configuração coube nos 2 segundos do `realtime`.

**Estes números são da fase inicial e não entram no artigo.** Usam a suíte 0.3.0, com o prompt e o F1 antigos; o release não
guarda as respostas, então a nota não pode ser refeita; e as repetições vêm de dias diferentes, de 23/12/2026 a
02/01/2027. Não se comparam com os modelos locais, nem são a verificação externa prevista no protocolo.

## Limites conhecidos

- **Cenário `realtime`:** exige 2 s, e nenhuma das 8 configurações da calibração coube. Se isso se
  repetir no piloto, o cenário não serve para comparar algoritmos neste release. O limite não muda
  depois de ver os dados.
- **Cenários `batch` e `low_budget`:** aceitaram as mesmas 6 configurações. As 2 recusadas saíram só
  pela latência.
- **Instabilidade:** as 8 configurações usam temperatura 0, então ela deve sair baixa. As
  sementes não chegam ao provedor (`--no-seed`) e funcionam como repetição.
- **30 perguntas são poucas:** diferenças pequenas de erro entre configurações não são conclusivas.

## Antes de começar

1. Chave do Gemini. Com cobrança ativa, a latência é mais confiável: defina também um limite de
   gasto no próprio console.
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
