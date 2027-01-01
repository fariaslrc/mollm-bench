# T08: a coleta completa da primeira tarefa, no PC_UFPE

## 1. Para que serve

Esta é a coleta do artigo: 432 configurações, 50 perguntas, 2 sementes e 5 repetições, em um total de 216.000
tentativas. Na RTX 2060, a previsão era de 8 a 11 dias. No PC_UFPE, quem diz é a conferência do passo 2. Não usa chave
nem serviço pago. O valor em dólares do registro é calculado pelo tamanho do modelo, e nada é cobrado.

O tempo de resposta é um dos objetivos medidos. Por isso, a coleta **começa e termina no mesmo computador**, e a placa de
vídeo não pode ser usada para outra coisa enquanto ela roda. Se outras pessoas usam o PC_UFPE, combine antes.

## 2. Passo a passo

Os comandos são do PowerShell. No Linux, são os mesmos, com `python3` e os caminhos de lá.

### Passo 1: preparar o computador

São necessários o Python 3.11 ou mais novo, o [Ollama](https://ollama.com/download) e os três modelos (cerca de 12 GB):

```
ollama pull qwen2.5:3b
ollama pull qwen2.5:7b
ollama pull llama3.1:8b
```

O Ollama deve atender só este computador (`127.0.0.1`). Depois de instalar, **não atualize o Ollama nem os modelos até o
fim**: o programa para se a versão mudar. Desligue a suspensão e pause as atualizações do sistema.

A pasta deve ter `coletar.py`, `suite-0.13.0.zip` e `hotpot_dev_distractor_v1.json` (cerca de 46 MB). Se o Google Drive
não estiver neste computador, copie a pasta para ele e acrescente `--results <pasta>` aos dois comandos abaixo.

### Passo 2: conferir, em poucos minutos

```
python "G:\My Drive\paper\1_para_executar\T08_coleta\coletar.py" --check
```

- **`READY`:** a última linha traz a previsão em dias. **Até 14 dias, siga para o passo 3.** Acima disso, pare e avise o
  autor.
- **`NOT READY`:** a linha diz o motivo. Se for `is not the file that T07 measured`, pare e avise o autor.

O resultado fica em `2_resultados\T08_conferencia.txt`.

### Passo 3: executar, em segundo plano

```
python "G:\My Drive\paper\1_para_executar\T08_coleta\coletar.py"
```

O programa trabalha em `mollm-exec\T08\`, na pasta do usuário. A cada 15 minutos ele atualiza
`2_resultados\T08_andamento.txt`, e uma vez por dia copia a coleta para `T08_releases\`.

**Rode uma cópia só.** Se o computador reiniciar ou o programa parar, o mesmo comando continua de onde parou.

### Passo 4: conferir a entrega

- **Última linha começando com `OK`:** confira `T08_resultado.json`, `T08_log.txt`, `T08_configuracoes.json` e a pasta
  `T08_releases\` em `2_resultados\`. A tarefa está concluída.
- **`FAILED` com `changed since the collection began` ou `while collecting`:** pare e avise o autor. Não rode de novo.
- **Outro `FAILED`:** confira se o Ollama está aberto e rode o mesmo comando mais uma vez. Se falhar de novo, pare. O
  programa já terá gravado `T08_FALHOU.txt`. Não altere o código.

## 3. O que o programa faz sozinho

- No Windows, impede a suspensão enquanto roda.
- Confere se os modelos são exatamente os que o T07 mediu.
- Espera cerca de 30 minutos se o Ollama cair, e retoma.
- Depois de uma queda de energia, separa o que ficou gravado pela metade e mede de novo.
- Se mais de 5% das tentativas de uma repetição falharem por erro do servidor, para, separa essa repetição e mede de novo.
  Uma resposta longa demais é falha do modelo, e fica registrada.
