# T04: por que algumas chamadas do `llama3.1:8b` passaram de 300 s?

## 1. Para que serve

Na T03, 22 chamadas do `llama3.1:8b` não terminaram em 300 s, enquanto todas as outras levaram no
máximo 35 s. Este teste repete as mesmas chamadas, na mesma ordem, recebendo a resposta aos poucos, e
classifica cada chamada:

- `answered`: respondeu normalmente;
- `runaway`: escreveu 2.000 pedaços sem parar (a maior resposta normal da T03 teve 618 tokens);
- `stalled`: ficou 90 s sem enviar nada;
- `broke`: o servidor derrubou a conexão.

São 600 tentativas, só com o `llama3.1:8b`, que já está instalado. A previsão é de **40 a 75 minutos**.
Não usa chave nem serviço pago.

## 2. Passo a passo (PowerShell)

Deixe o computador na tomada, sem suspender, e feche programas pesados. **Não reinicie o Ollama** nem
mude nada nele: o objetivo é encontrar o mesmo problema.

### Passo 1: conferir

```
nvidia-smi
Invoke-RestMethod http://127.0.0.1:11434/api/version
```

Se o Ollama não responder, abra o aplicativo pelo menu Iniciar. A pasta deve ter
`diagnosticar_timeouts.py`, `comparar_prompts.py`, `perguntas_ja_usadas.json`, três arquivos
`suite-*.zip` e `hotpot_dev_distractor_v1.json` (cerca de 46 MB).

### Passo 2: executar, em segundo plano

```
python "G:\My Drive\paper\1_para_executar\T04_timeouts\diagnosticar_timeouts.py"
```

Execute só esse arquivo; `comparar_prompts.py` é usado por ele. Se a pasta aparecer como
`G:\Meu Drive`, ajuste o caminho. O teste trabalha em `%USERPROFILE%\mollm-exec\T04\` e, se for
interrompido, o mesmo comando continua de onde parou.

### Passo 3: conferir a entrega

- **Última linha começando com `OK`:** confira `T04_resultado.json` e `T04_log.txt` em
  `2_resultados\`. Linhas `stalled` e `runaway` são o que o teste procura, e não falha da tarefa.
- **`FAILED`:** rode o mesmo comando mais uma vez. Se falhar de novo, pare, sem alterar o código.

O resultado inclui avisos e erros do registro do Ollama (`server.log`), sem o nome da pasta do usuário.
