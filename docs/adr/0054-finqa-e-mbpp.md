# ADR 0054: FinQA e MBPP como segunda e terceira tarefas

- **Data:** 01/01/2027
- **Status:** aceita pelo autor em 01/01/2027, com as tarefas, a regra da nota, o isolamento e o critério do piloto, antes
  de baixar qualquer dado e de qualquer modelo responder a estas tarefas. Implementada na suíte 0.15.0,
  com exemplos inventados e os arquivos reais. O contêiner rodou com as soluções de referência, e nenhuma
  falhou. O piloto foi coletado em 02/01/2027: o FinQA e o MBPP foram aceitos. Substitui a parte da
  [ADR 0005](0005-primeira-tarefa-e-recuperacao-lexica.md) que previa o GSM8K como segunda tarefa.

## Contexto

O protocolo pede três famílias: recuperação, já coberta pelo HotpotQA, raciocínio e geração de código. O GSM8K não tem o
que recuperar, e a tabela ficaria com 90 linhas, menos que as 200 avaliações de uma execução. A
[comparação das candidatas](../tarefas-candidatas.md) recomendava o FinQA e o RepoBench. O autor preferiu o MBPP, que
mede se o código funciona, e não só se ele se parece com o certo.

Três fatos pesam no desenho:

1. **O código gerado precisa ser executado para receber nota.** Os autores do HumanEval avisam que a proteção do programa
   deles não é um ambiente isolado de segurança.
2. **O `realtime` aperta as respostas longas.** Com as velocidades da primeira coleta, em 2 segundos cabem cerca de 260
   tokens de resposta no `qwen2.5:3b`, mas só de 108 a 129 nos outros dois modelos
   ([evidência](../evidence/T18-tempo-por-resposta.txt)).
3. **O contexto é curto.** Os experimentos locais que o registraram rodaram com 4.096 tokens, e 1.024 ficam para a
   resposta. O Ollama corta o que passa disso.

## Decisão

### O que não muda

O catálogo de 432 configurações, as 5 repetições, as 50 perguntas, as 2 sementes, os limites dos cenários, o teto de
1.024 tokens e a máquina. O texto enviado no HotpotQA continua idêntico, byte a byte, e um teste garante isso.

### FinQA

- **Perguntas:** a coleta usa a parte de teste, e o piloto usa a de validação. Entram só perguntas com resposta numérica
  ou `yes`/`no`. Se os dados trouxerem também a resposta escrita por pessoas, sai a pergunta em que ela e o resultado do
  programa discordam pela regra abaixo. O filtro olha só os dados, e nunca um modelo.
- **Recuperação:** a página vira três partes: texto anterior, tabela e texto posterior. A unidade é a frase ou a linha da
  tabela, escrita com os nomes das colunas. O fragmentador atual junta unidades até `chunk_size`.
- **Resposta pedida:** um número, na unidade da página, com sinal, `%` quando for porcentagem e ao menos duas casas
  decimais quando não for exato; ou `yes`/`no`.

**A nota vale 1 ou 0:**

1. `yes` e `no` exigem a mesma palavra, sem contar maiúsculas e pontuação.
2. Do número saem `$`, separador de milhar e palavras de unidade. Vale o que vem depois do último `=`. Um número inteiro
   entre parênteses é negativo. Se sobrar mais de um número, a nota é zero: o programa não escolhe pelo modelo.
3. O número acerta se a diferença para o gabarito for de até **1% do gabarito**. Com gabarito zero, a diferença máxima é
   0,00001.
4. Se a resposta traz `%`, ou se a pergunta fala em porcentagem, o valor dividido por 100 também é aceito. O gabarito ora
   guarda 0,125, ora 12,5.
5. Sinal trocado é erro. Escala trocada, como milhões no lugar de unidades, também.

**Não é a métrica oficial**, que exige igualdade na quinta casa do resultado de um programa. O artigo precisa dizer isso e
não pode comparar os números com os publicados.

### MBPP

- **Perguntas:** vêm da versão revisada à mão. A coleta usa as tarefas 11 a 510, e o piloto, as 511 a 600. Sai a tarefa
  cuja solução de referência não passa nos próprios testes, em duas execuções.
- **Recuperação:** a pergunta leva junto exemplos resolvidos das tarefas 601 a 974, escolhidos pelo mesmo BM25: os mais
  parecidos, até 20 exemplos e 8.000 caracteres no total. Cada exemplo tem três unidades indivisíveis: descrição, código
  e testes. Com `chunk_size` pequeno, elas podem se separar.
- **Exemplos fixos do `few_shot_3`:** as tarefas 2, 3 e 4, como no artigo do MBPP.
- **Resposta pedida:** um bloco de código, sem explicação em volta. A pergunta mostra todos os testes, também como no
  artigo. Vale o último bloco; sem bloco, vale o texto inteiro.

**A nota vale 1 se o programa passa em todos os testes em até 10 segundos, e 0 nos outros casos.** Erro de sintaxe é
resposta errada, e não falha do provedor.

**O voto entre amostras** compara os programas pela árvore sintática, sem comentários nem formatação. No FinQA, ele
compara o valor do número, com quatro algarismos. O voto atual apaga pontuação e a palavra `a`, o que não serve para
código.

### Onde o código gerado roda

**Em nenhum computador do autor.** O PC_UFPE só gera e guarda as respostas. A nota é dada depois, no GitHub Actions, em
máquina descartável e sem credencial:

- contêiner sem rede, com disco só de leitura, usuário sem privilégio e limite de memória, processos e tempo;
- o programa só passa se, depois do último teste, escrever um código sorteado naquela execução. Encerrar antes não conta
  como acerto;
- programas iguais na mesma pergunta rodam uma vez só;
- versão do Python e imagem fixas, registradas no release.

Assim, a execução dos testes não entra na latência. A coleta passa a ter dois tempos, gerar e dar nota, e um release sem
nota não pode ser usado no estudo: o manifesto traz `graded: false`, e a análise o recusa. A nota gera outro release e deixa
o original como estava. Se duas execuções do mesmo programa discordam, nada é gravado.

## O piloto e o seu critério, escritos antes dos dados

**Desenho, por tarefa:** três modelos, `zero_shot` e `cot`, uma amostra e um passo. Com `bm25`, `top_k` 5, `chunk_size` 512
e sem reordenador, nas temperaturas 0, 0,3, 0,7 e 1,0; sem recuperação, só na temperatura zero. São 30 configurações, 2
sementes, 2 repetições e até 50 perguntas de validação: no máximo 6.000 tentativas.

**Antes de chamar um modelo**, duas contas nos dados:

| Conferência | A tarefa segue se |
| --- | --- |
| Linhas que são mesmo diferentes | das 432 configurações, ao menos 400 mandam primeiros prompts ou parâmetros de geração diferentes |
| Contexto | nenhum prompt possível, somado aos 1.024 tokens da resposta, passa do contexto configurado |

**Depois do piloto, a tarefa é aceita se tudo isto valer:**

| Conferência | Regra |
| --- | --- |
| Folga | a melhor configuração acerta de 20% a 95%, e a distância entre a melhor e a pior é de ao menos 10 pontos |
| Ruído | em cada modelo, ao menos uma temperatura acima de zero chega a σ de 0,01, com a conta da [ADR 0042](0042-catalogo-e-ruido.md) |
| `realtime` | em ao menos dois modelos, alguma configuração tem p95 médio de até 2 segundos |
| Falhas | em cada modelo, o `zero_shot` falha em até 2% das tentativas |
| Formato | em cada modelo, até 10% das respostas vêm sem número legível ou sem código que o Python consiga ler |
| Nota repetível | dar a nota duas vezes às mesmas respostas não muda nenhuma |

- **Os limiares são escolhas, e não medições.** Foram postos aqui para não serem ajustados depois.
- **Se só o formato falhar**, a redação do prompt pode ser corrigida uma vez, e o piloto inteiro roda de novo, nas mesmas
  perguntas de validação. Elas nunca entram na coleta. Os dois pilotos são publicados.
- **Se outra regra falhar, a tarefa é reprovada** e a decisão volta para o autor. As reservas são o TAT-QA e o RepoBench.
  Os limites dos cenários não mudam para salvar uma tarefa.
- **Nenhum método de busca roda no piloto.** O efeito da recuperação e o tempo são relatados e não decidem.

## O que os dados mostraram, antes de qualquer modelo (01/01/2027)

Os quatro arquivos foram baixados com a autorização do autor, dos commits `0f16e28` (FinQA) e `f46ca83` (MBPP), e ficam
fora do repositório. Os SHA-256 estão na [evidência](../evidence/T18-arquivos.txt), e as contas, em
[linhas e contexto](../evidence/T18-contas-sem-modelo.txt) e [limite dos exemplos](../evidence/T18-limite-dos-exemplos.txt).

| | Validação | Teste |
| --- | --- | --- |
| FinQA: perguntas aceitas | 739 de 883 | 954 de 1.147 |
| MBPP revisado: problemas | 43 | 257 |

- **Linhas distintas: passa.** São 420 das 432 nas duas tarefas, o mesmo que no HotpotQA. O mínimo era 400.
- **Contexto de 4.096: não passa.** Por uma estimativa que tende a exagerar, o maior prompt do MBPP, com a resposta, chega
  a 7.656 tokens, e todos os 300 problemas poderiam passar do limite. No FinQA, o maior chega a 5.141, e 16 perguntas de
  cada parte poderiam passar.
- **A regra do FinQA tira 16% das perguntas** em cada parte. Lendo 90 delas, há gabaritos errados, mas também respostas
  humanas só arredondadas, como `14%` para 0,14464, e quedas escritas sem sinal. A regra fica como foi aprovada. O artigo
  informa quantas saíram e que a seleção favorece perguntas em que as duas respostas coincidem de perto.
- **O piloto do MBPP terá 43 problemas**, todos os que existem na validação revisada.
- **Correção:** esta ADR falava em três testes. Quatro problemas de teste têm quatro ou cinco, e valem todos.

**O contexto é de 8.192 tokens nas duas tarefas**, decidido pelo autor em 01/01/2027. Nenhum prompt possível passa disso, e
nada mais muda. Antes do piloto, é preciso conferir no PC_UFPE, que tem 12 GB de vídeo, se os três modelos continuam
inteiros na placa. A alternativa era ficar em 4.096 e reduzir os exemplos do MBPP de 8.000 para 3.000 caracteres, cerca de 7
por pergunta. Foi rejeitada: `top_k` 10 e 20 quase se confundiriam, e sairiam 16 perguntas de cada parte do FinQA.

## O que o piloto mostrou

Coletado no PC_UFPE em 02/01/2027, em 3 horas, com os três modelos inteiros na placa e 8.192 tokens de contexto.

**O FinQA foi aceito**, em todas as regras ([saída do programa](../evidence/T19-finqa-criterio.txt)):

| Conferência | Medido |
| --- | --- |
| Folga | a melhor configuração acerta 56,5%, e a pior, 0% |
| Ruído | o maior σ de cada modelo fica entre 0,024 e 0,027 |
| `realtime` | os três modelos têm configurações com p95 abaixo de 2 segundos |
| Falhas do `zero_shot` | nenhuma |
| Formato ilegível | de 2,0% a 4,1%, conforme o modelo |
| Nota repetível | refeitas duas vezes as 5.997 notas das tentativas sem falha, nenhuma mudou |

- **A pior configuração é sem recuperação**, como se esperava: a resposta está na página. Só entre as que recuperam, os
  acertos vão de 24% a 56,5%, e a regra dos 10 pontos também valeria.
- **O `cot` do `qwen2.5:7b`, o melhor em acerto, não cabe no `realtime`.** O p95 dele vai de 2,5 a 3,4 segundos.

**O MBPP também foi aceito**, em todas as regras ([saída do programa](../evidence/T19-mbpp-criterio.txt)). A nota saiu do
contêiner, na execução [53314776211](https://github.com/fariaslrc/mollm-bench/actions/runs/53314776211):

| Conferência | Medido |
| --- | --- |
| Folga | a melhor configuração acerta 86,0%, e a pior, 44,8% |
| Ruído | o maior σ de cada modelo fica entre 0,021 e 0,038 |
| `realtime` | os três modelos têm configurações com p95 abaixo de 2 segundos |
| Falhas do `zero_shot` | até 0,3% |
| Formato ilegível | de 0,1% a 0,5%, conforme o modelo |
| Nota repetível | 2.061 programas distintos rodaram duas vezes, e nenhum veredito mudou |

- **A recuperação não mostrou ganho claro no MBPP.** No `qwen2.5:3b` com `cot`, ela coincidiu com menos acertos: de 44,8% a
  58,1%, contra 78,5% sem exemplos. São 43 problemas, e isso não decide nada. A coleta completa dirá.
- **No `realtime`, o `cot` dos dois modelos maiores não coube em nenhum caso do MBPP.** Os p95 vão de 2,9 a 3,5 segundos.
- **Duração das coletas completas:** pelos tempos por tentativa do piloto, contra os da primeira coleta, a estimativa é de 4
  dias para o FinQA e 7 para o MBPP. Ela supõe que as outras configurações cresçam na mesma proporção.

## Consequências

- **O voto perde força no código.** Programas corretos podem ser escritos de muitos jeitos e não se somam. `samples` tende
  a custar mais sem acertar mais. É uma suposição, e a coleta dirá.
- **O `realtime` do MBPP pode ficar estreito**, com poucas linhas dos modelos maiores. O artigo informa quantas.
- **Nota 0 ou 1 tem mais ruído por pergunta** que o F1. O piloto mede.
- **Os modelos podem ter visto o MBPP no treino.** Ele é público desde 2021. A comparação entre configurações continua
  válida; o nível de acerto não deve ser lido como capacidade.
- **Mostrar os testes que dão a nota** permite, em tese, uma resposta que só decora as saídas. É o formato do artigo
  original, e fica declarado.
- `pipeline.py` deixa de conhecer perguntas do HotpotQA: instrução, exemplos, leitura da resposta e voto passam a ser da
  tarefa.
- As respostas do MBPP precisam ir ao repositório para receber nota. Cada envio espera a autorização do autor.

## Pendências

- **Licença:** as páginas não esclarecem a origem das tabelas do FinQA. O repositório publica respostas de modelos e
  identificadores, e não as páginas.
- **Rede do contêiner:** o bloqueio vem das opções do Docker. Nenhum teste separado tentou sair dele.

Resolvidas em 01/01/2027:

- **Soluções de referência do MBPP:** as 427 da versão revisada passaram nos próprios testes, nas duas execuções dentro do
  contêiner ([vereditos](../evidence/T18-referencias-mbpp.jsonl)). Nenhum problema sai: ficam 257 na coleta e 43 no piloto.
- **Contexto da primeira coleta:** foram 4.096 tokens nos três modelos, conferidos no PC_UFPE antes da coleta
  ([conferência](../../experiments/T08/saida/T08_conferencia.txt)). O maior prompt dela teve 2.380 tokens e cabia com a
  resposta.

## Alternativas consideradas

1. **Executar o código no PC_UFPE.** Rejeitada: exigiria instalar e manter um ambiente isolado em um computador acessado
   só a distância, e disputaria a máquina que mede a latência.
2. **Dar nota pela fração dos testes que passam.** Rejeitada: premia programas errados, e um teste pode passar por acaso.
3. **Votar pelo resultado dos testes.** Rejeitada: a escolha entre amostras usaria o gabarito.
4. **Esconder os testes do modelo.** Rejeitada: sem eles, faltam o nome e a assinatura da função.
5. **Levar os 374 exemplos em toda pergunta.** Rejeitada: buscas seguidas passariam do contexto, e o corte seria
   silencioso.
6. **Usar a tolerância oficial do FinQA.** Rejeitada: reprovaria `12,46%` para um gabarito de 0,12464.
7. **Escolher perguntas do teste para o piloto.** Rejeitada: o prompt seria ajustado às perguntas da coleta.

## Sustentado por

- `docs/tarefas-candidatas.md`
- `docs/evidence/T18-tempo-por-resposta.py`
- `docs/evidence/T18-tempo-por-resposta.txt`
- `docs/evidence/T18-mutacoes.txt`
- `docs/evidence/T18-arquivos.txt`
- `docs/evidence/T19-finqa-criterio.txt`
- `docs/evidence/T20-ensaio.txt`
- `experiments/T10/coletar.py`
- `docs/evidence/T19-mbpp-criterio.txt`
- `docs/evidence/T18-referencias-mbpp.jsonl`
- `docs/evidence/T18-contas-sem-modelo.py`
- `docs/evidence/T18-contas-sem-modelo.txt`
- `docs/evidence/T18-limite-dos-exemplos.py`
- `docs/evidence/T18-limite-dos-exemplos.txt`
- `src/mollm_bench/retrieval.py`
- `src/mollm_bench/pipeline.py`
- `src/mollm_bench/finqa.py`
- `src/mollm_bench/mbpp.py`
- `src/mollm_bench/grading.py`
- `tests/test_pipeline.py`
- `tests/test_finqa.py`
- `tests/test_mbpp.py`
- `tests/test_grading.py`
- `tests/test_cli.py`
- `src/mollm_bench/cli.py`
- `src/mollm_bench/release.py`
- `.github/workflows/grading.yml`
- `scripts/pilot.py`
- `tests/test_pilot.py`
- `experiments/T09/pilotar.py`
