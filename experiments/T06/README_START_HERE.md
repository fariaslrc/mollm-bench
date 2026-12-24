# T06: a coleta guarda todas as respostas?

## 1. Para que serve

A suíte 0.8.0 passou a guardar cada resposta dos modelos. Este teste roda o comando de coleta com os três
modelos locais, **interrompe a coleta de propósito**, retoma e confere tudo o que ficou gravado. Depois faz
uma coleta minúscula com respostas de no máximo 20 tokens, para ver como uma resposta cortada é registrada.

São 480 tentativas na coleta principal e 8 na segunda. A previsão é de **20 a 40 minutos**. Não usa chave
nem serviço pago, e os modelos já estão instalados.

## 2. Passo a passo (PowerShell)

Deixe o computador na tomada, sem suspender, e feche programas pesados.

### Passo 1: conferir

```
nvidia-smi
Invoke-RestMethod http://127.0.0.1:11434/api/version
```

Se o Ollama não responder, abra o aplicativo pelo menu Iniciar. A pasta deve ter `coletar.py`,
`suite-0.8.0.zip` e `hotpot_dev_distractor_v1.json` (cerca de 46 MB).

### Passo 2: executar, em segundo plano

```
python "G:\My Drive\paper\1_para_executar\T06_coleta_local\coletar.py"
```

Se a pasta aparecer como `G:\Meu Drive`, ajuste o caminho. O teste trabalha em
`%USERPROFILE%\mollm-exec\T06\`. A linha `killed on purpose` é esperada: é a interrupção do teste. Se ele
parar por outro motivo, o mesmo comando continua de onde parou.

### Passo 3: conferir a entrega

- **Última linha começando com `OK`:** confira `T06_resultado.json`, `T06_log.txt` e a pasta
  `T06_releases\` em `2_resultados\`. A tarefa está concluída, qualquer que seja a linha `decision`.
- **`FAILED`:** rode o mesmo comando mais uma vez, porque ele retoma. Se falhar de novo, pare. O próprio
  teste já terá gravado `T06_FALHOU.txt`. Não altere o código.

Uma linha `NO` na lista final não é falha da tarefa: é um dos resultados possíveis.
