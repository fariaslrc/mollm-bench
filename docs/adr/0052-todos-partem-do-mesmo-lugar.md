# ADR 0052: todos partem do mesmo lugar e ouvem a mesma resposta

- **Data:** 31/12/2026
- **Status:** aceita pelo autor antes de qualquer resultado. Implementada em `src/mollm_bench/study.py`,
  `src/mollm_bench/external.py`, `src/mollm_bench/solvers.py` e `src/mollm_bench/report.py`, na suíte 0.14.0. Refina a
  [ADR 0012](0012-execucao-do-estudo.md) (item 7), a [ADR 0045](0045-uma-regra-para-pontos-ja-lidos.md) e a
  [ADR 0046](0046-metodos-das-bibliotecas.md) (itens 2 e 5), e fecha o que a [ADR 0011](0011-cenarios-nomeados.md)
  deixou em aberto sobre o `batch`.

## Contexto

A tabela da primeira tarefa ficou pronta em 31/12/2026. Cinco dos dez métodos já tinham rodado sobre ela, 930
execuções, sem que ninguém olhasse o desempenho. Antes de abrir qualquer resultado, uma revisão do programa achou o que
segue. Para confirmar, lemos só **quais configurações** cada método visitou.

1. **O começo não era igual.** Cada método espalhava os seus 20 primeiros pontos no cubo contínuo e os ancorava na
   tabela. Um sorteio uniforme no cubo não é uniforme na tabela: nesses 20 pontos, o IM-C-MOEA/D lia um dos três modelos
   em 52% das vezes e quase nunca um pipeline sem busca (1%, contra 21% do catálogo). O método proposto sorteava direto
   da tabela. A diferença viria da suíte, e não da busca.
2. **A grade não percorria a tabela.** Ela lia as primeiras linhas. Com 50 avaliações, só um modelo; com 200, dois, e
   nunca o terceiro.
3. **O ruído não era o mesmo.** O sorteio dependia da ordem das avaliações. Dois métodos só ouviam a mesma resposta se
   lessem a mesma configuração no mesmo passo. Nas execuções conferidas, 598 de 2.880 leituras coincidiram (21%), o
   acaso entre cinco repetições. O protocolo prometia o contrário.
4. **O NSGA-III não se repetia.** Quando duas soluções inviáveis empatam, o torneio do pymoo 0.6.2 sorteia com um
   gerador sem semente. Foram 74 sorteios assim em seis execuções de 60 avaliações. NSGA-II e SMS-EMOA não têm o problema.
5. **O relatório aceitava demais.** O Â12 de uma métrica indefinida saía só das execuções que deram certo, o que premia
   quem falha. Qualquer conjunto de execuções recebia o título de teste principal, e uma parada antes do orçamento
   passava em silêncio.

## Decisão

1. **Os oito métodos que aprendem começam pelas mesmas 20 configurações**, sorteadas da tabela sem reposição. Só a
   semente decide o sorteio. Vale para os três do pymoo, os dois do BoTorch, o IM-C-MOEA/D, o proposto e a ablação. O
   solver recebe essas configurações como recebe qualquer outra. A busca aleatória segue com o seu próprio sorteio.
2. **A grade anda em passos regulares:** a leitura `i` é a linha `⌊i × linhas / orçamento⌋`.
3. **A resposta depende da semente, da configuração e de quantas vezes ela já foi lida**, e de nada mais. Dois métodos
   que leem a mesma configuração, na mesma semente, ouvem o mesmo.
4. **O torneio do NSGA-III é escrito aqui**, com a regra do pymoo e o gerador da execução.
5. **O Â12 só existe onde nenhuma das execuções do par ficou de fora.**
6. **Só o desenho do protocolo se chama teste principal:** os dez métodos, as sementes 1 a 31 e 200 avaliações gastas por
   inteiro. O resto sai com o título "fora do desenho". Quem para antes do orçamento é nomeado.
7. **O `batch` fica, declarado sem restrição ativa nesta tarefa.** As 432 configurações cumprem os seus limites. Os
   limites foram publicados antes da coleta, e trocá-los agora seria escolhê-los depois de ver os dados.
8. **Todos os métodos mudam de versão**, e as 930 execuções antigas são descartadas sem serem lidas.

## Consequências

- O que um método ganha sobre outro vem do que ele faz depois da vigésima leitura.
- A comparação por sementes fica mais precisa onde os métodos leem as mesmas configurações.
- O regime de 50 deixa de ser o começo da execução de 200 para a grade. Para os outros, continua sendo.
- O começo comum tira do IM-C-MOEA/D e dos métodos das bibliotecas o sorteio inicial dos seus autores. O porte não
  muda: recebendo as mesmas respostas, propõe os mesmos pontos.
- **`batch` e `low_budget` se repetem:** as 395 configurações viáveis no segundo também o são no primeiro. Três cenários
  da mesma tarefa não são três confirmações independentes, e o artigo diz isso.
- **Rejeitar o teste de Friedman não diz que os métodos de busca diferem entre si.** Basta uma referência ruim. Só os
  pares de Nemenyi dizem quem difere de quem, e o relatório avisa.
- Os números das ADRs 0044 a 0047 são de antes destas regras. Já eram diagnóstico em tabelas inventadas.

## Limitações

- A revisão aconteceu depois de ver a tabela coletada. As regras de começo e de ruído valem para todos, mas quem as
  escolheu conhecia os dados, e não o desempenho de nenhum método.
- A mesma semente repete a execução com as mesmas bibliotecas e no mesmo sistema. Os métodos do BoTorch podem divergir no
  arredondamento entre máquinas, e por isso cada um roda inteiro em um só lugar.

## Alternativas consideradas

1. **Manter e declarar o começo de cada um.** Rejeitada: o desvio é conhecido e não pertence a nenhum algoritmo.
2. **Dar o começo comum também à busca aleatória.** Rejeitada: ela não aprende, e um começo sorteado da tabela é o que ela
   já tem.
3. **Apertar os limites do `batch`.** Rejeitada no item 7.
4. **Tirar o `batch` do estudo.** Rejeitada: mudaria a família de nove testes fixada antes dos dados.

## Sustentado por

- `src/mollm_bench/study.py`
- `src/mollm_bench/external.py`
- `src/mollm_bench/solvers.py`
- `src/mollm_bench/report.py`
- `tests/test_study.py`
- `tests/test_external.py`
- `tests/test_report.py`
- `tests_solvers/test_libraries.py`
- `docs/evidence/T17h-red.txt`
- `docs/evidence/T15c-coleta-completa.txt`
