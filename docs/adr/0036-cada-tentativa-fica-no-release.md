# ADR 0036: cada tentativa fica guardada no release

- **Data:** 24/12/2026
- **Status:** aceita. Implementada em `src/mollm_bench/release.py`, `src/mollm_bench/collect.py` e
  `src/mollm_bench/cli.py`. Testada contra um provedor simulado; NÃO MEDIDO em um provedor real.

## Contexto

O release guardava só as médias de cada repetição. Quando o F1 da suíte se mostrou diferente do oficial
([ADR 0035](0035-f1-igual-ao-do-avaliador-oficial.md)), os experimentos locais puderam receber a nota de
novo, porque o programa deles guardava as respostas. O piloto não pode. No estudo completo, um defeito
igual obrigaria a pagar toda a coleta outra vez.

Pelo mesmo motivo, ninguém conseguia conferir se as médias publicadas saíam do que o modelo respondeu.

## Decisão

1. **Cada tentativa vira uma linha de `attempts.jsonl`:** configuração, repetição, semente, pergunta (pelo
   identificador), resposta extraída, nota, falha, custo e latência.
2. **Cada linha traz as chamadas que a formaram:** o texto inteiro, o motivo do fim, os tokens, o custo e a
   latência de cada uma. A resposta cortada continua sendo falha, mas o texto dela fica.
3. **As médias saem dessas tentativas.** `summarise` calcula a medição durante a coleta e também na
   conferência, então os dois valores têm de ser idênticos.
4. **As tentativas são gravadas antes da repetição.** Uma queda entre as duas gravações deixa tentativas sem
   medição, e nunca o contrário. A repetição roda de novo, e vale a última gravação.
5. **`scripts/experiments.py check` refaz os números de todo release que guarda tentativas**, e acusa
   tentativa faltando, a mais ou alterada. O portão executa esse comando.
6. **O esquema passa a 5 e a suíte a 0.8.0.** Os esquemas 2 a 4 continuam legíveis, sem essa conferência.

## Consequências

- Um defeito na pontuação ou na extração da resposta pode ser corrigido sem nova coleta. Um defeito no
  prompt ou na recuperação, não.
- Os releases da 0.8.0 têm as mesmas condições de medida da 0.7.0: prompt, limite e nota não mudam. Mesmo
  assim, a retomada entre versões é recusada ([ADR 0027](0027-retomada-so-nas-mesmas-condicoes.md)).
- **O release cresce.** Pelas respostas da T05, a estimativa é de cerca de 1 KB por tentativa. Acima de umas
  100 mil tentativas, o arquivo passa dos 100 MB que o GitHub aceita e precisará de outro lugar.
- O gabarito e a pergunta não são copiados: para dar a nota de novo é preciso o arquivo do HotpotQA.
- As chamadas que falharam e deram certo ao repetir não aparecem. A última falha aparece, com o motivo.
- De um erro imprevisto fica só o nome, sem a mensagem, que poderia conter qualquer coisa.
- O piloto em andamento usa a 0.3.0 e continua sem as respostas.

## Alternativas consideradas

1. **Guardar só a resposta extraída.** Rejeitada: não permitiria corrigir a extração, que já teve defeito.
2. **Guardar também o prompt.** Rejeitada: ele se refaz com a configuração, a pergunta e a versão da suíte,
   e multiplicaria o arquivo.
3. **Uma opção para ligar o registro.** Rejeitada: a falta dele só é notada quando já é tarde.
4. **Retomar do meio da repetição.** Fica para depois: as tentativas da repetição cortada ainda são
   descartadas, como na [ADR 0028](0028-cada-repeticao-e-gravada-ao-terminar.md).

## Sustentado por

- `src/mollm_bench/collect.py`
- `src/mollm_bench/release.py`
- `src/mollm_bench/cli.py`
- `scripts/experiments.py`
- `tests/test_attempts.py`
- `docs/evidence/T04u-red.txt`
