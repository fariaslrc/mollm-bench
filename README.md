# MOLLM-Bench

Suíte de benchmark tabular que trata a **configuração de pipelines de LLM** como um problema de
otimização multiobjetivo cara, restrita e ruidosa, e um estudo comparativo de algoritmos
evolucionários sobre ela.

A medição acontece uma vez, contra APIs reais e datasets abertos. O resultado fica em disco, com as
repetições individuais preservadas. A partir daí, qualquer pessoa avalia um algoritmo nesse problema
real com custo zero de API e com ruído reproduzível.

## Por que isso existe

A computação evolucionária valida algoritmos caros quase sempre em funções sintéticas (DTLZ, WFG,
ZDT), baratas e sem ruído. Quem constrói sistemas de LLM, por sua vez, escolhe configuração por
tentativa e erro. O mesmo artefato resolve os dois lados: um problema real e barato de repetir para
a primeira comunidade, e uma frente de Pareto defensável para a segunda.

## Estado

Fase 0, fundação. O espaço de busca, o problema tabular e o arcabouço de coleta estão definidos e
testados contra executores offline. **Nenhuma medição real foi coletada ainda**: rodar a coleta
contra um provedor gasta dinheiro e é decisão de quem roda.

Para ver o pipeline inteiro funcionando, sem rede e sem custo:

```
python examples/offline_collection.py
```

E para ver a outra ponta, do estudo às tabelas e figuras do artigo, também sem rede:

```
python examples/study_report.py
```

E para abrir a frente de Pareto e mexer nos tetos, numa página só, sem rede:

```
python examples/explorer_demo.py
```

O que cada alegação sustenta está rotulado em
[`docs/protocolo.md`](docs/protocolo.md).

## Documentos

| Documento | O que responde |
| --- | --- |
| [docs/problema.md](docs/problema.md) | Formalização: espaço de busca, objetivos, restrições, modelo de ruído |
| [docs/protocolo.md](docs/protocolo.md) | Protocolo experimental: baselines, métricas, testes estatísticos |
| [docs/coleta.md](docs/coleta.md) | Contrato da coleta: medição, formato de release, o comando, o que fica com quem roda |
| [docs/ensaio.md](docs/ensaio.md) | O roteiro da primeira execução contra um provedor real |
| [paper/](paper/) | O artigo: briefing, corpus da busca e triagem, produzidos pelo Papernization |
| [WORKPLAN.md](WORKPLAN.md) | Tarefas, caminho até a submissão e periódicos alvo |
| [docs/adr/](docs/adr/) | As decisões estruturais e o que as sustenta |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Como contribuir e o que o portão verifica |

## O artigo

O preprint mora em [`paper/`](paper/) e é produzido pelo
[Papernization](https://github.com/fariaslrc/paper), apontado para esse diretório. Ele não é
dependência deste pacote, e o portão daqui não confere uma linha do artigo. Com os dois checkouts
lado a lado:

```
PYTHONPATH=../paper/src python -m papernization.check_paper paper
```

O porquê está na [ADR 0024](docs/adr/0024-o-artigo-mora-aqui-e-sai-do-papernization.md).

## O portão

Um comando, da raiz do repositório:

```
bash scripts/gate.sh
```

Ele roda estilo e formatação, a suíte inteira sob medição de cobertura, as verificações
estruturais, e os pisos de cobertura, total e por módulo, com ramos contados. Teste pulado conta
como falha. O que ele verifica está em [CONTRIBUTING.md](CONTRIBUTING.md).

## Idiomas

Documentos em português. Commits, código, nomes de arquivo e mensagens de ferramenta em inglês.
