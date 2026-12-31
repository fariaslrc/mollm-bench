# Alegações a confirmar

Cada linha é uma frase do manuscrito que afirma algo sobre o trabalho de outra pessoa. **Nenhuma está confirmada.** A
confirmação é do autor: só depois dela a alegação vira registro em `evidence.jsonl`, com o trecho literal da fonte. Até
lá, o portão do Papernization reprova o artigo, e é essa a intenção.

"Lido em" diz até onde a leitura foi. Um resumo sustenta a frase só até onde o resumo vai.

| id | O que o texto afirma | Fonte | Lido em |
|---|---|---|---|
| c-0001 | LLMSYS-HPOBench publica tabelas medidas de vários sistemas reais com LLM, com até nove objetivos, e é maior que a nossa | `wu2026llmsys` | resumo e documentação do repositório |
| c-0002 | NAS-Bench-101 treinou cada arquitetura várias vezes e publicou a tabela | `ying2019nasbench` | resumo |
| c-0003 | YAHPO Gym responde com um modelo substituto treinado em execuções gravadas | `pfisterer2021yahpo` | resumo |
| c-0004 | CATBench tem espaços discretos e condicionais, com restrições | `torring2024catbench` | resumo |
| c-0005 | Markovic et al. ajustam segmentação, construção do grafo, recuperação e prompt em perguntas de vários passos | `markovic2025optimizing` | resumo |
| c-0006 | MALBO atribui modelos a papéis de uma equipe, por otimização bayesiana multiobjetivo de acurácia e custo, com avaliação ao vivo | `sabbatella2025malbo` | resumo; "ao vivo" precisa do texto completo |
| c-0007 | Em LLMSYS-HPOBench, a configuração ausente é respondida pela linha mais próxima, por padrão | `wu2026llmsys` | documentação do repositório, e não o artigo |
| c-0008 | O ruído degrada o modelo substituto e atrapalha a comparação entre indivíduos; o método o reduz sem avaliações a mais | `zheng2024noise` | três primeiras páginas do PDF |
| c-0009 | Tratamentos de ruído que gastam muitas avaliações não servem quando há poucas | `zheng2022adaptive` | três primeiras páginas do PDF |
| c-0010 | A decisão de reamostrar usa uma estimativa por bootstrap da probabilidade de dominância | `budszuhn2025adaptive` | resumo |
| c-0011 | O qNEHVI integra sobre a incerteza de quais pontos observados estão na frente | `daulton2021parallel` | resumo |
| c-0012 | IM-MOEA usa processos gaussianos para levar do espaço de objetivos ao de decisão, e foi quem introduziu a ideia | `cheng2015multiobjective` | três primeiras páginas do PDF; a primazia precisa da sua palavra |
| c-0013 | IM-MOEA/D trocou a seleção por dominância por uma baseada em decomposição, para larga escala e muitos objetivos | `farias2021immoead` | três primeiras páginas do PDF |
| c-0014 | IM-C-MOEA/D estendeu a abordagem a problemas com restrições, com 35 instâncias reais | `farias2024inverse` | três primeiras páginas do PDF |
| c-0015 | Uma consulta ao NAS-Bench-101 devolve uma das repetições guardadas, sorteada | `ying2019nasbench` | código publicado (`nasbench/api.py`); falta localizar no artigo |
| c-0016 | Os autores do YAHPO Gym alertam que benchmarks tabulares podem ordenar otimizadores de forma infiel | `pfisterer2021yahpo` | resumo |
| c-0017 | Quem escolhe pelo valor estimado deve esperar menos do que a estimativa, mesmo que ela não tenha viés | `smith2006optimizer` | resumo |
| c-0018 | A acurácia varia entre execuções idênticas, mesmo em configurações que deveriam ser determinísticas | `atil2024nondeterminism` | resumo |
| c-0019 | Sob ruído, quem decide pode escolher uma solução pior do conjunto devolvido, e as métricas usuais não contam esse erro | `branke2025performance` | artigo inteiro, versão da revista |
| c-0020 | A "desinformação do ruído" é a distância média entre os valores previstos e os verdadeiros das soluções devolvidas | `branke2025performance` | artigo inteiro, p. 1450; a medida é atribuída a `fieldsend2015rolling`, que não li |
| c-0021 | Os preços de modelos comerciais diferem em até duas ordens de grandeza | `chen2023frugalgpt` | resumo |
| c-0022 | Ferramentas e planejamento levaram a acurácia de 47,5% a 67,5%, e o tempo de cerca de 8 s para cerca de 317 s (Event-QA, GPT-4o) | `ghoshal2026tools` | resumo |
| c-0023 | Limites de latência de cauda já orientam a configuração de pipelines que servem predições | `crankshaw2020inferline` | resumo |
| c-0024 | Ajustar modelos de aprendizado de máquina vira um problema multiobjetivo quando outros critérios contam | `karl2023multi` | resumo |
| c-0025 | A prática padrão pega as soluções percebidas como não dominadas e aplica as métricas comuns aos valores verdadeiros delas, o que ignora as más escolhas | `branke2025performance` | artigo inteiro, p. 1449 e 1450 |
| c-0026 | O trabalho adapta R2 e IGD+ e deixa o hipervolume para depois | `branke2025performance` | artigo inteiro, p. 1451 (fórmulas) e 1455 (hipervolume) |
| c-0027 | Sem ruído a métrica volta a ser o IGD+, e nenhuma promessa vale mais do que a verdade | `branke2025performance` | artigo inteiro, p. 1451, propriedades 2 e 3 |
| c-0028 | MODAct deriva vinte problemas restritos do projeto de atuadores | `picard2021realistic` | resumo |
| c-0029 | Faltam problemas inspirados em casos reais, e cenários multiobjetivo e ruidosos, na prática de benchmarking | `kononova2026benchmarking` | resumo |
| c-0030 | A escolha da configuração é formulada como problema de otimização; numa aplicação de texto para SQL, poucas configurações equilibram bem acurácia e custo | `busany2025optimizing` | resumo |
| c-0031 | AutoRAG-HP ajusta hiperparâmetros de RAG em linha, com bandits | `fu2024autorag` | resumo |
| c-0032 | Comparam sete estratégias bayesianas em três conjuntos, entre eles o HotpotQA | `afzal2026beyond` | resumo |
| c-0033 | A pequena vantagem da busca bayesiana no desenvolvimento não se manteve no teste nem entre execuções repetidas | `jin2026blackbox` | resumo |
| c-0034 | Cognify divide o orçamento entre mudanças de estrutura, operadores e prompts | `he2025cognify` | resumo |
| c-0035 | syftr busca fluxos de RAG Pareto-ótimos em acurácia e custo, por otimização bayesiana | `conway2025syftr` | resumo |
| c-0036 | NSGA-II sobre parâmetros de inferência e estratégias de prompt em geração de código, com acurácia e tokens | `morte2025efficient` | resumo |
| c-0037 | Mediram as 960 configurações, repetiram buscas na tabela com orçamentos iguais e 50 sementes, e compararam NSGA-II, MO-TPE e busca aleatória em F1 e latência média | `altenbuchner2026resource` | artigo inteiro, seções 3.3 e 3.5 |
| c-0038 | Cada configuração foi medida com uma semente; 40 foram repetidas com mais duas, e o ruído estimado (0,015 de F1) tem o tamanho dos arrependimentos entre métodos | `altenbuchner2026resource` | artigo inteiro, seções 3.3 e 4.3; a leitura de um valor único e a ausência de restrições foram conferidas no código publicado (`code/ragbench/search.py`) |
| c-0039 | Em manuais não vistos, nenhum método de um objetivo superou a busca aleatória; para dois objetivos isso não foi testado | `altenbuchner2026resource` | artigo inteiro, seções 4.3 e 5 |
| c-0041 | Algoritmos favorecem soluções que podem ter sido mal medidas, e o resultado final não é confiável; o método estima cada solução pelos vizinhos | `klikovits2023trust` | resumo |
| c-0042 | O número de repetições é o nível de fidelidade, elevado por um gatilho de hipervolume, em problemas combinatórios caros e ruidosos | `liu2022surrogate` | resumo |
| c-0043 | A estrutura do ruído afeta o modelo, a aquisição e o desempenho final | `fernandez2026impact` | resumo |
| c-0044 | Comparam duas formas de combinar evolução e otimização bayesiana sob a mesma aquisição | `qin2019bayesian` | resumo |
| c-0045 | O tempo de construir e consultar o substituto deve contar junto com o das avaliações | `rodriguez2024balancing` | resumo |
| c-0046 | O hipervolume esperado é combinado com a satisfação esperada das restrições | `abdolshah2018expected` | resumo |
| c-0047 | A busca ignora as restrições na primeira fase e as considera na segunda | `zhang2024twophase` | resumo |
| c-0048 | Florestas aleatórias aproximam objetivos e restrições em problemas combinatórios | `wang2020random` | resumo |
| c-0049 | Problemas caros, restritos, multiobjetivo, mistos e hierárquicos | `bussemaker2025system` | resumo |
| c-0050 | O SSDE usa um mapa auto-organizável como substituto direto, em evolução diferencial | `araujo2024selforganizing` | resumo; é seu, basta a sua palavra |
| c-0051 | Adapta vetores de referência e agrupamento de variáveis da IM-MOEA a frentes irregulares | `zhang2020enhanced` | resumo |
| c-0052 | Treina um substituto direto e um inverso com os mesmos dados; o inverso gera candidatos e o direto poupa avaliações | `deng2025evolutionary` | resumo |
| c-0053 | Em modelos inversos neurais, ajustar melhor não melhorou as soluções | `shu2025numerical` | resumo |
