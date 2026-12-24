# ADR 0035: a nota é a do avaliador oficial do HotpotQA

- **Data:** 24/12/2026
- **Status:** aceita. Implementada em `src/mollm_bench/hotpotqa.py`.

## Contexto

PROVADO em 24/12/2026, ao conferir a T05: a suíte dizia seguir a convenção publicada, mas dava notas
diferentes das do avaliador oficial, o `hotpot_evaluate_v1.py`, em dois casos:

- **Sim ou não.** Quando a resposta ou o gabarito é só "yes", "no" ou "noanswer", o oficial dá F1 zero a
  tudo o que não for igual. A suíte dava nota parcial: "Yes, This Mortal Coil" contra "yes" valia 0,4.
- **Apóstrofo.** O oficial o remove com o resto da pontuação. A suíte o mantinha, e o comentário no código
  afirmava o contrário.

O gabarito é "yes" ou "no" em 458 das 7.405 perguntas (6,2%) e tem apóstrofo em 160 (2,2%).

## Decisão

1. **As duas notas, F1 e acerto exato, passam a ser as do avaliador oficial**, nos dois casos.
2. **Os testes usam valores produzidos pelo próprio avaliador**, e não calculados à mão. O arquivo é o do
   commit `fa3a363` do [repositório oficial](https://github.com/hotpotqa/hotpot), com SHA-256 iniciado em
   `d35fc91a`.
3. **A versão passa a 0.7.0**, porque o erro medido (`f1` do problema) muda. O prompt não muda.
4. **Os experimentos publicados não são reescritos.** O arquivo bruto guarda a nota da época, e a
   [evidência](../evidence/T04t-f1-oficial.txt) mostra o valor corrigido ao lado.

## O que muda nos números publicados

Nas 6.000 respostas da T01, da T02, da T03 e da T05, a suíte corrigida e o avaliador oficial dão a mesma
nota. A correção altera o F1 de 46 delas e nenhum acerto exato. Das 46, 45 vêm do prompt antigo, da suíte
0.3.0, que não pedia resposta curta.

| Onde | F1 publicado | F1 oficial |
| --- | --- | --- |
| T02, suíte 0.3.0 | 0,279 | 0,274 |
| T02, suíte 0.4.0 | 0,459 | 0,459 |
| T03, `cot` da 0.3.0 | 0,310 | 0,305 |

As redações de `cot` em uso e o `zero_shot` da T03 e da T05 não mudam. Nenhuma decisão muda: o F1 não
decide nas ADRs 0030 e 0033, e na [ADR 0029](0029-resposta-curta-pedida-no-prompt.md) o ganho fica um pouco
maior.

## Consequências

- Os releases da 0.7.0 não se comparam com os anteriores, e a retomada entre eles é recusada
  ([ADR 0027](0027-retomada-so-nas-mesmas-condicoes.md)).
- **O piloto continua na 0.3.0, com a nota antiga**, e o release dele não guarda as respostas: não dá para
  corrigir depois. Das 30 perguntas, 3 têm gabarito "yes". Só por elas, o erro publicado pode ficar até
  0,07 abaixo do oficial. O efeito real é NÃO MEDIDO. Desde a
  [ADR 0036](0036-cada-tentativa-fica-no-release.md), os releases novos guardam as respostas.
- O voto entre amostras usa a mesma normalização e passa a juntar "Arthurs" e "Arthur's".
- O apóstrofo tipográfico (’) continua contando como letra, como no oficial.

## Alternativas consideradas

1. **Manter a nota parcial e só corrigir o comentário.** Rejeitada: os números deixariam de ser
   comparáveis aos publicados com o HotpotQA.
2. **Copiar o avaliador oficial para dentro do pacote.** Rejeitada: ele depende de `ujson` e traz partes que
   a suíte não usa. Os valores no teste garantem o mesmo resultado.
3. **Refazer os experimentos.** Desnecessária: as respostas foram guardadas, e basta dar a nota de novo.

## Sustentado por

- `src/mollm_bench/hotpotqa.py`
- `tests/test_hotpotqa.py`
- `scripts/experiments.py`
- `docs/evidence/T04t-red.txt`
- `docs/evidence/T04t-f1-oficial.txt`
