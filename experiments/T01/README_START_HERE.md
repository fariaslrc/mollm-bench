# T01: teste da máquina com modelos locais

## 1. Para que serve

Saber se a RTX 2060 consegue rodar a coleta do MOLLM-Bench com modelos abertos, e em quanto tempo.
São 10 perguntas do HotpotQA, 4 configurações e 2 repetições em três modelos: `qwen2.5:3b`,
`qwen2.5:7b` e `llama3.1:8b`. **Não é resultado de artigo:** serve para medir a máquina e achar
defeitos.

O teste não usa chave nem serviço pago. A internet só é usada para instalar programas e baixar os
modelos, cerca de 12 GB. Deixe pelo menos 25 GB livres no disco C.

## 2. Passo a passo (PowerShell)

Feche jogos, navegador e outros programas pesados: o monitor e eles usam a memória da placa. Deixe
o computador na tomada e sem suspender.

### Passo 1: conferir os programas

```
nvidia-smi
python --version
ollama --version
```

- `nvidia-smi` precisa mostrar a RTX 2060. Se falhar, grave a saída em
  `2_resultados\T01_FALHOU.txt` e pare.
- Python 3.11 ou mais novo. Se faltar: `winget install Python.Python.3.12`
- Ollama. Se faltar: `winget install Ollama.Ollama`

Depois de instalar algo, abra um terminal novo.

### Passo 2: conferir se o Ollama responde

```
Invoke-RestMethod http://127.0.0.1:11434/api/version
```

Se não responder, abra o aplicativo Ollama pelo menu Iniciar e repita.

### Passo 3: conferir se o Drive terminou de baixar o pacote

A pasta desta tarefa deve ter `teste_maquina.py`, `mollm-bench-b00cd6d.zip` e
`hotpot_dev_distractor_v1.json` (cerca de 46 MB). O teste confere a integridade dos dados e avisa
se o arquivo ainda estiver incompleto.

### Passo 4: executar

```
python "G:\My Drive\paper\1_para_executar\T01_teste_maquina\teste_maquina.py"
```

Rode em segundo plano, porque o download dos modelos pode demorar. O teste baixa os modelos que
faltarem, trabalha em `%USERPROFILE%\mollm-exec\T01\` e entrega sozinho em `2_resultados\`.

### Passo 5: conferir a entrega

- **Última linha começando com `OK`:** confira que `T01_resultado.json` e `T01_log.txt` estão em
  `2_resultados\`. A tarefa está concluída.
- **`FAILED`:** o próprio teste grava também `T01_FALHOU.txt`. Não corrija o código e não repita;
  pare e avise.

## 3. O que é esperado

- Um modelo que não cabe inteiro na placa usa também o processador e fica mais lento. Isso não é
  falha: o teste registra a proporção em `gpu_share`.
- Respostas erradas também não são falha. Modelos pequenos erram bastante nestas perguntas.
