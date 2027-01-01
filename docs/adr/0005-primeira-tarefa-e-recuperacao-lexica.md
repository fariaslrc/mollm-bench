# ADR 0005: HotpotQA distractor como primeira tarefa, com recuperação léxica local

- **Data:** 20/12/2026
- **Status:** aceita. Implementada em `src/mollm_bench/hotpotqa.py` e `src/mollm_bench/retrieval.py`; nenhuma coleta executada.
  A previsão do GSM8K como tarefa 2 foi substituída pela [ADR 0054](0054-finqa-e-mbpp.md).

## Contexto

A primeira tarefa decide o que o primeiro release mede, e um critério decide quase sozinho: a
tarefa precisa manter o espaço de busca vivo. Com `retriever = "none"`, a forma canônica desativa
`top_k`, `chunk_size` e `reranker` de uma vez. Uma tarefa sem recuperação colapsa três das nove
dimensões, e boa parte da dificuldade que justifica a suíte desaparece com elas.

Os outros critérios: pontuação objetiva, custo baixo por chamada e nenhuma infraestrutura a montar.

## Decisão

1. **HotpotQA, modo distractor**, é a tarefa 1. Os parágrafos candidatos viajam com a pergunta,
   então a recuperação é real e local, sem índice da Wikipédia. As perguntas são multi-hop, o que
   dá sentido a `max_steps`. A pontuação é exata, por correspondência exata ou F1 de tokens, sem
   juiz baseado em modelo.
2. **Nenhum juiz LLM**, em nenhuma tarefa. Um juiz injeta ruído de avaliador dentro de `f1`, e
   então `f4` passa a medir a instabilidade do juiz em vez da instabilidade da configuração,
   justamente a métrica que sustenta a RQ2.
3. **A métrica é propriedade da instância da tarefa**, e entra no nome dela. Um release medido sob
   correspondência exata não é comparável a um medido sob F1.
4. **A recuperação implementada é léxica**: fragmentação por sentenças inteiras, BM25 e um
   reordenador por cobertura de termos, tudo em Python puro. `dense` e `hybrid` exigem um
   embedder, que é chamada de provedor, e são recusados em vez de simulados.

## Consequências

- O primeiro release cobre um **subespaço**: as configurações com `retriever` em `dense` ou
  `hybrid` ficam de fora enquanto não houver embedder. Isso precisa constar do manifesto e do
  artigo, porque muda o que a frente de Pareto daquele release significa.
- O reordenador por cobertura é fraco de propósito e nomeado como tal. Um reordenador do tipo
  cross-encoder é chamada de provedor e pertence ao executor, não a este módulo. Sem esse nome
  explícito, dois releases diriam `reranker = 1` querendo dizer coisas diferentes.
- Fragmentar sem cortar sentenças mantém intacta a evidência que uma pergunta multi-hop exige, ao
  custo de respeitar `chunk_size` apenas como teto aproximado quando uma sentença o excede.
- Nenhum arquivo do dataset é versionado aqui. O carregador lê o JSON oficial que você baixou, e a
  amostragem é determinística sob semente, com o subconjunto registrado no manifesto.

## Alternativas consideradas

1. **GSM8K primeiro.** Rejeitada como tarefa 1 pelo colapso das três dimensões de recuperação.
   Permanece como tarefa 2, onde o contraste com a tarefa 1 é exatamente o ponto.
2. **HotpotQA com corpus completo.** Rejeitada por enquanto: exige índice da Wikipédia inteira,
   que é infraestrutura própria e adia a primeira medição sem mudar o que ela ensina.
3. **Tarefa de código, como SWE-bench Lite.** Rejeitada como primeira: custo por chamada alto e
   latência longa tornam o piloto caro justamente quando ele serve para medir o custo.

## Sustentado por

- `src/mollm_bench/hotpotqa.py`
- `src/mollm_bench/retrieval.py`
- `tests/test_hotpotqa.py`
- `tests/test_retrieval.py`
- `docs/coleta.md`
