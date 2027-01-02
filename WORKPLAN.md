# Plano de trabalho

## Objetivo

Publicar, em periódico Qualis A1, a suíte MOLLM-Bench e o estudo comparativo que ela torna possível,
com o repositório público como artefato citável.

## Contribuições pretendidas

1. **A suíte.** Formalização do problema e benchmark tabular com repetições preservadas, que leva
   otimização cara, restrita e ruidosa a um problema real com custo zero de reprodução.
2. **O algoritmo.** IM-C-MOEA/D adaptado a espaço misto, com reavaliação consciente de ruído.
3. **O estudo.** Comparação de dez métodos em três tarefas e três cenários, com ablações e análise
   estatística, respondendo às duas perguntas de [`docs/protocolo.md`](docs/protocolo.md).

A contribuição 1 é a que gera citação de longo prazo e não depende do resultado das demais.

## Periódicos alvo

| Prioridade | Periódico | Observação |
| --- | --- | --- |
| 1 | Swarm and Evolutionary Computation | já publicou dois trabalhos do autor; escopo exato |
| 2 | IEEE Transactions on Evolutionary Computation | exige contribuição metodológica mais forte; depende do desempenho do método proposto |
| 3 | Information Sciences | aceita bem artigos de benchmark e estudo empírico |
| Alternativas | Applied Soft Computing, Engineering Applications of AI | |

Prévia em conferência antes da submissão ao periódico, com o recorte da suíte apenas: GECCO, CEC ou
IEEE SMC. A versão de periódico precisa acrescentar o estudo completo e as ablações.

## Tarefas

| ID | Tarefa | Estado |
| --- | --- | --- |
| T01 | Fundação: formalização, protocolo, ADRs, portão | concluída |
| T02 | Espaço de busca com canonicalização e dependências condicionais | concluída |
| T03 | Problema tabular com repetições e ruído reproduzível | concluída |
| T04 | Arcabouço de coleta: tarefa, medição, release retomável, estimativa de custo | concluída |
| T04b | Adaptador do HotpotQA distractor e recuperação léxica local | concluída |
| T04c | Montagem de prompt, voto e laço de agente | concluída |
| T04c2 | Gerador de provedor, teto de gasto e repetição | concluída |
| T04d | Comando de coleta com estimativa, confirmação e retomada | concluída |
| T04f | Suporte a camada gratuita: ritmo, semente opcional, preço de tabela | concluída |
| T04g | Busca oferecida só quando há recuperação; versão 0.2.0 | concluída |
| T04h | Sem oferta de busca no último passo; versão 0.3.0 | concluída |
| T04j | Retomada recusada quando as condições da medição mudaram | concluída |
| T04k | Repetições guardadas ao terminar, para a interrupção custar menos | concluída |
| T04n | Prompt pede resposta curta; versão 0.4.0 | concluída; F1 de 0,279 para 0,459 em modelos locais, com defeito em `cot` |
| T04o | `cot` escreve o raciocínio antes da resposta; versão 0.5.0 | concluída; raciocínio escrito em 99% a 100% das tentativas, em três modelos locais |
| T04p | Resultado da T03 publicado e refeito pelo portão | concluída |
| T04q | Limite de tokens por resposta, depois da T04; versão 0.6.0 | concluída; as chamadas longas eram, provavelmente, repetição sem fim. A redação de `cot` no `llama3.1:8b` segue para a T04r |
| T04r | Redação de `cot` diante da repetição sem fim | concluída; a redação atual cumpre a regra da [ADR 0033](docs/adr/0033-cot-e-a-repeticao-sem-fim.md) e fica |
| T04s | Conexão derrubada para a coleta em vez de virar falha do modelo; versão 0.6.1 | concluída |
| T04t | F1 e normalização iguais aos do avaliador oficial do HotpotQA (sim ou não, e apóstrofo); versão 0.7.0 | concluída; decisões da T01 à T05 mantidas |
| T04u | Cada tentativa guardada no release, e médias refeitas a partir delas; versão 0.8.0 | concluída |
| T04v | Coleta da 0.8.0 com modelos locais, interrompida de propósito | concluída; a regra da [ADR 0036](docs/adr/0036-cada-tentativa-fica-no-release.md) foi cumprida no experimento T06 |
| T04w | Estudo ranqueia a frente anunciada, lida pela referência, com o limite aplicado à média; versão 0.9.0 | concluída; [ADR 0037](docs/adr/0037-vale-a-frente-anunciada.md), de uma revisão do desenho feita antes de qualquer comparação |
| T04x | Friedman corrigido para empates, com o número de blocos empatados no relatório | concluída; [ADR 0038](docs/adr/0038-friedman-com-correcao-de-empates.md) |
| T04e | Execução do piloto e release 0.1 | piloto concluído em 02/01/2027, com 2.160 tentativas ([números e ressalvas](docs/piloto.md#o-que-o-piloto-mostrou)); é da fase inicial e não entra no artigo |
| T05 | Cenários nomeados e verificação automática de restrições | concluída |
| T06a | Execução reprodutível do estudo, oráculo e baselines sem dependência | concluída |
| T06b | Adaptadores das bibliotecas de terceiros (pymoo, botorch) | concluída; o do pymoo só tinha sido testado com um solver de mentira e não funcionava, corrigido na T17b |
| T07 | Piso de cobertura e estilo no portão | concluída |
| T08 | Métricas: hipervolume, IGD+, orçamento até o alvo, erro de crença | concluída |
| T09 | Algoritmo proposto e sua ablação | concluída (sem resultado medido) |
| T10a | Análise estatística: Friedman, Nemenyi, Â12 e dispersão | concluída |
| T10b | Figuras e tabelas geradas por comando, sem número digitado à mão | concluída |
| T11 | Explorador interativo da frente de Pareto | concluída |
| T11b | README para quem chega pelo portfólio, com exemplo executável | concluída; números entram com o piloto |
| T11c | Licença MIT | concluída |
| T11d | README em inglês | concluída |
| T11e | READMEs com arquitetura, garantias ligadas ao código e testes próprios | concluída |
| T11f | Inglês como idioma da página de entrada; português em `README.pt-BR.md` | concluída |
| T11g | Quadro do que já foi medido, nos dois READMEs, com a primeira tarefa completa | concluída |
| T11h | READMEs dizem que a medição usa modelos reais, hospedados ou locais | concluída |
| T11i | `CITATION.cff`, para citar a suíte antes do artigo | concluída |
| T13 | Experimentos publicados como rodaram, com números refeitos pelo portão | concluída |
| T14 | Desenho do estudo fixado antes dos dados | concluída; [ADR 0039](docs/adr/0039-desenho-do-estudo.md) |
| T15a | Custo do modelo local pelo tamanho; versão 0.10.0 | concluída; [ADR 0040](docs/adr/0040-custo-do-modelo-local.md) |
| T15b | Sementes próprias, catálogo de 432 configurações e teste curto de ruído; versão 0.12.0 | concluída; [ADR 0042](docs/adr/0042-catalogo-e-ruido.md); o T07 aprovou as temperaturas 0,3, 0,7 e 1,0 |
| T15d | Busca sem novidade encerra o laço; sorteios próprios para cada número de amostras; versão 0.13.0 | concluída; [ADR 0050](docs/adr/0050-busca-sem-novidade-e-sorteios-proprios.md) |
| T15c | Coleta completa da primeira tarefa | coletada em 31/12/2026: 216.000 tentativas em [`hotpotqa-01`](releases/hotpotqa-01), [ADR 0051](docs/adr/0051-a-coleta-completa-fica-comprimida.md); o `batch` não restringe nada, e fica declarado, [ADR 0052](docs/adr/0052-todos-partem-do-mesmo-lugar.md) |
| T16 | Análise por tarefa e cenário, com Holm, ponto de referência no release, orçamento até o alvo e erro de crença também sem a instabilidade | concluída; [ADR 0043](docs/adr/0043-analise-por-tarefa-e-cenario.md) |
| T17a | IM-C-MOEA/D portado e conferido contra o original em MATLAB; versão 0.11.0 | concluída; [ADR 0041](docs/adr/0041-porte-do-im-c-moead.md) |
| T17c | Método proposto: não gastar orçamento em pontos já medidos, e não depender da unidade dos objetivos | concluída; [ADR 0044](docs/adr/0044-metodo-proposto-orcamento-e-escala.md) |
| T17d | Regra comum para pontos já lidos: ancoragem dos métodos externos e busca aleatória sem reposição | concluída; [ADR 0045](docs/adr/0045-uma-regra-para-pontos-ja-lidos.md) |
| T17b | NSGA-II, NSGA-III, SMS-EMOA, ParEGO e qNEHVI rodando com a biblioteca real | concluída; [ADR 0046](docs/adr/0046-metodos-das-bibliotecas.md) |
| T17e | O que a reavaliação custa e rende, com ruído também na latência | concluída em tabelas inventadas; a regra fica, com hipótese e critério no protocolo; [ADR 0047](docs/adr/0047-o-que-a-reavaliacao-custa-e-rende.md) |
| T17f | O critério da reavaliação calculado pelo relatório | concluída ([ADR 0049](docs/adr/0049-o-veredito-da-reavaliacao.md)) |
| T17g | Métrica de quem escolhe pelo anúncio (IGD+ sob ruído, de Branke) | concluída, com a fórmula conferida na versão da revista; [ADR 0048](docs/adr/0048-metrica-de-quem-escolhe-pelo-anuncio.md) |
| T17h | Os dez métodos na primeira tarefa | 1.860 execuções completas e seladas ([evidência](docs/evidence/T17h-conferencia-dez.txt)); [resultados](docs/resultados/README.md) abertos em 01/01/2027: o método proposto supera a busca aleatória e a grade, e não se distingue de seis dos outros; [ADR 0052](docs/adr/0052-todos-partem-do-mesmo-lugar.md) |
| T17i | Ablações sem o modelo inverso e sem a instabilidade | executadas, com o critério escrito antes: o modelo inverso é apoiado nas três tabelas, a instabilidade segue sem resposta ([resultados](docs/resultados/README.md)); [ADR 0053](docs/adr/0053-as-ablacoes-que-faltavam.md) |
| T18 | Segunda e terceira tarefas | FinQA e MBPP, escolhidas pelo autor em 01/01/2027 ([comparação](docs/tarefas-candidatas.md)); a regra da nota e o critério do piloto foram aprovados no mesmo dia; carregadores e notas escritos, dados baixados e conferidos; contexto de 8.192 tokens escolhido pelo autor; coleta em dois tempos e nota em contêiner escritas na suíte 0.15.0; as 427 soluções do MBPP passaram no contêiner; falta o piloto, na T19 ([ADR 0054](docs/adr/0054-finqa-e-mbpp.md)) |
| T19 | Piloto do FinQA e do MBPP | coletado no PC_UFPE em 02/01/2027, com o [pacote T09](experiments/T09); pelo critério da ADR 0054, aplicado por [`scripts/pilot.py`](scripts/pilot.py), foram aceitos o [FinQA](docs/evidence/T19-finqa-criterio.txt) e o [MBPP](docs/evidence/T19-mbpp-criterio.txt); faltam as coletas completas |
| T20 | Coletas completas do FinQA e do MBPP | preparadas e **não rodaram**: [pacote T10](experiments/T10) para o PC_UFPE, [ensaiado](docs/evidence/T20-ensaio.txt) com um servidor falso; faltam a autorização do autor e cerca de 11 dias de máquina, por estimativa |
| T12c | Rascunho do manuscrito em inglês, sem as seções de resultado | escrito em `paper/sections/`; 52 alegações confirmadas pelo autor e registradas em `paper/evidence.jsonl` ([como foi feito](docs/evidence/T12c-alegacoes.md)); falta o que só os dados dirão |
| T12e | Seção de resultados da primeira tarefa | escrita em `paper/sections/07-results.tex`; tabelas e figura geradas por `scripts/paper_results.py`, com teste, e [conferidas sem a suíte](docs/evidence/T12e-conferencia.txt); faltam os achados no resumo e na introdução, a discussão e a conclusão |
| T12 | Preprint, DOI no Zenodo e submissão | em andamento: briefing, corpus e triagem feitos (100 de 323 incluídos, mais 289 de 1.185 na Web of Science); escolha do que citar e extração a fazer |

## Caminho de seis meses

| Mês | Entrega |
| --- | --- |
| 1 | T04e e T05: primeira tarefa coletada de ponta a ponta, com custo real medido |
| 2 e 3 | T04 completo nas três tarefas, release 1.0 da suíte, repositório público |
| 4 | T06b, T08 e T09: baselines de terceiros rodando e método proposto implementado |
| 5 | T10: resultados, ablações, análise estatística |
| 6 | T12: preprint, submissão e divulgação ancorada no preprint |

## Riscos

| Risco | Mitigação |
| --- | --- |
| Custo da coleta maior que o previsto | T04 começa por uma tarefa e mede o custo real antes de escalar |
| Suíte envelhecer antes da publicação | release versionado e segunda coleta em geração mais nova antes da submissão |
| Método proposto não vencer os baselines | a suíte é contribuição independente; resultado negativo bem medido entra no artigo |
| Tema de benchmark ser visto como pouco metodológico | a RQ2 carrega a novidade metodológica; a suíte é o meio, não o fim |
