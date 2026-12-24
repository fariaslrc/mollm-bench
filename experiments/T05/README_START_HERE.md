# T05: a redação do `cot` faz o modelo se repetir sem fim?

## 1. Para que serve

A T04 mostrou que o `llama3.1:8b` às vezes repete o mesmo trecho e não termina. Este teste mede, com
perguntas novas e respostas limitadas a 1.024 tokens, três prompts: o `cot` atual, o mesmo `cot` com uma
frase a mais e o `zero_shot`, como referência. A regra que decide entre eles já está escrita.

São 2.520 tentativas: 1.800 no `llama3.1:8b` e 360 em cada `qwen2.5` (3b e 7b), todos já instalados. A
previsão é de **2 a 3 horas**. Não usa chave nem serviço pago.

## 2. Passo a passo (PowerShell)

Deixe o computador na tomada, sem suspender, e feche programas pesados.

### Passo 1: conferir

```
nvidia-smi
Invoke-RestMethod http://127.0.0.1:11434/api/version
```

Se o Ollama não responder, abra o aplicativo pelo menu Iniciar. A pasta deve ter `medir_cot.py`,
`comparar_prompts.py`, `perguntas_ja_usadas.json`, `suite-0.6.0.zip` e `hotpot_dev_distractor_v1.json`
(cerca de 46 MB).

### Passo 2: executar, em segundo plano

```
python "G:\My Drive\paper\1_para_executar\T05_cot_firme\medir_cot.py"
```

Execute só esse arquivo; `comparar_prompts.py` é usado por ele. Se a pasta aparecer como
`G:\Meu Drive`, ajuste o caminho. O teste trabalha em `%USERPROFILE%\mollm-exec\T05\` e grava cada
tentativa na hora: se for interrompido, o mesmo comando continua de onde parou.

### Passo 3: conferir a entrega

- **Última linha começando com `OK`:** confira `T05_resultado.json` e `T05_log.txt` em
  `2_resultados\`. A tarefa está concluída, qualquer que seja a linha `decision`.
- **`FAILED`:** rode o mesmo comando mais uma vez, porque ele retoma. Se falhar de novo, pare. O próprio
  teste já terá gravado `T05_FALHOU.txt`. Não altere o código.

`false` na linha `rule of ADR 0033` não é falha da tarefa: é um dos resultados possíveis.
