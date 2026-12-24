# ADR 0032: cada resposta tem limite de tokens, e a resposta cortada é falha do modelo

- **Data:** 24/12/2026
- **Status:** aceita. Implementada em `src/mollm_bench/providers.py`, `src/mollm_bench/cli.py` e
  `src/mollm_bench/release.py`.

## Contexto

A suíte não enviava limite de tamanho de resposta. Na T03, 22 chamadas do `llama3.1:8b` passaram de
300 s, sem causa conhecida.

OBSERVADO em 24/12/2026, na T04, que repetiu as mesmas 600 tentativas recebendo a resposta aos poucos:
25 de 665 chamadas não terminaram em 2.000 pedaços (cerca de 1 token cada). Todas repetiam trechos já
escritos. Nenhuma ficou muda e nenhuma conexão caiu. O modelo não travou: ele se repetiu sem fim.

Pela [ADR 0018](0018-paciencia-do-cliente-nao-e-falha-do-modelo.md), espera estourada não é falha do
modelo e para a coleta. Isso continua certo para a lentidão, mas esconde a repetição sem fim, que é
defeito da configuração medida.

## Decisão

1. **Todo pedido leva `max_tokens`, com padrão de 1.024.** `--max-output-tokens` o ajusta.
2. **Resposta cortada pelo limite (`finish_reason: length`) é tentativa falha**, mesmo que já traga uma
   linha `Answer:`. O modelo não terminou.
3. **O custo e a latência dela contam**, e ela não é repetida: o provedor respondeu e cobrou.
4. **O limite é condição da medição.** Ele vai para o manifesto (esquema 4), e a retomada com outro
   valor é recusada, como manda a [ADR 0027](0027-retomada-so-nas-mesmas-condicoes.md).
5. **A versão passa a 0.6.0.** O piloto em andamento continua na 0.3.0, sem limite.

**Por que 1.024:** na T04, toda repetição já tinha começado antes de 470 pedaços, e 639 das 640
respostas normais tiveram até 520. A exceção teve 1.629 e seria cortada. A cerca de 13 tokens por
segundo, o limite leva uns 80 s, abaixo da espera padrão de 180 s. O valor saiu dos dados de um só
modelo e não foi testado em dados novos.

## Consequências

- Repetição sem fim passa a contar na taxa de falha (`f4`) e na restrição de disponibilidade (`g2`).
- **Modelos que raciocinam em segredo podem precisar de um limite maior**, quando o provedor conta esse
  raciocínio no limite. Com 1.024, a resposta visível pode nem começar. Confira na calibração de cada
  modelo.
- O limite vale por chamada. Uma tentativa com vários passos ou amostras pode gerar mais.
- OBSERVADO em uma chamada real ao `gemini-3.1-flash-lite`, com limite de 20: ele devolveu
  `finish_reason: length`, e a suíte registrou falha com custo. NÃO MEDIDO em outros provedores.
- Um provedor que recuse o campo `max_tokens` não funciona com esta versão.
- **A margem da [ADR 0030](0030-cot-escreve-o-raciocinio-antes.md) fica apertada.** A regra foi julgada
  na T03 e cumprida. Na T04, porém, `cot` da 0.5.0 teve chamada sem fim em 3 de 120 tentativas do
  `llama3.1:8b` (2,5 pontos acima da 0.4.0). Sem nova chamada, as três seriam falhas, acima dos 2 pontos
  que a regra admite. A redação ficou por ora, e a
  [ADR 0033](0033-cot-e-a-repeticao-sem-fim.md) a confirmou com 600 tentativas novas.

## Alternativas consideradas

1. **Só diminuir a espera.** Rejeitada: mediria a velocidade da máquina, e a coleta pararia em vez de
   registrar o defeito.
2. **Aproveitar a linha `Answer:` de uma resposta cortada.** Rejeitada: a última linha pode ser parte da
   repetição, e um modelo que não termina pareceria funcionar.
3. **Tentar de novo.** Rejeitada: esconderia o defeito e pagaria duas vezes.
4. **Penalizar repetição na amostragem.** Rejeitada: mudaria o modelo medido, e nem todo provedor
   oferece o mesmo parâmetro.

## Sustentado por

- `src/mollm_bench/providers.py`
- `src/mollm_bench/cli.py`
- `src/mollm_bench/release.py`
- `tests/test_providers.py`
- `tests/test_cli.py`
- `docs/evidence/T04q-red.txt`
- `docs/evidence/T04q-repeticao-sem-fim.txt`
- `experiments/T04/`
