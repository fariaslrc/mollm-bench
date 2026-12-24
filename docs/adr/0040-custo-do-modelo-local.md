# ADR 0040: o custo de um modelo local vem do tamanho dele

- **Data:** 24/12/2026
- **Status:** aceita. Implementada em `src/mollm_bench/providers.py`, `src/mollm_bench/cli.py` e
  `src/mollm_bench/release.py`. Conferida com os tokens da T06; NÃO MEDIDO em uma coleta feita com ela.

## Contexto

O estudo usa modelos locais como base ([ADR 0039](0039-desenho-do-estudo.md)), e ninguém cobra por eles.
Registrar zero apagaria o segundo objetivo e o cenário `low_budget`. A
[ADR 0009](0009-camada-gratuita.md) já recusava o custo zero e mandava usar o preço de tabela, mas um modelo
aberto não tem uma tabela só. Na [leitura de 24/12/2026](../evidence/T15a-custo-local.txt):

- o mesmo Llama 3.1 de 8B ia de USD 0,02 a 0,22 por milhão de tokens de entrada, conforme o provedor;
- um modelo de 3B custava mais que um de 8B;
- os dois Qwen 2.5 usados aqui já não apareciam na lista consultada.

Esses preços dizem mais sobre a concorrência entre provedores do que sobre o modelo.

## Decisão

1. **O preço segue o número de parâmetros**, pela tabela que a
   [Fireworks AI](https://docs.fireworks.ai/serverless/pricing) publica para modelos abertos, lida em
   24/12/2026. Entrada e saída custam o mesmo:

   | Tamanho | USD por milhão de tokens |
   |---|---|
   | menos de 4B | 0,10 |
   | de 4B a 16B | 0,20 |
   | mais de 16B | 0,90 |

2. **A tabela pertence à versão da suíte.** Ela fica no código, e mudar um número pede outra versão. A suíte
   passa a 0.10.0.
3. **O comando recebe o tamanho, e não o preço:** `--model-size MODELO=BILHÕES`. O manifesto registra a base
   `size`, ao lado de `billed` e `list`.
4. **As bases não se misturam.** `--model-size` junto com `--price` ou `--price-basis` é recusado.
5. **Custo zero passa a gerar aviso** antes da coleta. Não é recusado, porque serve para testar a cadeia.
6. **O teto do `low_budget` não muda.** Ele foi publicado antes dos dados
   ([ADR 0011](0011-cenarios-nomeados.md)), e ajustá-lo depois de ver custos seria escolher o resultado.

## Consequências

- O custo depende só da contagem de tokens, então não muda de uma máquina para outra. Na T06 ele separa as 12
  configurações e não repete a latência: a correlação entre as duas ordens é 0,38.
- **É um custo calculado, e não pago.** O artigo precisa dizer isso, e também que o modelo local está
  quantizado, enquanto o preço é o de um serviço.
- **Dentro de uma faixa, o tamanho não pesa.** Um modelo de 7B e um de 8B custam o mesmo por token.
- **O cenário `low_budget` ainda não exclui ninguém na T06**, em que o maior custo é USD 0,20 por mil. A
  estimativa é que cinco amostras cheguem perto do teto de USD 1,00. Se o catálogo ampliado também não o
  alcançar, o cenário não restringe nada, e o artigo precisa dizer isso ou deixá-lo de fora.
- **O teto de gasto da coleta (`--budget`) conta esse dinheiro calculado.** Uma coleta local longa precisa de
  um valor folgado, ou para no meio sem ter gastado nada.
- A tabela não cobre modelos de mistura de especialistas (MoE), que têm outra faixa na mesma fonte.
- Os releases `local-01` e `local-01-corte` ficam como rodaram, com custo zero. Como os tokens foram guardados,
  o custo deles pode ser refeito sem nova coleta.

## Alternativas consideradas

1. **O preço de mercado de cada modelo.** Rejeitada pelos três motivos do contexto.
2. **Energia da placa.** Rejeitada: vale só para uma máquina, e a medição da T01 incluiu o tempo de download.
3. **Tempo de uso da placa.** Rejeitada: seria a latência multiplicada por uma constante, e o problema
   perderia um objetivo.
4. **Contar tokens, sem preço.** Rejeitada: trataria igual o token de um modelo pequeno e o de um grande, e o
   teto do `low_budget` está em dólares.

## Sustentado por

- `src/mollm_bench/providers.py`
- `src/mollm_bench/cli.py`
- `src/mollm_bench/release.py`
- `tests/test_cli.py`
- `docs/evidence/T15a-custo-local.txt`
- `docs/evidence/T15a-red.txt`
- `docs/evidence/T15a-mutacoes.txt`
