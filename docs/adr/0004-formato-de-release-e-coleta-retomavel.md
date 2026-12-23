# ADR 0004: formato de release congelado e coleta retomável

- **Data:** 20/12/2026
- **Status:** aceita. Implementada em `src/mollm_bench/release.py` e `src/mollm_bench/collect.py`; nenhuma coleta real executada ainda.

## Contexto

A coleta é a parte cara e a única irreversível: ela gasta dinheiro e mede modelos que vão mudar. Um
processo que perca o progresso na metade paga duas vezes, e uma análise feita meses depois, lendo a
tabela de preços do dia, reescreve em silêncio o experimento de ontem.

Havia três decisões a tomar juntas: o que é uma medição, onde os números ficam, e o que acontece
quando a coleta para no meio.

## Decisão

1. **Uma medição é uma passada completa** da configuração sobre os itens da tarefa, sob `k`
   sementes, e dela saem os quatro objetivos de uma vez. Repetir a medição `R` vezes é o que produz
   as repetições que a suíte guarda.
2. **Um release é um diretório** com `manifest.json` e `records.jsonl`. O manifesto congela o que
   era verdade na coleta: versão do esquema, versão do espaço, tarefa, sementes, modelos, **preços
   do dia** e data. O arquivo de registros é JSON por linha, apenas acrescentado.
3. **O leitor recusa o que não conhece.** Esquema desconhecido ou release medido contra outra
   versão do espaço levantam `IncompatibleRelease`, em vez de interpretar na marra.
4. **A coleta é retomável.** `already_collected` devolve as chaves canônicas já presentes, e a
   coleta pula o que já foi pago. Desde a [ADR 0027](0027-retomada-so-nas-mesmas-condicoes.md), só
   nas mesmas condições.
5. **O custo é estimado antes.** `estimate_cost` devolve número de chamadas e dólares, de forma
   deliberadamente grosseira: uma coleta é abortada por ordem de grandeza, não por arredondamento.

## Consequências

- Um release continua legível e interpretável anos depois, que é o requisito que separa um
  benchmark de um conjunto de números.
- Acrescentar ao fim torna a retomada trivial e o arquivo auditável: nenhuma linha é reescrita.
- Preços congelados significam que o objetivo `f2` de um release antigo não muda quando a tabela do
  provedor muda. Comparar releases é então uma conversão explícita, e não um acidente.
- O formato não é compacto. Com `R` repetições e dezenas de milhares de configurações o arquivo
  chega a centenas de megabytes, o que é aceitável e compactável.
- Falhas contam. Uma tentativa que falhou custou dinheiro e levou tempo, então entra no custo, na
  latência e na taxa de falha, e pontua zero. Descartá-la deixaria uma configuração instável
  parecer boa por responder menos vezes.

## Alternativas consideradas

1. **Banco relacional.** Rejeitada por enquanto: acrescenta dependência e processo de migração para
   um artefato cujo requisito principal é ser lido por qualquer pessoa, em qualquer linguagem.
2. **Um arquivo por configuração.** Rejeitada: dezenas de milhares de arquivos pequenos são hostis
   a distribuição e a sistemas de arquivos.
3. **Preços lidos na análise.** Rejeitada: torna o experimento irreprodutível por motivo externo ao
   experimento.

## Sustentado por

- `src/mollm_bench/release.py`
- `src/mollm_bench/collect.py`
- `src/mollm_bench/task.py`
- `tests/test_release.py`
- `tests/test_collect.py`
- `docs/coleta.md`
