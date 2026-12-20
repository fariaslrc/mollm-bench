# ADR 0007: gerador de provedor, teto de gasto e repetição

- **Data:** 20/12/2026
- **Status:** aceita. Implementada em `src/mollm_bench/providers.py`; nenhuma chamada real executada.

## Contexto

A coleta é a única parte do projeto que gasta dinheiro de verdade e a única que depende de um
terceiro instável. Três riscos precisavam de resposta antes da primeira chamada: credencial
vazando, conta estourando e falha transitória derrubando uma coleta de horas.

## Decisão

1. **Um gerador, sem dependência de runtime.** `HTTPGenerator` fala o formato de chat completions
   pela biblioteca padrão. Trocar de provedor é trocar `base_url`, `model` e `pricing`.
2. **A credencial é lida do ambiente a cada chamada**, nunca guardada no objeto, nunca registrada e
   nunca incluída na representação. O repositório não contém chave e o arreio não pede nenhuma:
   quem roda a coleta exporta a sua.
3. **Resposta sem `usage` é erro**, não custo zero. Precificar a zero subestimaria `f2` em silêncio,
   justamente para as configurações que atingiram esse caminho.
4. **O teto cobra depois e barra antes.** O custo da chamada que cruzou o limite é contabilizado,
   porque esse dinheiro já saiu; o que o teto impede é a próxima.
5. **`BudgetExhausted` é sinal de parada, não falha de tentativa.** Precisa subir intacto pelo
   executor, pelo laço de agente e pela medição. Registrado como falha, a coleta seguiria chamando
   o provedor enquanto toda tentativa falhasse em silêncio, e o teto não significaria nada.
6. **Repetição com espera que dobra**, e tentativa reportada como falha quando as tentativas
   acabam. Uma coleta de horas encontra instabilidade de provedor; abortar tudo por isso é pior do
   que registrar a falha, que `f4` e a taxa de falha já sabem representar.

## Consequências

- O custo medido depende da tabela de preços passada ao gerador, que o manifesto congela, conforme
  a ADR 0004.
- A latência medida inclui a rede de quem coleta. Isso precisa constar do manifesto e do artigo:
  `f3` é latência observada naquele ponto de rede, não latência do provedor em abstrato.
- A repetição esconde instabilidade transitória do provedor dentro da latência acumulada. É o
  comportamento desejado para uma coleta, e precisa ser dito ao ler `f3`.
- `BudgetExhausted` não herda de `ProviderError`, e é essa hierarquia que o mantém fora do caminho
  de repetição. Um teste prende essa propriedade, porque ela é fácil de quebrar sem perceber.

## Alternativas consideradas

1. **SDK oficial de um provedor.** Rejeitada: acrescenta dependência pesada e amarra a suíte a um
   fornecedor, sem oferecer nada que o formato de chat completions não dê.
2. **Teto por número de chamadas.** Rejeitada: chamadas custam valores diferentes, então um teto em
   chamadas não é um teto em dinheiro.
3. **Repetir indefinidamente.** Rejeitada: transforma uma indisponibilidade longa em coleta
   infinita, e faz a conta crescer sem supervisão.

## Sustentado por

- `src/mollm_bench/providers.py`
- `tests/test_providers.py`
- `tests/test_pipeline.py`
- `docs/coleta.md`
