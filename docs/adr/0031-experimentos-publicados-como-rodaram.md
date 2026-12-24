# ADR 0031: os experimentos são publicados como rodaram, e o portão refaz os números

- **Data:** 23/12/2026
- **Status:** aceita e implementada.

## Contexto

Os experimentos T01 e T02 rodaram em outro computador, com pacotes trocados por uma pasta sincronizada.
O repositório trazia só o resumo da T02: quem lesse "F1 de 0,279 para 0,459" não tinha como refazer a
conta. As calibrações citadas no plano do piloto também estavam só em um disco.

## Decisão

1. **Cada experimento fica em `experiments/`, byte a byte como rodou:** programa, instruções, perguntas
   excluídas e saídas brutas. O formatador e a conversão de fim de linha não tocam nesses arquivos.
2. **`experiments/manifest.json` registra o SHA-256 de cada arquivo** e o commit de cada versão da suíte.
3. **As versões da suíte saem do git, e não de arquivos zip versionados.** `scripts/experiments.py
   prepare` monta o pacote de novo.
4. **`scripts/experiments.py check` recalcula os números publicados** a partir dos dados brutos, e os
   testes do portão o executam.
5. **Coleta em andamento não é publicada.** O piloto entra quando terminar.
6. **O que é de terceiros não é redistribuído:** nem o conjunto de dados, nem os resumos dos trabalhos.

## Consequências

- Um número novo no texto só ganha essa garantia quando alguém acrescenta a conferência dele. O comando
  cobre T01, T02, a calibração e a triagem, e não todo número do repositório.
- O hash mostra que um arquivo mudou depois de publicado, mas quem altera o arquivo e o manifesto juntos
  passa. A proteção contra isso é o histórico do git.
- O repositório cresce cerca de 1,6 MB.
- Os commits citados no manifesto precisam continuar no histórico da `main`. Reescrevê-lo quebraria
  `prepare`.

## Alternativas consideradas

1. **Um repositório só para dados e experimentos.** Rejeitada: separaria o número do código que o gerou,
   e os dois passariam a mudar sem se conferir.
2. **Corrigir caminhos e estilo dos programas antes de publicar.** Rejeitada: deixariam de ser os
   programas que rodaram.
3. **Publicar só os resumos.** Rejeitada: era a situação anterior, e não permitia refazer a conta.

## Sustentado por

- `scripts/experiments.py`
- `tests/test_experiments.py`
- `experiments/manifest.json`
- `.gitattributes`
- `docs/reproducibilidade.md`
- `docs/evidence/T13-clone-limpo.txt`
