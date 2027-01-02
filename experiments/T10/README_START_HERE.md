# T10: as coletas completas do FinQA e do MBPP, no PC_UFPE

## 1. Para que serve

São duas coletas, na mesma forma da T08: 432 configurações, 50 perguntas, 2 sementes e 5 repetições, em um total de
216.000 tentativas cada uma. Não usam chave nem serviço pago.

| Coleta | Comando | Previsão, pelos tempos do piloto |
| --- | --- | --- |
| FinQA | `coletar.py finqa` | cerca de 4 dias |
| MBPP | `coletar.py mbpp` | cerca de 7 dias |

**Uma de cada vez, e nesta ordem.** Entre as duas, o computador pode ser usado para outra fila. Dentro de cada uma, não.

O tempo de resposta é medido: **ninguém pode usar a placa de vídeo nem o MATLAB enquanto uma coleta roda.** Cada coleta
começa e termina neste computador.

**Nada do que os modelos escrevem é executado aqui.** As respostas em código só são guardadas.

## 2. Antes de começar

- O Ollama e os três modelos são os do piloto (T09). **Não atualize o Ollama nem os modelos até o fim**: o programa para se
  a versão mudar. Não mude a configuração do Ollama e não instale nada.
- O programa abre um servidor Ollama próprio, na porta 11500, com 8.192 tokens de contexto, e o fecha no fim.
- Desligue a suspensão e pause as atualizações do Windows até depois do fim previsto.

## 3. Passo a passo

Os comandos são do PowerShell. Para o MBPP, troque `finqa` por `mbpp`.

### Passo 1: conferir, em poucos minutos

```
python "G:\My Drive\paper\1_para_executar\T10_coletas\coletar.py" finqa --check
```

- **`READY`:** siga para o passo 2.
- **`NOT READY` com `MATLAB is open` ou `is holding`:** outro programa está usando o computador. Espere ele terminar. Não
  encerre programas de outras pessoas.
- **`NOT READY` com outro motivo:** pare e avise o autor.

O resultado fica em `2_resultados\T10_finqa_conferencia.txt`.

### Passo 2: executar, em segundo plano

```
python "G:\My Drive\paper\1_para_executar\T10_coletas\coletar.py" finqa
```

O programa trabalha em `mollm-exec\T10\`, na pasta do usuário. A cada 15 minutos, atualiza
`2_resultados\T10_finqa_andamento.txt`, e uma vez por dia copia a coleta para `T10_releases\`.

**Rode uma cópia só.** Se o computador reiniciar ou o programa parar, o mesmo comando continua de onde parou.

### Passo 3: conferir a entrega

- **Última linha começando com `OK`:** confira em `2_resultados\` os arquivos `T10_finqa_resultado.json`,
  `T10_finqa_log.txt` e `T10_finqa_configuracoes.json`, e a pasta `T10_releases\finqa-01\`. Essa coleta está concluída.
- **`FAILED` com `changed since the collection began` ou `while collecting`:** pare e avise o autor. Não rode de novo.
- **Outro `FAILED`:** rode o mesmo comando mais uma vez. Se falhar de novo, pare. O programa já terá gravado
  `T10_finqa_FALHOU.txt`. Não altere o código.

No MBPP, a pasta é `T10_releases\mbpp-01-sem-nota\`.

Se o programa for interrompido à força, pode sobrar um Ollama na porta 11500. O aviso é `something already answers`. Nesse
caso, pare e avise o autor.

## 4. O que o programa faz sozinho

- Impede a suspensão por inatividade enquanto roda.
- Confere se os modelos são exatamente os do piloto e se cabem inteiros na placa.
- Se o servidor cair, abre outro e retoma.
- Depois de uma queda de energia, separa o que ficou gravado pela metade e mede de novo.
- Se mais de 5% das tentativas de uma repetição falharem por erro do servidor, separa essa repetição e mede de novo.
- Anota no registro se o MATLAB estiver aberto durante a coleta.
