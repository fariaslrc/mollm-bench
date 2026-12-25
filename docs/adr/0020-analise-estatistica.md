# ADR 0020: a análise estatística é calculada aqui, com a biblioteca padrão

- **Data:** 22/12/2026
- **Status:** aceita. Implementada em `src/mollm_bench/analysis.py`. O ponto 4 está
  incompleto: repartir os postos não basta, e a [ADR 0038](0038-friedman-com-correcao-de-empates.md)
  acrescenta a correção de empates. O ponto 6 mudou com as ADRs [0039](0039-desenho-do-estudo.md) e
  [0043](0043-analise-por-tarefa-e-cenario.md): o bloco é a semente, dentro de cada tarefa e cenário, e os testes
  principais têm a correção de Holm.

## Contexto

A seção 5 de `docs/protocolo.md` fixa o que o artigo precisa reportar: Friedman sobre os postos
médios por execução com α = 0,05, pós-teste de Nemenyi com diagrama de diferença crítica, tamanho
de efeito Â12 de Vargha-Delaney para todo par destacado no texto, e dispersão em toda tabela.

Nada disso existia no repositório. O caminho óbvio seria importar `scipy.stats`, e ele tem um custo
que não é óbvio.

1. **O pacote declara `dependencies = []`** e o portão roda offline. Trazer SciPy para calcular um
   valor-p faria o portão depender de uma pilha científica inteira para verificar quatro fórmulas.
2. **O número do artigo passaria a depender da versão instalada.** `scipy.stats.friedmanchisquare`
   mudou de correção de empates entre versões; um revisor que rodasse o script dois anos depois
   poderia obter outro valor-p sem que nada no repositório tivesse mudado.
3. **O portão proíbe teste contra implementação de terceiro.** `CONTRIBUTING.md` manda testar
   modelo e estatística contra verdade conhecida. Comparar a nossa saída com a do SciPy é testar
   duas implementações uma contra a outra, não contra a verdade.

Há um ponto em que isso não se aplica: a constante crítica da amplitude estudentizada, que o
Nemenyi usa. Ela não tem forma fechada elementar.

## Decisão

1. **Friedman, Nemenyi, Â12 e dispersão são calculados no pacote**, só com a biblioteca padrão, em
   `src/mollm_bench/analysis.py`.
2. **A cauda qui-quadrado é a gama incompleta regularizada**, por série abaixo da transição e por
   fração continuada acima dela. Os testes a prendem às formas fechadas que existem para um, dois e
   quatro graus de liberdade: `erfc(sqrt(x/2))`, `exp(-x/2)` e `exp(-x/2)(1 + x/2)`.
3. **As constantes de Nemenyi são uma tabela publicada**, de dois a dez tratamentos, para α de 0,05
   e 0,10, com a fonte citada no próprio módulo. Pedir um α fora da tabela é erro, não
   interpolação: interpolar uma constante crítica inventaria precisão que a tabela não tem.
4. **Empate reparte os postos que ocupa.** É o que mantém a soma dos postos de um bloco em
   `k(k+1)/2` qualquer que seja o empate, que é a suposição de onde sai a estatística de Friedman.
5. **Um desenho desbalanceado é recusado, não remendado.** `metric_table` levanta `ValueError`
   quando falta uma execução em um bloco, ou quando o mesmo algoritmo aparece duas vezes no mesmo
   bloco. Friedman compara algoritmos sobre os mesmos blocos; preencher a falta por média
   responderia uma pergunta que ninguém fez.
6. **O bloco é o par cenário e semente**, e o posto é tomado dentro do bloco. É isso que deixa o
   teste cego para um cenário ser mais difícil que outro: só a ordem dentro do bloco informa.
7. **A dispersão acompanha o centro.** `dispersion` devolve contagem, média, mediana, desvio
   amostral e amplitude interquartil juntos, para que uma tabela com média sozinha fique
   desconfortável de escrever.

## Consequências

- O portão continua offline e sem dependência de execução. A análise do artigo roda em qualquer
  Python 3.11 ou mais novo, sem instalar nada.
- Cada número do artigo tem um teste contra verdade conhecida, não contra outra biblioteca.
- A tabela de Nemenyi limita a comparação a dez algoritmos. O protocolo prevê dez; o décimo
  primeiro exigiria estender a tabela, e isso é decisão nova.
- Não há correção de Iman-Davenport nem pós-teste de Holm aqui. Se o artigo os quiser, são tarefa
  própria, com a sua ADR.
- Â12 é devolvido sem rótulo de magnitude. Chamar 0,56 de "pequeno" é convenção de um artigo de
  2000, e o leitor deste trabalho recebe o número.

## Alternativas consideradas

1. **`scipy.stats`.** Rejeitada pelos três motivos do contexto. Continua sendo a escolha certa para
   quem só quer o valor-p uma vez, e nada impede um revisor de conferir com ela.
2. **Tabela de valores críticos de qui-quadrado em vez da cauda.** Rejeitada: devolveria apenas
   "passou ou não" em α fixo, e o artigo reporta valor-p.
3. **Monte Carlo para a distribuição de Friedman.** Rejeitada: acrescentaria variância de
   estimador a um estudo que já tem ruído de medição, para uma estatística que tem aproximação
   assintótica conhecida e aceita.
4. **Preencher bloco faltante com a média do algoritmo.** Rejeitada: inventa execução que não
   houve, e o viés vai na direção de quem rodou menos.

## Sustentado por

- `src/mollm_bench/analysis.py`
- `tests/test_analysis.py`
- `docs/protocolo.md`
- `docs/evidence/T10a-red-differential.txt`
