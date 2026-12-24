# ADR 0017: a recusa do provedor não é falha do modelo

- **Data:** 21/12/2026
- **Status:** aceita. Implementada em `src/mollm_bench/providers.py`,
  `src/mollm_bench/pipeline.py` e `src/mollm_bench/cli.py`. A
  [ADR 0034](0034-conexao-derrubada-nao-e-falha-do-modelo.md) inclui a conexão derrubada.

## Contexto

No primeiro contato real com um provedor, a chamada voltou assim:

```
{
  "error": {
    "code": 503,
    "message": "The model is overloaded. This model is currently experiencing high demand.",
    "status": "UNAVAILABLE"
  }
}
```

O 503 caía no caminho genérico: três tentativas com espera de 1 s e 2 s e, esgotadas, uma
`Attempt(failed=True)`. Isto é, uma recusa de servir virava medida. Uma configuração coletada
durante um pico de demanda entraria no release com taxa de falha (`f4`) alta e poderia ser
reprovada na restrição de disponibilidade (`g2`) por algo que o modelo não fez e que a
configuração não causou. O mesmo já valia para o 429 depois das tentativas.

Duas esperas de um e dois segundos também não vencem um pico de demanda, pelo mesmo motivo pelo
qual não vencem uma janela de cota: o relógio é do provedor.

## Decisão

1. **Existe uma família de recusas de servir.** `ProviderUnavailable` é a classe comum;
   `RateLimited` (429) e `Overloaded` (503) são seus dois casos. É o estado do provedor, nunca
   a qualidade do modelo.

2. **Toda recusa de servir espera o tempo longo** (`rate_limit_wait_s`), não a espera que dobra a
   partir de um segundo.

3. **Uma recusa que sobrevive a todas as tentativas sobe, não é registrada.** O laço de agente a
   repassa intocada, como já repassava o teto de gasto, e a coleta para.

4. **O erro comum do provedor continua sendo tentativa falha.** Uma resposta ilegível é falha
   daquela tentativa e o estudo precisa registrá-la: é disso que `f4` fala.

5. **A coleta que para por recusa diz isso.** `Summary.stopped_by_provider` separa a parada por
   indisponibilidade da parada por teto de gasto, e o que já foi escrito continua escrito: a
   coleta é retomável.

## Consequências

- Uma coleta num horário ruim termina cedo, com menos configurações medidas, em vez de terminar
  completa e errada. Quem a retomar paga só o que falta.
- `f4` e `g2` passam a falar apenas de falhas que o pipeline produziu.
- A suíte fica dependente da fidelidade do código HTTP do provedor. Um provedor que devolva 200
  com um corpo de erro continua caindo no caminho genérico, e nada nesta camada distingue os dois.
- A camada gratuita (ADR 0009) fica mais honesta: ela é justamente onde 429 e 503 aparecem.

## Alternativas consideradas

1. **Tratar 503 como 429 sem criar a família.** Rejeitada: o nome `RateLimited` passaria a
   mentir sobre metade dos casos que trata, e o motivo da espera longa ficaria invisível.
2. **Registrar a recusa como tentativa falha e marcá-la no registro.** Rejeitada: obrigaria todo
   consumidor do release a saber descontar essas falhas, e um que esquecesse mediria a
   indisponibilidade do provedor como qualidade do modelo.
3. **Esperar indefinidamente até o provedor voltar.** Rejeitada: uma coleta que não termina não é
   retomável nem orçável, e o teto de gasto deixaria de ser o único limite do experimento.

## Sustentado por

- `src/mollm_bench/providers.py`
- `src/mollm_bench/pipeline.py`
- `src/mollm_bench/cli.py`
- `tests/test_providers.py`
- `tests/test_pipeline.py`
- `tests/test_cli.py`
- `docs/evidence/T04e-503-red-differential.txt`
