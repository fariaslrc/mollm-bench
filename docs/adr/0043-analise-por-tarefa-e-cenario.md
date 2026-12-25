# ADR 0043: a análise por tarefa e cenário, contra uma régua que vem da tabela

- **Data:** 24/12/2026
- **Status:** aceita. Implementada em `src/mollm_bench/yardstick.py`, `src/mollm_bench/analysis.py`,
  `src/mollm_bench/study.py` e `src/mollm_bench/report.py`, antes de qualquer comparação entre algoritmos.
  Conferida com contas à mão e em mundos inventados; NÃO MEDIDO em um estudo real, porque nenhum rodou ainda.

## Contexto

A [ADR 0039](0039-desenho-do-estudo.md) mandou testar cada tarefa e cada cenário em separado, com a correção de
Holm. Ao implementar, seis defeitos apareceram no caminho entre as execuções e as tabelas:

1. **O relatório juntava os cenários.** A mesma semente traz os mesmos sorteios em todos eles. Em
   [simulação](../evidence/T16-premissas.txt), métodos iguais seriam declarados diferentes em 46% das vezes, em vez
   de 5%.
2. **A referência do hipervolume era digitada no comando.** O protocolo ainda a definia pelas frentes dos
   métodos, o que a [ADR 0010](0010-metricas-do-estudo.md) proíbe.
3. **O IGD+ somava segundos, dólares e proporções.** O resultado dependia da unidade: pôr os objetivos na mesma
   escala inverteu a ordem em 20 de 144 pares de execuções.
4. **O orçamento até o alvo contava o que foi visto, e não o que foi entregue.** Pontos fora do limite e sorteios de
   sorte valiam. Em 15 de 96 execuções, o alvo aparecia como atingido sem nunca ter sido entregue.
5. **O erro de crença misturava duas coisas.** A [ADR 0042](0042-catalogo-e-ruido.md) mostrou que a instabilidade
   pode dominá-lo.
6. **`python -m mollm_bench.report` não fazia nada.** Faltavam as duas linhas que chamam o programa, e ele terminava
   com sucesso. Os testes chamavam a função direto e não viram.

## Decisão

### O teste

1. **Um teste de Friedman por tarefa e cenário**, com as sementes como blocos. Uma tabela que misture dois deles é
   recusada, assim como métodos faltando ou orçamentos diferentes.
2. **Holm sobre os nove testes planejados.** Os que ainda não existem contam como se nada dissessem (p = 1). Com
   isso, o que for rejeitado com uma tarefa só não deixa de ser quando as outras chegarem.
3. **Nemenyi e o seu diagrama só aparecem onde o teste corrigido rejeita**, e só para a métrica principal.
4. **As métricas secundárias trazem o p sem correção**, com o aviso de que não sustentam conclusão sozinhas.

### A régua

A suíte mede todas as configurações, então a frente verdadeira de cada tabela é conhecida. **A régua sai dela, e de
nenhuma execução:**

5. **Frente verdadeira:** as configurações viáveis e não dominadas, lidas pela média. Substitui a "melhor frente
   conhecida", que mudaria com a lista de métodos.
6. **Ponto de referência:** o pior valor dessa frente em cada objetivo, mais 10% da amplitude dela. Se a frente não
   varia em um objetivo, vale a amplitude das configurações viáveis; se nem elas variam, vale 1.
7. **O hipervolume é relatado como fração do da frente verdadeira.** O entregue vai de 0 a 1. O acreditado pode
   passar de 1, e a diferença é o erro de crença. A ordem entre métodos não muda.
8. **O IGD+ é medido na escala da régua:** zero no melhor valor da frente, um na referência.
9. **A referência é gravada no release**, em `reference.json`, por `python -m mollm_bench.yardstick <release>`. O
   relatório recusa um release sem esse arquivo, ou cujo conteúdo não siga dos registros.
10. **O relatório confere as execuções contra a tabela:** se a frente anunciada não vale ali o que a execução
    gravou, ele recusa.

### As duas leituras novas

11. **Orçamento até o alvo:** a primeira avaliação em que o método, se parasse ali, entregaria 95% do hipervolume da
    frente verdadeira. Quem não chega é contado à parte e entra na mediana como mais tarde do que todos.
12. **O erro de crença sai também sem a instabilidade**, com a frente e a referência dos outros três objetivos.

## Consequências

- Cada execução grava a sua tarefa. Um arquivo de execuções sem ela é recusado; nenhum estudo foi publicado assim.
- O comando do relatório troca `--reference` por `--release`.
- O hipervolume ficou de 20 a 30 vezes mais rápido, com o mesmo valor. O estudo completo, com 2.790 execuções, deve
  levar uns 23 minutos no relatório. É uma estimativa.
- A versão da suíte continua 0.12.0: nada do que é medido mudou.
- **A margem de 10% pode decidir o primeiro lugar.** No mundo inventado, passar de 0,1 para 0,5 trocou os dois
  primeiros colocados em dois dos três cenários. Por isso ela está fixada antes dos dados.
- A referência inclui o sorteio que o método viu, como já dizia a ADR 0042.

**Em aberto, com o autor:**

- **Relatar no artigo a ordem também com outra margem**, como análise de sensibilidade. Recomendado.
- **O alvo de 95% pode ser alto demais.** No mundo inventado, poucas execuções chegam a ele, e a mediana diria só
  "mais de 200". A contagem de quem chegou continua informativa. Em tabelas com estrutura, a versão 2 do método
  proposto entregou 98% em média ([ADR 0044](0044-metodo-proposto-orcamento-e-escala.md)), então ele é alcançável.

## Alternativas consideradas

1. **Holm só sobre os testes já feitos.** Rejeitada: o primeiro resultado publicado poderia cair quando a segunda
   tarefa chegasse.
2. **Uma referência única para os três cenários.** Rejeitada: a latência de `batch` chega a 30 s, e nessa escala a
   de `realtime`, até 2 s, quase não pesaria.
3. **Manter a melhor frente dos métodos comparados.** Rejeitada: cada método incluído mudaria a nota dos outros, sem
   necessidade, porque a tabela inteira foi medida.
4. **Exigir que o alvo, uma vez atingido, não se perca.** Nas 96 execuções simuladas, nenhuma o perdeu. Fica a
   definição mais simples.
5. **Não testar as secundárias.** Também seria aceitável. O p sem correção fica como descrição, e o texto o diz.

## Sustentado por

- `src/mollm_bench/yardstick.py`
- `src/mollm_bench/analysis.py`
- `src/mollm_bench/metrics.py`
- `src/mollm_bench/report.py`
- `src/mollm_bench/study.py`
- `tests/test_yardstick.py`
- `tests/test_analysis.py`
- `tests/test_metrics.py`
- `tests/test_report.py`
- `tests/test_study.py`
- `tests/test_structure.py`
- `docs/evidence/T16-red.txt`
- `docs/evidence/T16-mutacoes.txt`
- `docs/evidence/T16-premissas.py`
- `docs/evidence/T16-premissas.txt`
