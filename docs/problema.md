# Formalização do problema

## 1. O que se decide

Um pipeline de LLM é uma composição de escolhas discretas e contínuas que o engenheiro faz antes de
qualquer execução: qual modelo chamar, como montar o prompt, se e como recuperar contexto, quantas
amostras agregar, quantos passos de agente permitir. Chamamos essa escolha de **configuração** e a
denotamos por `c`.

O conjunto de configurações admissíveis é o espaço de busca `C`, definido em
[`src/mollm_bench/space.py`](../src/mollm_bench/space.py).

### 1.1 Espaço de busca

| Parâmetro | Tipo | Domínio na versão 1 |
| --- | --- | --- |
| `model` | categórico | conjunto fechado de modelos servidos, fixado no release da suíte |
| `prompt_variant` | categórico | `zero_shot`, `few_shot_3`, `cot`, `cot_self_consistency` |
| `temperature` | contínuo | [0.0, 1.0] |
| `samples` | ordinal | {1, 3, 5} |
| `retriever` | categórico | `none`, `bm25`, `dense`, `hybrid` |
| `top_k` | ordinal | {1, 3, 5, 10, 20} |
| `chunk_size` | ordinal | {256, 512, 1024} |
| `reranker` | binário | {0, 1} |
| `max_steps` | ordinal | {1, 2, 4, 8} |

O espaço é **misto**: categórico sem ordem natural, ordinal e contínuo convivem. Essa é a primeira
dificuldade que ele impõe a operadores de variação pensados para espaços contínuos, e é parte do que
torna a suíte interessante como benchmark.

Dependências condicionais existem e são explícitas: `top_k`, `chunk_size` e `reranker` só têm efeito
quando `retriever` é diferente de `none`, e `samples` só tem efeito quando `temperature` é maior que
zero. A suíte trata configurações que diferem apenas em parâmetros inativos como **a mesma
configuração canônica**, para que o espaço não seja artificialmente inflado por réplicas.

## 2. O que se otimiza

Para uma tarefa `T` com conjunto de avaliação fixo, cada configuração é medida em quatro objetivos,
todos de minimização:

| Objetivo | Definição | Unidade |
| --- | --- | --- |
| `f1` | erro na tarefa, igual a `1 - qualidade` | adimensional, [0, 1] |
| `f2` | custo por mil execuções | USD |
| `f3` | latência p95 por execução | segundos |
| `f4` | instabilidade, desvio padrão da qualidade entre repetições | adimensional |

A escolha de `f4` merece atenção. Em sistemas em produção, duas configurações com a mesma qualidade
média não são equivalentes quando uma delas oscila entre acertos e falhas. Instabilidade é um
objetivo de primeira classe, não um detalhe de medição, e sua presença torna o problema
genuinamente de **muitos objetivos** quando combinada às restrições abaixo.

## 3. Restrições

| Restrição | Forma | Origem |
| --- | --- | --- |
| `g1` | latência p95 ≤ `L_max` | acordo de nível de serviço |
| `g2` | taxa de falha ou recusa ≤ `r_max` | requisito de confiabilidade |
| `g3` | custo por mil execuções ≤ `B` | orçamento, opcional por cenário |

As restrições são **duras** e definem cenários nomeados (por exemplo `realtime`, `batch`,
`low_budget`), para que resultados sejam comparáveis entre trabalhos. Um cenário é um conjunto fixo
de limiares, versionado junto da suíte.

Essa estrutura coloca o problema na classe de otimização **restrita, de muitos objetivos e cara**,
exatamente onde algoritmos baseados em decomposição e assistidos por modelos substitutos têm algo a
provar.

## 4. O modelo de ruído

Esta é a decisão que define a suíte, registrada em
[`docs/adr/0001-benchmark-tabular-com-repeticoes.md`](adr/0001-benchmark-tabular-com-repeticoes.md).

Para cada configuração canônica `c`, a coleta executa `R` repetições independentes e armazena
**todas elas**, não a média. Uma avaliação `evaluate(c, rng)` devolve uma repetição sorteada, não o
valor esperado.

Três consequências:

1. O benchmark é **ruidoso**, como o problema real é. Um algoritmo que reavalia uma solução recebe
   um valor diferente, e precisa decidir se gasta orçamento nisso.
2. O benchmark é **reproduzível**. Dada a mesma semente, a sequência de valores devolvidos é
   idêntica, em qualquer máquina, sem chamada de API.
3. A **verdade de referência** existe: a média sobre as `R` repetições, usada apenas na análise,
   nunca disponível ao algoritmo durante a busca. É contra ela que se mede o quanto o ruído enganou
   cada método.

O item 3 é o que um benchmark ao vivo não oferece e um benchmark sintético não torna realista.

## 5. Por que não a média, a grade completa ou a API ao vivo

- **A média** elimina o ruído, que é metade da dificuldade do problema, e tornaria a suíte mais uma
  função determinística entre tantas.
- **A grade completa** é inviável: o produto dos domínios acima, com `temperature` discretizada em
  onze pontos, passa de um milhão de configurações por tarefa. A amostragem planejada está em
  [`docs/adr/0003-amostragem-planejada.md`](adr/0003-amostragem-planejada.md).
- **A API ao vivo** inviabiliza comparação justa: preços mudam, modelos são substituídos e nenhum
  revisor consegue reproduzir o experimento um ano depois.

## 6. O que a suíte não resolve

- Não decide prompts: `prompt_variant` escolhe entre variantes fixas e versionadas, não as gera.
- Não generaliza entre tarefas sem medição: cada tarefa `T` é uma instância própria do problema.
- Não substitui avaliação humana de qualidade; usa métricas automáticas das tarefas escolhidas, com
  todas as limitações que elas carregam.
