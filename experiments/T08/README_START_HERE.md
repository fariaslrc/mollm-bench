# T08: a coleta completa da primeira tarefa

## 1. Para que serve

Esta é a coleta do artigo: 432 configurações, 50 perguntas, 2 sementes e 5 repetições, em um total de 216.000
tentativas nos três modelos já instalados. A previsão é de **8 a 11 dias**. Não usa chave nem serviço pago. O valor em
dólares do registro é o preço calculado pelo tamanho do modelo, e nada é cobrado.

O tempo de resposta é um dos objetivos medidos. Por isso, **não use a placa de vídeo para outra coisa** enquanto a coleta
roda: nada de jogos, vídeo pesado ou outro modelo.

## 2. Passo a passo (PowerShell)

### Passo 1: preparar o computador

1. Deixe o computador na tomada, com a suspensão desligada, e pause as atualizações do Windows pelo maior prazo que ele
   oferecer.
2. **Não atualize o Ollama nem baixe os modelos de novo até o fim.** Se o aplicativo oferecer uma atualização, recuse. O
   programa para se a versão mudar, porque respostas de versões diferentes não podem se misturar.
3. Confira:

```
nvidia-smi
Invoke-RestMethod http://127.0.0.1:11434/api/version
```

A pasta deve ter `coletar.py`, `suite-0.12.0-d173ab8.zip` e `hotpot_dev_distractor_v1.json` (cerca de 46 MB).

### Passo 2: executar, em segundo plano

```
python "G:\My Drive\paper\1_para_executar\T08_coleta\coletar.py"
```

Se a pasta aparecer como `G:\Meu Drive`, ajuste o caminho. O programa trabalha em `%USERPROFILE%\mollm-exec\T08\`. A cada
15 minutos ele atualiza `2_resultados\T08_andamento.txt`, e uma vez por dia copia a coleta para `T08_releases\`.

**Rode uma cópia só.** Se o computador reiniciar ou o programa parar, o mesmo comando continua de onde parou.

### Passo 3: conferir a entrega

- **Última linha começando com `OK`:** confira `T08_resultado.json`, `T08_log.txt`, `T08_configuracoes.json` e a pasta
  `T08_releases\` em `2_resultados\`. A tarefa está concluída.
- **`FAILED` com `changed since the collection began` ou `while collecting`:** pare e avise o autor. Não rode de novo.
- **Outro `FAILED`:** confira se o Ollama está aberto e rode o mesmo comando mais uma vez. Se falhar de novo, pare. O
  programa já terá gravado `T08_FALHOU.txt`. Não altere o código.

## 3. O que o programa faz sozinho

- Impede a suspensão do Windows enquanto roda.
- Espera até 30 minutos se o Ollama cair, e retoma.
- Depois de uma queda de energia, separa o que ficou gravado pela metade e mede de novo.
- Se mais de 5% das tentativas de uma repetição falharem por erro do servidor, para, separa essa repetição e mede de novo.
  Uma resposta longa demais é falha do modelo, e fica registrada.
