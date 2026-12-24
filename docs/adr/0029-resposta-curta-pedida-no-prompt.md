# ADR 0029: o prompt pede só a resposta, sem frase em volta

- **Data:** 23/12/2026
- **Status:** aceita. Implementada em `src/mollm_bench/pipeline.py`. Efeito
  OBSERVADO em 23/12/2026, em três modelos locais: a regra abaixo, escrita antes dos dados, foi
  cumprida. O mesmo teste mostrou um defeito em `cot`, descrito em "O que foi medido".

## Contexto

A métrica do piloto é o F1 de tokens, que desconta cada palavra a mais. O prompt pedia
`Answer: <your answer>` sem dizer que a resposta devia ser curta, e o gabarito do HotpotQA é um nome,
uma data ou "yes".

OBSERVADO em 23/12/2026, no primeiro teste com modelos locais: "Yes, both Colocasia and Coronilla
are flowering plants." contra "yes" vale 0,22, e "The Bethpage State Parkway begins with an
interchange at the Southern State Parkway." contra "Southern State Parkway" vale 0,46. As duas
respostas estão certas. O modelo com menor erro também foi o que escreveu menos.

SUSPEITO: parte da diferença de erro entre modelos mede concisão, e não acerto. O Gemini usa o mesmo
prompt; se ele sofre do mesmo efeito, NÃO MEDIDO.

## Decisão

1. **A linha da resposta pede só o que foi perguntado:** nome, data, número, expressão curta, ou sim
   ou não, nunca uma frase completa.
2. **O pedido vale para a linha da resposta, e não para o raciocínio.** `cot` continua livre para
   pensar por extenso antes dela.
3. **O texto é o mesmo em todas as variantes**, com ou sem passagens. Nenhuma ganha vantagem de
   redação.
4. **A versão da suíte passa a 0.4.0**, pela mesma regra das ADRs
   [0025](0025-busca-so-e-oferecida-com-recuperacao.md) e [0026](0026-sem-busca-no-ultimo-passo.md).
5. **O piloto termina na 0.3.0**, com o código do commit `f8f77c6`. Os dois não se comparam, e a trava
   da [ADR 0027](0027-retomada-so-nas-mesmas-condicoes.md) recusa retomar um release no outro.

## Como saber se funcionou

As duas versões respondem às mesmas perguntas, em modelos locais. As perguntas não incluem as do
piloto nem as que motivaram a mudança. A 0.4.0 fica se, no conjunto dos modelos:

- o F1 médio subir;
- a fração de respostas que contêm o gabarito não cair mais de 0,05. Ela não desconta palavras a
  mais, então separa acerto de concisão. Uma queda pequena é esperada, porque uma frase longa tem mais
  chance de conter o gabarito por acaso;
- a taxa de falha não subir mais de 2 pontos percentuais.

Se alguma falhar, a redação é revista antes do estudo completo.

## O que foi medido

Pelo F1 oficial, adotado depois, os 0,279 abaixo são 0,274
([ADR 0035](0035-f1-igual-ao-do-avaliador-oficial.md)).

OBSERVADO em 1.440 tentativas pareadas, com 60 perguntas e nenhuma falha: o F1 médio foi de 0,279 para
0,459 (intervalo de 95% da diferença: 0,129 a 0,235), a presença do gabarito foi de 0,438 para 0,415
(-0,060 a 0,017) e a resposta média caiu de 13 para 2,4 palavras. Os três critérios foram cumpridos.

**Defeito que a regra não previa:** `cot` deixou de raciocinar. Com `bm25`, a saída média do
`qwen2.5:7b` caiu de 201 para 11 tokens, e a do `qwen2.5:3b`, de 149 para 16. O item 2 da decisão não
se cumpriu na prática: o pedido de brevidade venceu o de pensar passo a passo. A correção está na
[ADR 0030](0030-cot-escreve-o-raciocinio-antes.md).

## Consequências

- Os releases da 0.3.0 e anteriores não se comparam com os da 0.4.0.
- O prompt cresce em cerca de 30 tokens por chamada, o que pesa um pouco no custo de entrada. A saída
  tende a encolher.
- A redação segue o formato de gabarito do HotpotQA. Uma tarefa de resposta longa precisará do próprio
  pedido.

## Alternativas consideradas

1. **Encurtar a resposta depois, no código.** Rejeitada: extrair "yes" de uma frase é interpretar, e o
   erro do extrator entraria no objetivo de erro.
2. **Trocar o F1 pela presença do gabarito na resposta.** Rejeitada: premia quem escreve mais, e uma
   resposta que lista todas as opções acertaria sempre. Serve só como diagnóstico.
3. **Limitar os tokens de saída.** Rejeitada: cortaria o raciocínio de `cot` antes da resposta.
4. **Mudar o prompt no meio do piloto.** Rejeitada: misturaria duas medições no mesmo release.

## Sustentado por

- `src/mollm_bench/pipeline.py`
- `tests/test_pipeline.py`
- `docs/evidence/T04n-red.txt`
- `docs/evidence/T04n-resposta-curta-medida.txt`
