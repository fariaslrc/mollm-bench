# ADR 0042: o catálogo, as sementes próprias e a regra do teste de ruído

- **Data:** 24/12/2026
- **Status:** aceita. As sementes e o catálogo estão implementados na suíte 0.12.0. A regra do teste foi
  escrita antes dos dados. O teste rodou em 25/12/2026 e aprovou as temperaturas 0,3, 0,7 e 1,0. O autor fixou
  5 repetições no mesmo dia, antes da coleta completa.

## Contexto

A [ADR 0039](0039-desenho-do-estudo.md) deixou três pendências antes da coleta completa: o catálogo, as
sementes de cada repetição e a temperatura. Quatro fatos pesam:

1. Todas as repetições usavam as mesmas sementes. Com temperatura maior que zero, elas repetiriam o mesmo
   sorteio, e o ruído medido seria o da máquina, não o do modelo.
2. O comando só sabia coletar quatro configurações por modelo. Uma execução tem 200 avaliações: em uma tabela
   desse tamanho, qualquer método lê tudo e não há o que comparar.
3. Em temperatura zero, a instabilidade foi zero em 11 das 12 configurações da T06. Sem ruído, ela também
   deixa de ser um objetivo.
4. Alguns rótulos do espaço são o mesmo pipeline com outro nome. `cot_self_consistency` tem o prompt do `cot`,
   e o voto depende só de `samples`. Reordenar um único trecho não muda nada: em 200 perguntas, os prompts
   foram idênticos. Sem recuperador, o comando não oferece busca, e `max_steps` não tem o que fazer.

## Decisão

### Sementes

**A repetição `r` pergunta com as sementes declaradas mais `(r - 1) × 100.000`.** O manifesto grava esse passo
em `seed_step` (esquema 6), e a conferência do release o usa. As sementes declaradas vão de 0 a 999, porque
cada amostra soma 1.000: assim, nenhuma chamada de uma configuração repete a semente de outra.

Releases dos esquemas 2 a 5 continuam legíveis e conferíveis, com passo zero. Não podem ser retomados nesta
versão, porque misturariam repetições com e sem sorteio próprio.

### Catálogo

**São 144 pipelines, iguais para os três modelos: 432 configurações, mais do que o dobro do orçamento.**
Nenhuma execução consegue ler mais da metade da tabela.

- **Sem recuperador:** entram todos os pipelines, porque são poucos.
- **Com `bm25`:** um sorteio com semente fixa dá a mesma parcela a cada valor de cada parâmetro.
- **Fora:** `dense` e `hybrid`, que o comando não roda, e os rótulos repetidos do contexto.
- **Temperaturas:** zero, sempre, e as que o teste abaixo aprovar.

O comando recebe a lista por `--configurations` e a recusa inteira, antes de gastar, se alguma configuração
não puder ser medida. A estimativa passa a contar uma resposta por amostra.

### O teste de ruído e a sua regra

O experimento T07 roda na suíte 0.12.0, com o comando publicado: três modelos, `zero_shot` e `cot` com `bm25`,
temperaturas 0, 0,3, 0,7 e 1,0, uma amostra, as 50 perguntas da coleta, 2 sementes e 2 repetições. São 4 sorteios
independentes por pergunta e 4.800 tentativas.

Para cada modelo e temperatura, **σ** é o desvio esperado do erro entre duas repetições da coleta (50 perguntas
e 2 sementes): a raiz de `v / 100`, em que `v` é a variância do F1 entre os 4 sorteios de uma pergunta, em média
sobre as 50 perguntas e os dois prompts.

**Uma temperatura entra no catálogo se σ for de pelo menos 0,01 em cada um dos três modelos.** É o efeito de
trocar uma resposta inteira em cem.

| Resultado | Decisão |
| --- | --- |
| uma ou mais temperaturas cumprem | o catálogo usa zero e todas as que cumpriram |
| nenhuma cumpre | não há coleta completa: a RQ2 perde a base no erro, e o desenho volta para o autor |

A temperatura zero é o controle. Se ela também chegar a 0,01, a regra não muda, mas o texto dirá que parte do
ruído vem da máquina. Erro, falhas, tempo por tentativa e número de buscas são relatados e não decidem.

## Limite do que o teste pode dizer

- **Precisão:** em uma simulação, com σ verdadeiro de 0,006, um modelo passa da regra em 3% das vezes; com
  0,014, em 93%. Perto de 0,01 é cara ou coroa. O intervalo de 95% será publicado, e, se ele incluir 0,01, a
  regra decide, mas o texto dirá que os dados não resolvem a questão.
- **Alcance:** uma amostra e um único ajuste de recuperação. O voto entre 3 ou 5 amostras tende a reduzir o
  ruído, e isso não é medido aqui.

## O que o teste mediu (25/12/2026)

As três temperaturas acima de zero cumprem a regra, e o catálogo usa 0, 0,3, 0,7 e 1,0
([evidência](../evidence/T15b-ruido-medido.txt)). A tabela traz σ e o intervalo de 95%.

| Temperatura | `qwen2.5:3b` | `qwen2.5:7b` | `llama3.1:8b` |
| --- | --- | --- | --- |
| 0 | 0,0078 (0,0015 a 0,0119) | 0,0066 (0,0000 a 0,0106) | 0,0050 (0,0000 a 0,0087) |
| 0,3 | 0,0177 (0,0129 a 0,0220) | 0,0129 (0,0080 a 0,0168) | 0,0156 (0,0101 a 0,0200) |
| 0,7 | 0,0217 (0,0167 a 0,0263) | 0,0164 (0,0104 a 0,0215) | 0,0172 (0,0115 a 0,0220) |
| 1,0 | 0,0203 (0,0154 a 0,0250) | 0,0150 (0,0097 a 0,0197) | 0,0195 (0,0139 a 0,0244) |

- **Os dados não resolvem dois casos:** no `qwen2.5:7b`, o intervalo inclui 0,01 em 0,3 e em 1,0. A regra decide, e o
  artigo precisa dizer isso.
- **A temperatura zero ficou abaixo de 0,01 nos três modelos, mas não é estável:** a resposta mudou em 16 de 300 casos, e
  a nota em 7. Nos dois `qwen2.5`, o intervalo também inclui 0,01.
- **Entre coletas também há diferença:** em 4 de 60 casos em temperatura zero, nenhuma resposta coincidiu com as da T06.
  A causa é indeterminada, porque mudaram o Ollama, a suíte e a sessão. A coleta completa deve usar uma só versão do
  Ollama, sem atualização no meio.
- **O tempo foi reestimado** com as velocidades medidas: de 5 a 6,5 dias com 3 repetições e de 8 a 11 com 5. O
  `low_budget` excluiria de 34 a 41 configurações. São estimativas.
- **A coleta completa mudou de máquina:** em 25/12/2026, antes de começar, o autor a passou para o PC_UFPE. A regra do
  ruído foi medida na RTX 2060. O sorteio depende do modelo e da temperatura, e os arquivos de modelo são os mesmos, mas a
  parte do ruído que vem da máquina pode ser outra. As cinco repetições da própria coleta vão mostrar o ruído do erro lá.
  Os tempos acima valem só para a RTX 2060.
- **O que as repetições compram:** o erro de crença vindo do erro de um sorteio aparece reduzido a 67% com 3 repetições,
  75% com 4 e 80% com 5. É uma conta, e não uma medição.

## O que a coleta completa mediu (31/12/2026)

O T08 mediu as 432 configurações com 5 repetições, no PC_UFPE: 216.000 tentativas, 83 falhas
([evidência](../evidence/T15c-coleta-completa.txt)).

- **`low_budget`:** excluiu 37 configurações, dentro das 34 a 41 estimadas.
- **Ruído do erro:** σ ficou entre 0,0096 e 0,0193 acima de zero, e entre 0,0029 e 0,0053 em zero. São valores menores
  que os do T07 nas 12 combinações, e a causa não foi medida. O `qwen2.5:7b` em 0,3 fica logo abaixo de 0,01. A regra foi
  aplicada ao T07, antes da coleta, e não se refaz com estes dados; o artigo precisa mostrar os dois números.
- **`realtime`:** 259 viáveis e 23 limítrofes.
- **`batch`: o autor escolheu a saída 1 em 31/12/2026** ([ADR 0052](0052-todos-partem-do-mesmo-lugar.md)). As 432 configurações são viáveis, e nenhum limite excluiu alguém. A
  [ADR 0011](0011-cenarios-nomeados.md) não aceita um release publicado com cenário degenerado, nem limites tirados dos
  próprios dados. Havia duas saídas:
  1. **Manter o `batch` e declará-lo sem restrição ativa nesta tarefa** (recomendada). Preserva o contrato fixado antes da
     coleta, serve de comparação sem restrição e pede uma emenda à ADR 0011.
  2. **Criar limites novos, em outra versão dos cenários.** Daria um terceiro cenário restrito, mas escolhido depois de
     ver os dados, o que o artigo teria de dizer.

## Consequências

- **`low_budget`:** deve passar a excluir de 27 a 39 das 432 configurações, conforme as temperaturas. É uma
  **estimativa** ([evidência](../evidence/T15b-dimensionamento.txt)), feita com o tamanho das respostas da T06.
  A coleta completa confirma ou desmente.
- **Tempo:** com 50 perguntas e 2 sementes, a coleta de uma tarefa na RTX 2060 levaria de 5 a 6 dias com 3
  repetições e de 9 a 11 com 5. Também é estimativa, e o teste vai corrigi-la.
- **O efeito esperado na RQ2 é pequeno.** Em um mundo simulado, com σ de 0,01 a 0,02, a busca aleatória prometeu
  de 0,2% a 1,0% de hipervolume a mais do que entregou, sem contar a instabilidade.
- **A instabilidade pode dominar o erro de crença.** No mesmo mundo, quando todas as configurações variam
  igual, o otimismo sobe para 10% a 41% só por causa desse objetivo. Com um quarto da tabela em ruído zero, volta
  a ficar abaixo de 1%. Por isso a temperatura zero fica sempre no catálogo, e a T16 deve relatar o erro de
  crença também sem a instabilidade.
- A [ADR 0003](0003-amostragem-planejada.md) está implementada com uma mudança: a parte enumerada são os
  pipelines sem recuperação, e não um recorte de temperatura e `top_k`.

**O número de repetições é 5**, decidido pelo autor em 25/12/2026, depois do teste e antes da coleta. Ele troca dias de
máquina por precisão. A referência é a média das repetições e inclui o sorteio que o método viu: com poucas repetições, o erro de crença
sai menor do que é.

## Alternativas consideradas

1. **Coletar só com temperatura alta.** Rejeitada: quem usa esses sistemas compara zero com as outras, e a
   simulação mostra que a tabela precisa de linhas sem ruído.
2. **Sortear um catálogo por modelo.** Rejeitada: a diferença entre modelos se misturaria com a diferença entre
   sorteios.
3. **Reaproveitar as respostas de 5 amostras para montar as de 1 e de 3.** Reduziria o tempo, mas ligaria o
   ruído de três linhas da tabela. Fica como opção se o prazo apertar.
4. **Escolher o limiar pela simulação.** Rejeitada: ela depende de números inventados. Serve só para mostrar que
   0,01 está perto do menor efeito que 31 execuções distinguem de zero.

## Sustentado por

- `src/mollm_bench/catalogue.py`
- `src/mollm_bench/collect.py`
- `src/mollm_bench/release.py`
- `tests/test_catalogue.py`
- `tests/test_cli.py`
- `tests/test_attempts.py`
- `experiments/T07/medir_ruido.py`
- `experiments/T07/dimensionar.py`
- `experiments/T07/otimismo.py`
- `docs/evidence/T15b-dimensionamento.txt`
- `docs/evidence/T15b-ensaio.txt`
- `docs/evidence/T15b-red.txt`
- `docs/evidence/T15b-mutacoes.txt`
- `docs/evidence/T15b-ruido-medido.txt`
- `docs/evidence/T15c-coleta-completa.txt`
- `docs/evidence/T15b-tempo-medido.py`
- `releases/local-02/attempts.jsonl`
