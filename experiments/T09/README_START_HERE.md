# T09: o piloto das duas novas tarefas, no PC_UFPE

## 1. Para que serve

Mede, com poucas configurações, se o FinQA (contas sobre relatórios) e o MBPP (funções em Python) servem para a coleta
completa. São 11.160 tentativas com os três modelos locais. A estimativa, ainda sem medição nestas tarefas, é de 6 a 12
horas. Não usa chave nem serviço pago.

O tempo de resposta é medido: **ninguém pode usar a placa de vídeo enquanto ele roda.** Se outras pessoas usam o PC_UFPE,
combine antes.

**Nada do que os modelos escrevem é executado neste computador.** As respostas em código só são guardadas.

## 2. O que muda em relação à T08

O contexto passa de 4.096 para 8.192 tokens. O programa abre um servidor Ollama próprio, na porta 11500, com os mesmos
modelos já baixados, e o fecha no fim. **Não mude a configuração do Ollama, não o atualize e não instale nada.**

## 3. Passo a passo

Os comandos são do PowerShell.

### Passo 1: conferir, em poucos minutos

```
python "G:\My Drive\paper\1_para_executar\T09_piloto\pilotar.py" --check
```

- **`READY`:** os três modelos cabem inteiros na placa. Siga para o passo 2.
- **`NOT READY` com `is holding`:** outro programa está com um modelo na placa. Espere cerca de 5 minutos e repita. Se
  continuar, pare e avise o autor. Não encerre programas de outras pessoas.
- **`NOT READY` com `does not fit`, `is not the file` ou outro motivo:** pare e avise o autor.

O resultado fica em `2_resultados\T09_conferencia.txt`.

### Passo 2: executar, em segundo plano

```
python "G:\My Drive\paper\1_para_executar\T09_piloto\pilotar.py"
```

O programa trabalha em `mollm-exec\T09\`, na pasta do usuário, e atualiza `2_resultados\T09_andamento.txt` a cada 5
minutos. **Rode uma cópia só.** Se ele parar ou o computador reiniciar, o mesmo comando continua de onde parou.

### Passo 3: conferir a entrega

- **Última linha começando com `OK`:** confira `T09_resultado.json`, `T09_log.txt` e a pasta `T09_releases\` em
  `2_resultados\`. A tarefa está concluída.
- **`FAILED`:** rode o mesmo comando mais uma vez. Se falhar de novo, pare. O programa já terá gravado
  `T09_FALHOU.txt`. Não altere o código.

Se o programa for interrompido à força, pode sobrar um Ollama na porta 11500. O aviso é `something already answers`. Nesse
caso, pare e avise o autor.
