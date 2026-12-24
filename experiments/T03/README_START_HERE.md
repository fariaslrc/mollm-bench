# T03: o `cot` volta a raciocinar quando o prompt pede o raciocínio antes?

## 1. Para que serve

A T02 mostrou que a resposta curta reduz o erro, mas também que os modelos deixaram de raciocinar na
variante `cot`. A suíte 0.5.0 pede primeiro uma linha de raciocínio e só depois a resposta. Este teste
faz as mesmas 60 perguntas, novas, a cinco prompts, nos três modelos já instalados: `cot` das versões
0.3.0, 0.4.0 e 0.5.0, uma redação reserva e `zero_shot`, como referência.

São 1.800 tentativas. A previsão é de **1 a 2 horas**, mais do que a T02, porque agora os modelos devem
escrever mais. Não usa chave nem serviço pago.

## 2. Passo a passo (PowerShell)

Feche jogos, navegador e outros programas pesados: eles mudam a energia e a latência medidas. Deixe o
computador na tomada e sem suspender.

### Passo 1: conferir

```
nvidia-smi
Invoke-RestMethod http://127.0.0.1:11434/api/version
```

Se o Ollama não responder, abra o aplicativo pelo menu Iniciar e repita. A pasta desta tarefa deve ter
`comparar_prompts.py`, `perguntas_ja_usadas.json`, `suite-0.3.0.zip`, `suite-0.4.0.zip`,
`suite-0.5.0.zip` e `hotpot_dev_distractor_v1.json` (cerca de 46 MB).

### Passo 2: executar, em segundo plano

```
python "G:\My Drive\paper\1_para_executar\T03_cot_raciocina\comparar_prompts.py"
```

Se neste computador a pasta aparecer como `G:\Meu Drive`, ajuste o caminho.

O teste trabalha em `%USERPROFILE%\mollm-exec\T03\` e entrega sozinho em `2_resultados\`. Cada
tentativa é gravada na hora: se o computador reiniciar ou o programa cair, rode o mesmo comando e ele
continua de onde parou. Uma chamada que passe de 300 s é repetida uma vez, sem parar o teste.

### Passo 3: conferir a entrega

- **Última linha começando com `OK`:** confira que `T03_resultado.json` e `T03_log.txt` estão em
  `2_resultados\`. A tarefa está concluída, qualquer que seja o valor das linhas `rule of ADR 0030`.
- **`FAILED`:** rode o mesmo comando mais uma vez, porque ele retoma. Se falhar de novo, pare. O
  próprio teste já terá gravado `T03_FALHOU.txt`. Não altere o código.

## 3. O que é esperado

`"met": false` não é falha da tarefa: quer dizer que aquela redação não fez os modelos raciocinarem, e
essa resposta também interessa.
