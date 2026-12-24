# ADR 0030: `cot` escreve o raciocínio antes da resposta

- **Data:** 23/12/2026
- **Status:** aceita. Implementada em `src/mollm_bench/pipeline.py` e medida em 24/12/2026: a regra
  abaixo, escrita antes dos dados, foi cumprida e a redação fica.

## Contexto

A [ADR 0029](0029-resposta-curta-pedida-no-prompt.md) passou a pedir uma resposta curta, e o prompt de
`cot` só acrescentava "Think step by step before answering.".

OBSERVADO em 23/12/2026: na 0.4.0, a saída média de `cot` com `bm25` foi de 201 para 11 tokens no
`qwen2.5:7b` e de 149 para 16 no `qwen2.5:3b`. No `llama3.1:8b` ela já era de cerca de 15 tokens na
0.3.0, então o defeito é anterior ao pedido de brevidade e só ficou visível agora.

Sem raciocínio escrito, `cot` e `zero_shot` são quase a mesma configuração com dois nomes, e o estudo
concluiria que raciocinar não muda nada sem que o modelo tivesse raciocinado.

## Decisão

1. **`cot` pede duas partes, nesta ordem:** uma linha que começa com `Reasoning:`, com duas a quatro
   frases que resolvem a pergunta passo a passo, e depois a linha `Answer:` curta da ADR 0029.
2. **`cot_self_consistency` usa o mesmo prompt**, como fixa a
   [ADR 0006](0006-montagem-de-prompt-e-laco-de-agente.md).
3. **`zero_shot` e `few_shot_3` não mudam** em relação à 0.4.0.
4. **A versão passa a 0.5.0.** A 0.4.0 já foi medida, e o mesmo número não pode nomear dois prompts.

## Como saber se funcionou

Só `cot` é julgado, em 60 perguntas novas, com e sem `bm25`, nos três modelos locais. A redação fica
se, **em cada modelo**:

- pelo menos 90% das tentativas trouxerem 10 palavras ou mais antes da última linha `Answer:`;
- a resposta extraída tiver em média até 5 palavras;
- a taxa de falha não passar da de `cot` na 0.4.0 em mais de 2 pontos percentuais.

Uma redação reserva é medida nas mesmas perguntas: "First think step by step, writing out your
reasoning. Only then, on the last line, write", seguida da mesma linha de resposta. Ela só entra se a
principal falhar e ela cumprir a regra. Se as duas falharem, a redação é revista com perguntas novas.

**O F1 é relatado, mas não decide.** Se raciocinar reduz o erro é pergunta do estudo. Escolher a
redação pelo F1 seria ajustar o instrumento ao resultado.

## O que foi medido

OBSERVADO em 24/12/2026, em 120 tentativas por modelo e por redação:

| Modelo | Raciocínio escrito, 0.4.0 → 0.5.0 | Palavras na resposta | Falhas, 0.4.0 → 0.5.0 |
| --- | --- | --- | --- |
| `qwen2.5:3b` | 10,8% → 100% | 2,9 | 0 → 0 |
| `qwen2.5:7b` | 0% → 100% | 2,5 | 0 → 0 |
| `llama3.1:8b` | 0% → 99,2% | 2,4 | 0 → 1 (+0,8 ponto) |

Os três critérios foram cumpridos em cada modelo. A reserva não cumpriu o das falhas no `llama3.1:8b`
(7 em 120) e não é necessária.

**Relatado, sem decidir:** o F1 médio de `cot` foi 0,041 maior que o de `zero_shot` (intervalo de 95%:
0,008 a 0,074), com cerca de 10 vezes mais tokens de saída. Contra o `cot` da 0.4.0, a diferença foi de
0,033, e o intervalo inclui zero (-0,001 a 0,066).

**Ressalva:** as 8 falhas são chamadas do `llama3.1:8b` que passaram de 300 s duas vezes seguidas.
A T04 aponta repetição sem fim como causa provável, com mais casos na T04 do que a margem desta regra
admite: ver a [ADR 0032](0032-limite-de-tokens-por-resposta.md). Contando também a tentativa de
`cot` da 0.5.0 que só respondeu na segunda chamada, seriam 2 em 120 (1,7 ponto), ainda dentro da regra.
A [ADR 0033](0033-cot-e-a-repeticao-sem-fim.md) mediu de novo, com 600 tentativas novas nesse modelo: a
redação cumpre a regra, mas ali o F1 de `cot` foi menor que o de `zero_shot`.

## Consequências

- Os releases da 0.4.0 não se comparam com os da 0.5.0.
- `cot` volta a custar mais tokens de saída e mais latência do que `zero_shot`. É a troca que o estudo
  quer medir.
- O pedido de duas a quatro frases limita a extensão do raciocínio. O resultado vale para este `cot`,
  e não para raciocínio de extensão livre.

## Alternativas consideradas

1. **Voltar ao prompt da 0.3.0 em `cot`.** Rejeitada: a resposta voltaria a ser uma frase, e o
   `llama3.1:8b` já não raciocinava com ele.
2. **Duas chamadas, uma para raciocinar e outra para responder.** Rejeitada: dobraria chamadas e
   latência, e mudaria o que `cot` significa no espaço.
3. **Retirar `cot` do espaço.** Rejeitada: a pergunta sobre raciocínio ficaria sem resposta.
4. **Contar como falha a tentativa sem raciocínio.** Rejeitada: a resposta pode estar certa, e o
   objetivo de erro passaria a medir obediência ao formato.

## Sustentado por

- `src/mollm_bench/pipeline.py`
- `tests/test_pipeline.py`
- `docs/evidence/T04o-red.txt`
- `docs/evidence/T04n-resposta-curta-medida.txt`
- `docs/evidence/T04o-cot-medido.txt`
- `experiments/T03/`
