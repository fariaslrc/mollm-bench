# T12d: busca complementar na Web of Science

Base: Web of Science Core Collection, todas as edições, sem filtro de ano, idioma ou tipo. Busca feita em
28/12/2026.

| # | Consulta | Registros |
|---|---|---|
| 1 | `TS=(("multi-objective" OR multiobjective) AND expensive AND surrogate* AND evolutionary)` | 517 |
| 2 | `TS=(("multi-objective" OR multiobjective) AND evolutionary AND (noisy NEAR/3 (optimi* OR objective* OR fitness OR evaluation* OR environment*)))` | 97 |
| 3 | `TS=(("multi-objective" OR multiobjective) AND expensive AND benchmark* AND ("real-world" OR "real world") AND (suite* OR "test problem*" OR "problem set*"))` | 43 |
| 4 | `TS=(("inverse model*" OR "inverse mapping") AND ("multi-objective" OR multiobjective) AND (evolutionary OR decomposition))` | 73 |
| 5 | `TS=(("multi-objective Bayesian optimi*" OR "multiobjective Bayesian optimi*") AND (expensive OR "black-box" OR "black box"))` | 122 |
| 6 | `TS=(("large language model*" OR LLM OR LLMs) AND (routing OR cascade* OR pipeline* OR configuration*) AND cost* AND (latency OR accuracy OR quality) AND ("trade-off*" OR tradeoff* OR Pareto OR "multi-objective" OR multiobjective))` | 246 |
| 7 | `TS=(("large language model*" OR LLM OR LLMs OR "retrieval-augmented generation") AND ("hyperparameter optimi*" OR "hyperparameter tuning" OR "Bayesian optimi*" OR "multi-objective optimi*" OR "multiobjective optimi*") AND (prompt* OR retriev* OR pipeline*))` | 242 |
| | União | 1.285 |

Uma primeira forma da consulta 6 trouxe 526 registros, com ruído visível nos primeiros títulos, e foi
trocada antes da triagem:
`TS=(("large language model*" OR LLM OR LLMs) AND (pipeline* OR configuration* OR routing OR cascade* OR agent*) AND cost* AND latency)`.

## Do exportado ao triado

| Registros | Quantidade |
|---|---|
| Exportados | 1.285 |
| Já decididos na primeira triagem (46 incluídos, 52 excluídos) | 98 |
| Repetidos dentro da exportação | 2 |
| **Triados aqui** | **1.185** |

A comparação usou DOI e, na falta dele, título normalizado. Três registros não têm resumo. A exportação traz
resumos de terceiros e por isso não está neste repositório. SHA-256 dos dois arquivos exportados:

- registros 1 a 1.000: `1c65095f9e6d9224881024987223b23ab3f4f7ed09f443c1dcb967dc45751724`
- registros 1.001 a 1.285: `0b69105d1b6a8dda34f911a3c2a682af25e66c2f1c6d961ace56615152ba34ba`

## Resultado

| Decisão | Uma a uma | Em lote | Total |
|---|---|---|---|
| Incluir | 6 | 283 | 289 |
| Excluir | 197 | 699 | 896 |

As decisões e os motivos dos dois avaliadores estão em `T12d-triagem-wos.jsonl`. Os campos `first` e
`second` são as recomendações; `decision` é a do autor, e `mode` diz se ele decidiu o trabalho sozinho
(`individual`) ou junto dos demais em que as recomendações concordavam (`batch`).
