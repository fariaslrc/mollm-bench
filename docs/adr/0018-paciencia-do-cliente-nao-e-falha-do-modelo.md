# ADR 0018: a paciência do cliente não é falha do modelo

- **Data:** 22/12/2026
- **Status:** aceita. Implementada em `src/mollm_bench/providers.py` e `src/mollm_bench/cli.py`. A
  [ADR 0032](0032-limite-de-tokens-por-resposta.md) separa o caso da resposta que não termina.

## Contexto

O primeiro ensaio real gravou três configurações falhas em quatro. O diagnóstico, feito chamada a
chamada, está em `docs/evidence/T04e-falhas-diagnostico.txt` e mostrou duas coisas.

A primeira é um defeito. `_urllib_transport` tratava `HTTPError` e `URLError`, mas um *timeout de
leitura* no Python 3.10 em diante chega como `TimeoutError` puro, que não é `ProviderError`.
Resultado: o `Retrying` nem tentava de novo, a exceção caía no `except Exception` do laço de
agente e virava `Attempt(failed=True)`. Uma espera nossa entrava no release como falha do modelo.

A segunda é a causa de a espera estourar. O teto era de 60 s, e as chamadas medidas levaram 27 s,
34 s, 50 s, 70 s e 95 s: num modelo que raciocina antes de responder, quase todo o tempo acontece
antes do primeiro token. Com 60 s, `f4` media a nossa impaciência, não a disponibilidade do
modelo.

## Decisão

1. **`Timedout` entra na família das não-medidas**, ao lado de `RateLimited` e `Overloaded`. O
   nome da família passa a dizer o que ela é: nenhuma resposta veio, por um motivo que não fala do
   modelo. Um timeout que sobrevive a todas as tentativas sobe e para a coleta, como as outras.

2. **A espera entre tentativas vira regra nomeada.** `waits_on_the_clock` distingue o que depende
   do relógio do provedor, que espera o tempo longo e fixo, do que depende do nosso, que espera
   dobrando a partir de um segundo. Cota e sobrecarga são do provedor; timeout é nosso, e esperar
   trinta segundos por ele não compra nada.

3. **O teto padrão passa a 180 s**, acima de toda latência observada, e o operador o ajusta com
   `--timeout`. O valor entra no plano, e é o plano que constrói o gerador.

4. **O timeout de conexão também é `Timedout`.** Ele chega embrulhado em `URLError`, e seria
   incoerente classificá-lo de outro jeito que o de leitura.

## Consequências

- Um modelo lento demais para o teto escolhido não produz um release cheio de falhas: ele para a
  coleta e diz para subir o teto. É mais barulhento e mais honesto.
- `f4` e `g2` passam a falar só do que o pipeline produziu. A lentidão continua medida, mas onde
  ela pertence, que é `f3` e a restrição de latência.
- 180 s é escolha de engenharia, não medida: foi fixada acima do maior valor observado num ensaio
  de quatro chamadas. Um modelo mais lento vai exigir `--timeout` maior.
- Uma coleta grande fica mais sujeita a parar no meio, já que qualquer pico de lentidão agora
  encerra em vez de registrar. Como a coleta é retomável, o custo disso é tempo, não dinheiro.

## Alternativas consideradas

1. **Tratar `TimeoutError` como `ProviderError` comum.** Rejeitada: seria retentado, o que é
   certo, mas, esgotadas as tentativas, voltaria a virar falha do modelo, que é o defeito
   original.
2. **Subir só o teto, sem mexer na hierarquia.** Rejeitada: adia o problema até o primeiro modelo
   mais lento que o novo teto, e o defeito volta igual.
3. **Medir o timeout como latência infinita.** Rejeitada: inventaria um número que ninguém mediu,
   e `f3` é média de medidas reais.

## Sustentado por

- `src/mollm_bench/providers.py`
- `src/mollm_bench/cli.py`
- `tests/test_providers.py`
- `tests/test_cli.py`
- `docs/evidence/T04e-falhas-diagnostico.txt`
- `docs/evidence/T04e-timeout-red.txt`
