# ADR 0023: o explorador é uma página só, e todo estado dele é pré-computado

- **Data:** 22/12/2026
- **Status:** aceita. Implementada em `src/mollm_bench/explorer.py`.

## Contexto

O T11 promete um explorador interativo da frente de Pareto: alguém move os tetos de latência,
falha e custo e vê quais configurações continuam viáveis e quais formam a frente.

A promessa é de leitura, não de busca. Quem abre o explorador quer entender o que foi medido, com
a restrição que *ele* tem, e não a que o cenário publicado fixou. É a pergunta que `docs/problema.md`
formaliza e que nenhuma figura estática responde: a frente muda com o teto, e a figura mostra um
teto só.

O caminho óbvio é embutir os dados na página e recalcular em JavaScript a cada movimento do
controle. Isso custa caro de um jeito que não aparece de imediato. Viabilidade e dominância já
existem, testadas, em `mollm_bench.problem` e `mollm_bench.metrics`. Reescrevê-las em JavaScript
cria uma segunda implementação das duas regras centrais do benchmark, e o portão não tem como
verificar nenhuma das duas: não há Node na execução, o pacote declara `dependencies = []` e a
[ADR 0021](0021-figuras-em-svg-escritas-aqui.md) já recusou trazer pilha gráfica para dentro do
portão pelo mesmo motivo.

Uma frente desenhada por uma regra de dominância que diverge da do estudo é pior que nenhuma
frente: ela parece conferida.

## Decisão

1. **Uma página só, sem rede e sem build.** HTML, CSS e JavaScript em um arquivo, que abre por
   `file://`. É o que se anexa a um artigo, se põe num release e se manda por e-mail.
2. **Nenhuma aritmética no navegador.** Python calcula, para cada combinação de tetos, quem é
   viável e quem está na frente, e embute o resultado. O JavaScript faz uma coisa: olha o estado
   pelo índice dos controles e troca a classe de cada marca. É o próprio princípio da suíte
   aplicado à sua interface, como na [ADR 0001](0001-benchmark-tabular-com-repeticoes.md): mede-se
   uma vez, guarda-se, e depois só se repete o que foi guardado.
3. **A escada de tetos é declarada e finita.** Os degraus saem dos valores medidos, não de um
   intervalo arbitrário, e um degrau que não exclui ninguém a mais é descartado. É a mesma regra
   que `check_scenario` aplica a um cenário publicado em `mollm_bench.scenarios`: um limite que não
   exclui nada não é restrição, é enfeite.
4. **O número de estados tem teto, e passar dele é recusa.** Três escadas de `k` degraus são `k³`
   estados. A função recusa acima do limite declarado em vez de escrever uma página de centenas de
   megabytes que ninguém abre.
5. **Os pontos não se movem.** A projeção é calculada uma vez, com os mesmos eixos em todos os
   estados. Mover um teto muda a classificação de uma marca, nunca a posição dela. Um ponto que
   pulasse ao mover o controle se leria como outra medição.
6. **O explorador lê a média de referência**, como o relatório e as figuras, porque viabilidade é
   propriedade da configuração e não de um sorteio. Ele é análise posterior: nenhum algoritmo
   enxerga esta página, e nada aqui entra no caminho da busca.
7. **Todo texto que vem do dado é escapado.** Nome de modelo, valor de parâmetro e rótulo passam
   por escape de HTML. Uma configuração chamada `a<b` não fecha uma tag.
8. **A página mostra a configuração por trás do ponto**, com quantas repetições a sustentam. Uma
   marca sem a configuração atrás é um gráfico bonito que não se confere.
9. **A página gerada é em português**, como todo documento do repositório; os nomes de arquivo e o
   código continuam em inglês.

## Consequências

- O portão verifica o explorador inteiro, porque tudo que ele afirma foi calculado em Python.
- Tetos arbitrários não existem: quem precisa de um teto fora da escada roda o comando de novo com
  outra escada. É a limitação que paga a verificabilidade, e está dita na página.
- O tamanho do arquivo cresce com o número de estados vezes o número de configurações. O teto do
  item 4 é o que impede isso de virar surpresa.
- A projeção mostra dois objetivos de quatro, com a mesma ressalva que a [ADR 0021](0021-figuras-em-svg-escritas-aqui.md)
  já registra para as figuras do artigo.
- Sem framework e sem dependência, a página não envelhece com a versão de ninguém.

## Alternativas consideradas

1. **Recalcular em JavaScript.** Rejeitada: duplica viabilidade e dominância fora do alcance do
   portão. É a alternativa mais natural e a mais cara.
2. **Um servidor pequeno.** Rejeitada: deixa de ser um artefato que se anexa, e passa a exigir que
   alguém o mantenha no ar para o artigo continuar conferível.
3. **Notebook com widget.** Rejeitada: traz dependência, não abre para quem só tem navegador, e o
   estado deixa de ser reproduzível a partir do arquivo.
4. **Pré-computar apenas os três cenários publicados.** Rejeitada: isso é uma figura estática com
   três abas, e não responde à pergunta que o T11 existe para responder.

## Sustentado por

- `src/mollm_bench/explorer.py`
- `tests/test_explorer.py`
- `docs/protocolo.md`
