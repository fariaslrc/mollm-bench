# T02: pedir resposta curta reduz o erro, ou só encurta o texto?

## 1. Para que serve

A T01 mostrou respostas certas perdendo pontos por serem frases longas. A suíte 0.4.0 pede só a
resposta. Este teste faz as mesmas 60 perguntas às versões 0.3.0 e 0.4.0, nos três modelos da T01, e
mede de novo a energia da placa, agora sem contar downloads. São 1.440 tentativas, **cerca de 1 hora**.

Não usa chave nem serviço pago. Os modelos já foram baixados na T01.

## 2. Passo a passo (PowerShell)

Feche jogos, navegador e outros programas pesados: eles mudam a energia e a latência medidas. Deixe o
computador na tomada e sem suspender.

### Passo 1: conferir

```
nvidia-smi
Invoke-RestMethod http://127.0.0.1:11434/api/version
```

Se o Ollama não responder, abra o aplicativo pelo menu Iniciar e repita. A pasta desta tarefa deve
ter `comparar_prompts.py`, `perguntas_ja_usadas.json`, `suite-0.3.0.zip`, `suite-0.4.0.zip` e
`hotpot_dev_distractor_v1.json` (cerca de 46 MB).

### Passo 2: executar, em segundo plano

```
python "G:\My Drive\paper\1_para_executar\T02_resposta_curta\comparar_prompts.py"
```

O teste trabalha em `%USERPROFILE%\mollm-exec\T02\` e entrega sozinho em `2_resultados\`. Cada
tentativa é gravada na hora: se o computador reiniciar ou o programa cair, rode o mesmo comando e ele
continua de onde parou.

### Passo 3: conferir a entrega

- **Última linha começando com `OK`:** confira que `T02_resultado.json` e `T02_log.txt` estão em
  `2_resultados\`. A tarefa está concluída, qualquer que seja o valor da linha `rule of ADR 0029`.
- **`FAILED`:** rode o mesmo comando mais uma vez, porque ele retoma. Se falhar de novo, pare. O
  próprio teste já terá gravado `T02_FALHOU.txt`. Não altere o código.

## 3. O que é esperado

Um `False` na regra não é falha da tarefa: quer dizer que a mudança do prompt não ajudou, e essa
resposta também interessa.
