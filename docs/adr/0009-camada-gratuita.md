# ADR 0009: coletar sob uma camada gratuita

- **Data:** 20/12/2026
- **Status:** aceita. Implementada em `src/mollm_bench/providers.py` e `src/mollm_bench/cli.py`. Para modelos
  locais, a base do preço está na [ADR 0040](0040-custo-do-modelo-local.md).

## Contexto

A primeira chave disponível é de camada gratuita. Isso muda três coisas, e nenhuma delas é
detalhe de implementação.

1. **Nada é cobrado.** O objetivo `f2` deixaria de significar qualquer coisa se registrássemos
   zero, e registrar o preço da tabela sem dizer que é tabela seria falso.
2. **A cota é apertada**, em chamadas por minuto e por dia. Uma coleta que ignora o ritmo vira uma
   sequência de 429, e a suíte registraria como falha do modelo o que é limite da conta.
3. **Nem todo endpoint aceita todo parâmetro.** Um campo recusado derruba todas as chamadas.

## Decisão

1. **O manifesto declara a base do preço**, `billed` ou `list`. Em camada gratuita, `list`: os
   preços vêm da tabela publicada e nada foi cobrado. O esquema do release vai para a versão 2 por
   causa desse campo.
2. **Um limitador de ritmo espera antes de chamar**, em vez de descobrir o limite depois. Esperar é
   mais barato do que ser recusado, e impede que limite de conta entre nos dados como falha.
3. **429 é `RateLimited`, não erro comum**, e espera um tempo fixo mais longo. Dobrar a partir de
   um segundo não atravessa uma janela de cota.
4. **A semente é opcional.** Onde o endpoint a recusa, ela sai do corpo da requisição. O custo é
   real e precisa ser dito: a amostragem do provedor deixa de ser variável controlada e passa a
   ser ruído, que é justamente o que a suíte sabe guardar.
5. **O ensaio avisa quantos dias o plano levaria** sob a cota diária informada, antes de qualquer
   chamada.

## Consequências

- Um release coletado em camada gratuita é legítimo e comparável, desde que `price_basis` seja
  lido junto. Comparar custo entre um release `list` e um `billed` exige dizer isso no texto.
- Sem semente, duas repetições da mesma configuração diferem também pela amostragem do provedor. A
  ADR 0001 já trata isso como ruído preservado; aqui o ruído apenas aumenta.
- Cota diária pequena torna inviável um release completo. A camada gratuita serve para provar a
  cadeia de ponta a ponta e para coletas pequenas, não para a suíte 1.0.

## Alternativas consideradas

1. **Registrar custo zero.** Rejeitada: apagaria um objetivo inteiro do problema.
2. **Ignorar o ritmo e confiar na repetição.** Rejeitada: transforma limite de conta em falha do
   modelo, contaminando `f4` e a taxa de falha.
3. **Esperar uma conta paga para medir qualquer coisa.** Rejeitada: a cadeia inteira continua sem
   nenhuma verificação contra provedor real, que é o maior risco aberto do projeto.

## Sustentado por

- `src/mollm_bench/providers.py`
- `src/mollm_bench/cli.py`
- `src/mollm_bench/release.py`
- `tests/test_providers.py`
- `tests/test_cli.py`
- `docs/coleta.md`
