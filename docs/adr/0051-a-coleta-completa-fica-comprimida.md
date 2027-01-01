# ADR 0051: as respostas da coleta completa ficam comprimidas no repositório

- **Data:** 31/12/2026
- **Status:** proposta; espera a confirmação do autor. Implementada em `scripts/experiments.py`. Completa a
  [ADR 0036](0036-cada-tentativa-fica-no-release.md).

## Contexto

A ADR 0036 manda guardar cada tentativa ao lado do release. Na primeira coleta completa, o T08, o `attempts.jsonl` tem
216.000 linhas e 286 MB. O GitHub recusa arquivos acima de 100 MB. Sem ele, ninguém confere as médias.

## Decisão

1. **O release guarda `attempts.jsonl.xz`**, com 15 MB, no lugar do `attempts.jsonl`. O conteúdo é o mesmo, byte a byte: o
   SHA-256 do arquivo aberto está na [evidência](../evidence/T15c-coleta-completa.txt), e o portão o confere.
2. **O portão refaz os registros a partir do arquivo comprimido**, com um cálculo próprio, que não usa a suíte.
3. **O release mantém o nome da coleta**, `hotpotqa-01`, que é o que aparece no registro da execução.

## Consequências

- Quem clona o repositório confere tudo sem baixar mais nada. O `xz` é lido pela biblioteca padrão do Python.
- O clone cresce cerca de 15 MB, para sempre: o git não esquece um arquivo publicado.
- Para usar `check_attempts`, da suíte, é preciso antes abrir o arquivo: `xz -dk attempts.jsonl.xz`.
- A conferência leva cerca de 15 segundos. Os testes que alteram outros documentos a deixam de fora, com `--quick`; o
  portão a roda inteira.

## Limitações

- Vale para esta coleta. Com mais duas tarefas do mesmo tamanho, seriam cerca de 45 MB, e a escolha deve ser revista.
- A nota de cada resposta depende do HotpotQA, que não está aqui. Ela foi refeita uma vez, com
  `docs/evidence/T15c-conferencia.py`, e o portão não a repete.

## Alternativas consideradas

1. **Zenodo, com o SHA-256 aqui.** Fica para a versão final, porque dá um DOI para citar no artigo. Agora, tiraria a
   conferência do portão e exigiria uma publicação a cada correção.
2. **Git LFS.** Rejeitada: tem cota de tráfego, e um clone sem o LFS receberia só um ponteiro.
3. **Guardar só as médias.** Rejeitada: contraria a ADR 0036.

## Sustentado por

- `scripts/experiments.py`
- `tests/test_experiments.py`
- `releases/hotpotqa-01/attempts.jsonl.xz`
- `docs/evidence/T15c-coleta-completa.txt`
- `docs/evidence/T15c-conferencia.py`
