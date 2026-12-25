# ADR 0021: as figuras são SVG escritas aqui, e o relatório sai de um comando

- **Data:** 22/12/2026
- **Status:** aceita. Implementada em `src/mollm_bench/figures.py` e `src/mollm_bench/report.py`. Os pontos 8 e 9
  mudam com a [ADR 0043](0043-analise-por-tarefa-e-cenario.md): a referência vem do release, por `--release`, e não
  da linha de comando.

## Contexto

`docs/protocolo.md` faz uma promessa forte em reprodutibilidade: toda figura e toda tabela do
artigo saem de um script versionado, e nenhum número é digitado à mão. Até aqui a promessa não
tinha nada que a sustentasse.

O caminho óbvio seria matplotlib. Ele tem três custos.

1. **Dependência de execução.** O pacote declara `dependencies = []` e o portão roda offline, como
   fixado na [ADR 0020](0020-analise-estatistica.md). Uma figura não justifica trazer uma pilha
   gráfica inteira para dentro do portão.
2. **PNG não tem diff.** Um binário no repositório muda inteiro a cada regeração, e o revisor não
   consegue ver o que mudou entre duas versões de uma figura. É exatamente a situação que o
   `CONTRIBUTING.md` evita em todo o resto.
3. **O arquivo muda sem que nada mude.** Fonte, versão da biblioteca e sistema operacional alteram
   bytes do PNG sem alterar um número. O histórico encheria de ruído.

Há também uma pergunta de teste. Um teste que verifica como um desenho se parece é um teste que
ninguém mantém.

## Decisão

1. **A figura é um objeto antes de ser um arquivo.** `figures.py` monta uma lista de marcas em
   coordenadas da figura (`Line`, `Text`, `Dot`) e só depois escreve o SVG. O teste verifica onde
   um valor caiu, não como o traço ficou.
2. **SVG, escrito à mão, só com a biblioteca padrão.** É texto: duas versões de uma figura diferem
   por um diff que o revisor lê.
3. **Todo rótulo é escapado na saída.** Um algoritmo chamado `a<b` não fecha uma tag. Está preso em
   teste.
4. **Formas, não cores.** Quatro marcas distinguíveis em impressão preto e branco, porque é assim
   que a figura chega ao revisor do journal.
5. **Todo eixo carrega números.** Um gráfico de que não se lê um valor é um desenho, não uma
   figura, e não pode ser conferido contra a tabela ao lado.
6. **`Dot` carrega um papel.** Uma marca de legenda usa a mesma forma de uma medição; sem o papel,
   contar os pontos de um gráfico incluiria a legenda, e nenhum teste distinguiria os dois.
7. **Os postos chegam ordenados ao diagrama de diferença crítica.** Ordenar dentro da função
   renumeraria os algoritmos em silêncio e desenharia as barras sobre os nomes errados.
8. **O relatório é um comando.** `python -m mollm_bench.report <execucoes> --out <dir>
   --reference ...` escreve `tables.md` e as figuras. Quem quiser conferir um número do artigo roda
   o comando sobre o mesmo arquivo de execuções.
9. **O ponto de referência do hipervolume é obrigatório.** A [ADR 0010](0010-metricas-do-estudo.md)
   diz que ele é escolhido uma vez e escrito no release. O comando recusa rodar sem ele, em vez de
   derivá-lo das frentes que está medindo.
10. **Métrica indefinida em alguma execução não é ranqueada.** Ela aparece com a sua dispersão e o
    seu `n`, e o relatório diz por que não há Friedman. Um desenho com buraco compararia
    algoritmos sobre blocos diferentes.
11. **O erro de crença nunca é ranqueado.** Ele tem sinal: positivo é otimismo, negativo é azar.
    Ordenar os dois inventaria uma preferência que o estudo não tem.
12. **O relatório gerado é em português**, como todo documento do repositório; os nomes de arquivo
    continuam em inglês.

## Consequências

- O portão continua offline, e qualquer Python 3.11 regenera figura e tabela sem instalar nada.
- O desenho é simples por construção. Contorno, superfície e eixo logarítmico não existem aqui; se
  o artigo precisar de um, é decisão nova, com a sua ADR.
- O SVG entra no LaTeX por conversão, não direto. É um passo a mais na submissão, e ele é
  determinístico.
- A projeção mostra dois objetivos de quatro. Toda figura de frente precisa dizer isso na legenda
  do artigo, e a limitação está em `docs/protocolo.md`.

## Alternativas consideradas

1. **matplotlib.** Rejeitada pelos três custos do contexto. Continua sendo o certo para explorar um
   resultado na mão; o que não pode é estar no caminho do portão.
2. **PNG versionado.** Rejeitada: sem diff, e muda sem que nada mude.
3. **Figura em TikZ.** Rejeitada por ora: exigiria LaTeX no portão para verificar que compila, o
   que é a mesma dependência que estamos evitando, do outro lado.
4. **Teste por comparação de imagem de referência.** Rejeitada: prende a suíte a um renderizador e
   quebra por antialiasing, sem dizer nada sobre o número que a figura mostra.

## Sustentado por

- `src/mollm_bench/figures.py`
- `src/mollm_bench/report.py`
- `tests/test_figures.py`
- `tests/test_report.py`
- `examples/study_report.py`
- `docs/evidence/T10b-exemplo/tables.md`
- `docs/protocolo.md`
