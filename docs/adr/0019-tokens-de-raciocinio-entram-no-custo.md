# ADR 0019: os tokens de raciocínio entram no custo

- **Data:** 22/12/2026
- **Status:** aceita. Implementada em `src/mollm_bench/providers.py`.

## Contexto

O diagnóstico do primeiro ensaio registrou esta resposta, de um modelo que raciocina antes de
responder:

```
"usage": {"completion_tokens": 8, "prompt_tokens": 76, "total_tokens": 202}
```

76 mais 8 dá 84, e o total é 202. Os 118 restantes são tokens de raciocínio: cobrados ao preço de
saída e ausentes de `completion_tokens`. O gerador calculava o custo a partir do par reportado,
de modo que `f2` registrava menos da metade do que seria cobrado.

O erro não é uniforme entre configurações, e esse é o problema. Ele cresce com quanto o modelo
pensa, isto é, justamente com `cot`, com `max_steps` alto e com os modelos mais capazes. Um
estudo cujo eixo é custo contra erro estaria premiando a configuração cara por ser cara.

## Decisão

1. **`billable_tokens(usage)` é a regra, com nome e testes próprios**, e devolve o par (tokens de
   entrada, tokens de saída) que o provedor vai cobrar.

2. **A ordem de confiança é: contagem explícita, total, par reportado.** Se o endpoint informar
   `completion_tokens_details.reasoning_tokens`, esse número vale; senão, o que o total implicar;
   senão, o que foi reportado.

3. **O par reportado é piso, nunca teto.** Um total menor que a soma das próprias partes diz que
   o provedor se confundiu, não que a resposta saiu mais barata.

4. **Resposta sem `usage` continua sendo erro**, como na ADR 0007. Nada aqui afrouxa isso.

## Consequências

- `f2` passa a refletir a conta do provedor em modelos que raciocinam. Nos que não raciocinam,
  nada muda: o total é a soma das partes.
- Releases coletados antes desta decisão subestimam `f2` sempre que o modelo pensou. O do ensaio
  não é afetado porque foi coletado com preço zero, mas qualquer release anterior com preço real
  precisaria ser recoletado, não corrigido: os tokens escondidos não ficaram guardados.
- A suíte depende do total do provedor ser honesto. Um provedor que não informe o raciocínio nem
  no total continua subestimando, e esta camada não tem como saber.
- O custo passa a incluir tokens que nenhuma resposta mostra, o que é exatamente o que a conta do
  provedor faz.

## Alternativas consideradas

1. **Somar o raciocínio só quando o endpoint o declara.** Rejeitada: o endpoint do ensaio não
   declara, e é o endpoint que temos.
2. **Guardar os tokens escondidos como quinto objetivo.** Rejeitada: não é um objetivo que alguém
   queira otimizar, é uma correção de medida. Ele pertence ao custo.
3. **Cobrar o raciocínio ao preço de entrada.** Rejeitada: os provedores que publicam a regra
   cobram raciocínio como saída.

## Sustentado por

- `src/mollm_bench/providers.py`
- `tests/test_providers.py`
- `docs/evidence/T04e-falhas-diagnostico.txt`
- `docs/evidence/T04e-custo-red.txt`
- `docs/coleta.md`
