# ADR 0006: montagem de prompt, voto e laço de agente

- **Data:** 20/12/2026
- **Status:** aceita. Implementada em `src/mollm_bench/pipeline.py`; nenhuma coleta executada.

## Contexto

`prompt_variant`, `samples` e `max_steps` eram rótulos no espaço de busca. Para que o release
signifique alguma coisa, cada um precisa de comportamento definido, fixo e versionado. Duas
coletas que digam `prompt_variant = "cot"` querendo dizer textos diferentes produzem frentes
incomparáveis.

## Decisão

1. **`cot` e `cot_self_consistency` compartilham o mesmo prompt.** O que as separa é a agregação
   por voto entre amostras, não a redação. Assim, qualquer diferença medida entre as duas é
   atribuível ao voto, e a nada mais.
2. **Os exemplos de few-shot são fixos e versionados** no código. Exemplos sorteados por execução
   tornariam `prompt_variant = "few_shot_3"` uma variável aleatória disfarçada de configuração.
3. **Protocolo de resposta explícito.** O modelo responde `Answer: <resposta>` ou pede
   `SEARCH: <consulta>`. Sem marcador, a extração cai na última linha não vazia, em vez de
   descartar a tentativa; uma resposta certa sem o formato pedido continua sendo uma resposta
   certa. Desde a versão 0.2.0, `SEARCH:` só é oferecido quando há recuperação
   ([ADR 0025](0025-busca-so-e-oferecida-com-recuperacao.md)) e, desde a 0.3.0, quando resta um
   passo para usá-la ([ADR 0026](0026-sem-busca-no-ultimo-passo.md)). Desde a 0.4.0, a linha da
   resposta pede só a resposta, sem frase ([ADR 0029](0029-resposta-curta-pedida-no-prompt.md)).
   Desde a 0.5.0, `cot` escreve antes uma linha `Reasoning:`
   ([ADR 0030](0030-cot-escreve-o-raciocinio-antes.md)).
4. **O laço de agente acumula passagens.** Cada `SEARCH` recupera de novo e soma ao contexto, até
   `max_steps` gerações. Esgotar os passos é falha, e a tentativa continua pagando o que gastou.
5. **O voto compara respostas normalizadas.** Votar em texto cru separaria `The Arthur's Magazine`
   de `arthur's magazine` e entregaria a eleição a uma minoria.
6. **`samples` é ignorado em temperatura zero**, porque a forma canônica do espaço o desativa ali.
   O executor obedece ao espaço, em vez de pagar cinco vezes por cinco respostas idênticas.
7. **Erro levantado e falha reportada são coisas diferentes.** Uma resposta que volta marcada como
   falha carrega o custo que o provedor cobrou, e esse custo é mantido. Uma exceção não carrega
   consumo algum, e nada lhe é atribuído: inventar um número ali colocaria um palpite dentro do
   objetivo de custo.

## Consequências

- O que `prompt_variant` significou em um release fica legível no código daquele release, e muda
  com versão, não em silêncio.
- O protocolo `Answer:` e `SEARCH:` favorece modelos que seguem formato. Isso é uma propriedade
  medida, não um defeito escondido, e precisa ser dito no artigo.
- A recuperação dentro do laço usa a consulta do passo, não a pergunta original, o que é o
  comportamento multi-hop pretendido e também o que torna `max_steps` custoso de verdade.
- `AssertionError` não é capturado pelo laço. Um arreio quebrado não é falha de provedor, e
  engoli-lo deixava teste passar por motivo errado. Foi exatamente assim que esta guarda nasceu,
  durante a evidência diferencial desta tarefa.

## Alternativas consideradas

1. **Prompts diferentes para `cot` e `cot_self_consistency`.** Rejeitada: confunde duas variáveis
   em uma, e nenhuma conclusão sobre voto sobreviveria à crítica.
2. **Descartar respostas sem o marcador.** Rejeitada: transformaria falha de formato em erro de
   conteúdo e inflaria artificialmente a taxa de falha.
3. **Voto por texto cru.** Rejeitada pelo motivo da decisão 5.

## Sustentado por

- `src/mollm_bench/pipeline.py`
- `tests/test_pipeline.py`
- `docs/coleta.md`
