# ADR 0022: credencial recusada não é falha do modelo, e não se tenta de novo

- **Data:** 22/12/2026
- **Status:** aceita. Implementada em `src/mollm_bench/providers.py`.

## Contexto

Durante a recoleta do ensaio, a chave da API foi trocada no meio do trabalho. Antes de subir a
coleta com a chave nova, a pergunta apareceu sozinha: e se a chave antiga já tivesse sido
revogada? O provedor responderia 401.

A hierarquia de erros não tinha lugar para isso. 401 e 403 caíam no caminho genérico, onde
`ProviderError` significa "pode ser que uma nova tentativa resolva". O efeito seria:

1. Três tentativas contra uma credencial que nunca vai funcionar, gastando chamadas da cota de
   quem for a próxima chave válida.
2. Depois da última, uma tentativa marcada como falha, escrita no release como modelo que não
   responde, inflando `f4` e podendo empurrar configurações para fora da restrição de
   disponibilidade `g2`.

É o mesmo defeito que a [ADR 0017](0017-recusa-do-provedor-nao-e-falha-do-modelo.md) corrigiu para
503 e 429, na mesma família de erros, sobrevivendo porque ninguém tinha olhado para os códigos de
autenticação.

Há uma diferença em relação aos outros membros da família. Um 503 passa, um 429 vira com a cota.
Uma chave errada continua errada um minuto depois.

## Decisão

1. **401 e 403 viram `CredentialRejected`**, subclasse de `ProviderUnavailable`. Como toda a
   família, ela não vira tentativa falha e encerra a coleta.
2. **Não há nova tentativa.** `ProviderError` ganha `retry_is_pointless`, falso por padrão e
   verdadeiro aqui, e `Retrying` relança na hora. Esperar não compra nada e gasta cota alheia.
3. **A recusa nomeia a variável de ambiente**, não a chave. O transporte conhece o código HTTP;
   só o gerador sabe qual variável guarda a credencial, então ele reembrulha o erro
   acrescentando o nome. O valor nunca aparece, aqui como em `__repr__`.
4. **403 entra junto com 401.** Chave restrita a outro projeto, API não habilitada e chave
   revogada chegam como 403, e nenhuma delas diz nada sobre o modelo. A ação do operador é a
   mesma nos dois casos.

## Consequências

- Uma coleta com credencial inválida para na primeira chamada, sem escrever nada, em vez de
  encher o release de falhas que não aconteceram.
- `retry_is_pointless` abre a porta para outros códigos definitivos, como 404 de modelo que não
  existe. Deliberadamente não fiz isso agora: 404 tem mais de um significado neste endpoint e
  merece a sua própria investigação.
- Trocar de chave no meio de uma coleta continua exigindo reiniciar o processo, porque a chave é
  lida do ambiente do processo. A suíte agora falha de forma legível quando isso é esquecido.

## Alternativas consideradas

1. **Deixar no caminho genérico.** Rejeitada: é o defeito que motivou a ADR 0017, e já custou um
   release uma vez.
2. **Tratar como `MissingCredential`.** Rejeitada: aquele erro é sobre a variável não estar
   definida, e é erro de quem chama, verificado antes de qualquer chamada. Aqui a variável existe
   e o provedor é que recusou; são dois diagnósticos diferentes para o operador.
3. **Tentar uma vez antes de desistir.** Rejeitada: não há cenário em que a segunda chamada com a
   mesma credencial dê outro resultado.
4. **Encerrar o processo na hora, com código de saída.** Rejeitada: a coleta já tem um caminho de
   parada que preserva o que foi escrito e permite retomar, e essa recusa não merece outro.

## Sustentado por

- `src/mollm_bench/providers.py`
- `tests/test_providers.py`
- `tests/test_cli.py`
- `docs/ensaio.md`
- `docs/evidence/T04e-401-red-differential.txt`
