# ADR 0033: a redação de `cot` diante da repetição sem fim

- **Data:** 24/12/2026
- **Status:** aceita. A regra abaixo foi escrita antes dos dados e medida em 24/12/2026, no experimento T05:
  `cot-atual` cumpre e fica. A suíte não muda.

## Contexto

A [ADR 0030](0030-cot-escreve-o-raciocinio-antes.md) admite que `cot` falhe até 2 pontos percentuais a
mais do que a referência. No `llama3.1:8b`, a repetição sem fim atingiu 3 de 120 tentativas na T04 (2,5
pontos), e chamadas acima de 300 s atingiram 2 de 120 na T03. São poucos casos, nas mesmas 60 perguntas,
para dizer de que lado do limite a redação está.

Desde a [ADR 0032](0032-limite-de-tokens-por-resposta.md), a resposta cortada é falha do modelo. Falta
separar o que vem do modelo do que vem do nosso prompt.

## Decisão

**Duas redações e a referência são medidas na suíte 0.6.0**, com limite de 1.024 tokens, com e sem
`bm25`:

- `cot-atual`: a redação da 0.6.0, igual à da 0.5.0;
- `cot-firme`: a mesma, com uma frase a mais antes da linha de resposta: "Never repeat a sentence, and
  if you are not sure, still give your best answer.";
- `zero_shot`: a referência.

São 300 perguntas novas no `llama3.1:8b` (600 tentativas por redação) e as 60 primeiras delas no
`qwen2.5:3b` e no `qwen2.5:7b` (120 por redação).

**Uma redação cumpre a regra se, em cada modelo:**

1. pelo menos 90% das tentativas trouxerem 10 palavras ou mais antes da última linha `Answer:`;
2. a resposta extraída tiver em média até 5 palavras;
3. a taxa de falha não passar da de `zero_shot` em mais de 2 pontos percentuais.

**O que acontece em cada caso:**

| Resultado | Decisão |
| --- | --- |
| `cot-atual` cumpre | fica como está, mesmo que `cot-firme` também cumpra |
| só `cot-firme` cumpre | ela substitui a atual, e a versão muda |
| nenhuma cumpre | a atual fica, e as falhas são relatadas como propriedade da configuração |

No último caso não há terceira redação: procurar até achar uma que passe seria ajustar o instrumento a
um modelo. Isso substitui, só para a repetição sem fim, a revisão prevista na ADR 0030.

**O F1 é relatado, mas não decide**, pelo motivo da ADR 0030.

## Resultado

As duas redações cumprem as três condições nos três modelos, então `cot-atual` fica. Os `qwen2.5` não
tiveram nenhuma falha. No `llama3.1:8b`, com 600 tentativas por redação:

| Redação | Falhas | Diferença de falhas para `zero_shot`, em pontos (IC 95%) | F1 | Diferença de F1, em pontos (IC 95%) |
| --- | --- | --- | --- | --- |
| `zero_shot` | 1 | referência | 0,479 | referência |
| `cot-atual` | 4 | 0,5 (-0,2 a 1,3) | 0,447 | -3,2 (-6,1 a -0,3) |
| `cot-firme` | 9 | 1,3 (0,3 a 2,3) | 0,464 | -1,5 (-4,2 a 1,2) |

- **`cot-atual`:** o intervalo não chega aos 2 pontos.
- **`cot-firme`:** o intervalo inclui os 2 pontos. A regra foi cumprida pela média, mas os dados não
  resolvem a questão.
- **A frase a mais não mostrou ganho.** A diferença de falhas entre as duas redações é inconclusiva.
- **O F1 não decide, mas fica relatado:** no `llama3.1:8b`, `cot-atual` errou mais do que `zero_shot`. Nos
  `qwen2.5` a média subiu, com intervalos que incluem zero. O efeito de `cot` parece depender do modelo,
  e é isso que o estudo vai medir.

As 14 falhas são respostas cortadas em 1.024 tokens que repetem trechos. A tabela completa e as ressalvas
estão na [evidência](../evidence/T04r-cot-firme-medido.txt).

## Limite do que o teste pode dizer

Com 600 tentativas e falha perto de 2,5%, o intervalo de 95% tem cerca de 1,3 ponto para cada lado, ou
mais, porque cada pergunta aparece duas vezes. Se ele incluir os 2 pontos, a regra decide, mas o texto
dirá que os dados não resolvem a questão. Nos dois `qwen` são só 120 tentativas por redação: servem para
achar um defeito grande, não para comparar taxas.

## Alternativas consideradas

1. **Decidir com as 120 tentativas da T04.** Rejeitada: uma falha a mais ou a menos muda a decisão.
2. **Medir só a redação atual.** Rejeitada: se ela não cumprisse, seria preciso outra rodada.
3. **Mudar a margem de 2 pontos.** Rejeitada: seria mover o limite depois de ver a T04. Ela também é a
   falha máxima do cenário `realtime` ([ADR 0011](0011-cenarios-nomeados.md)).

## Sustentado por

- `src/mollm_bench/pipeline.py`
- `src/mollm_bench/scenarios.py`
- `docs/evidence/T04q-repeticao-sem-fim.txt`
- `docs/evidence/T04r-cot-firme-medido.txt`
- `experiments/T05/`
