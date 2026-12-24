# ADR 0030: `cot` escreve o raciocínio antes da resposta

- **Data:** 23/12/2026
- **Status:** aceita. Implementada em `src/mollm_bench/pipeline.py`. O efeito é NÃO MEDIDO; a regra
  para manter ou trocar a redação está abaixo, escrita antes dos dados.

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
