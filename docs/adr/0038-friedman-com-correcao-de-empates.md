# ADR 0038: Friedman com correção de empates

- **Data:** 24/12/2026
- **Status:** aceita. Implementada em `src/mollm_bench/analysis.py` e `src/mollm_bench/report.py`. Conferida
  com contas feitas à mão e por simulação; NÃO MEDIDO em um estudo real, porque nenhum rodou ainda.

## Contexto

A [ADR 0020](0020-analise-estatistica.md) reparte os postos de um empate e afirma que isso basta para a
estatística de Friedman. Não basta. Repartir mantém a **soma** dos postos, mas o empate diminui a **variância**
deles, e a fórmula usada supõe que nenhum valor se repete. O resultado é uma estatística menor que a devida.

Neste estudo, empates são esperados: a viabilidade só vale sim ou não, e o hipervolume é zero para
todo algoritmo que não entrega solução viável. Em uma [simulação](../evidence/T04x-empates.txt) com 5
algoritmos, 93 blocos e resposta de sucesso ou fracasso:

| Situação | Acusa diferença sem correção | Com correção |
|---|---|---|
| Os cinco são iguais, com 90% de sucesso | 0,0% | 5,4% |
| Um tem 85%, os outros 95% | 0,3% | 71,3% |
| Um tem 80%, os outros 95% | 5,0% | 94,9% |

O teste não inventava diferenças. Ele deixava de ver as que existem.

## Decisão

1. **A estatística usa a variância que os postos têm de fato:** `(k − 1)` vezes a dispersão dos totais, dividido
   pela dispersão dos postos dentro dos blocos. Sem empates, é a mesma fórmula de antes.
2. **Um bloco em que todos empatam não acrescenta evidência**, e o resultado conta quantos foram, em
   `tied_blocks`. O relatório mostra esse número ao lado do total de blocos.
3. **Se todos os blocos empatam, a estatística é zero e o p-valor é 1.** Isso é falta de informação, e não prova
   de igualdade. É o número de blocos empatados que mostra a diferença ao leitor.
4. **Nemenyi não muda.** A diferença crítica supõe postos sem empate, então fica mais larga do que precisaria.
   Pode deixar de ver uma diferença, mas não cria uma.

## Consequências

- Resposta de sucesso ou fracasso não precisa de outro teste: com a correção, Friedman é o Q de Cochran, e com
  dois algoritmos é a estatística de McNemar. Os testes usam essas duas formas como verdade conhecida.
- Friedman pode acusar uma diferença que Nemenyi não localiza. Com muitos empates, isso fica mais provável.
- A versão continua 0.9.0. As condições de medida não mudam, e nenhum estudo foi publicado com a fórmula antiga.
- O p-valor continua vindo da aproximação qui-quadrado, que piora quando sobram poucos blocos sem empate.
- Fica em aberto, para antes do estudo: qual métrica é a principal, como corrigir para várias métricas, e se
  sementes sobre a mesma tabela podem contar como blocos independentes.

## Alternativas consideradas

1. **Retirar os blocos empatados.** Rejeitada: a estatística corrigida já não muda com eles, e retirá-los
   esconderia quantos foram. Os empates parciais continuariam sem correção.
2. **Um teste separado para a viabilidade.** Desnecessária: seria o Q de Cochran, que já é o que sai daqui.
3. **Teste por permutação.** Fica para depois. Dispensa a aproximação, mas acrescenta sorteio à análise.

## Sustentado por

- `src/mollm_bench/analysis.py`
- `src/mollm_bench/report.py`
- `tests/test_analysis.py`
- `tests/test_report.py`
- `docs/evidence/T04x-red.txt`
- `docs/evidence/T04x-mutacoes.txt`
- `docs/evidence/T04x-empates.txt`
