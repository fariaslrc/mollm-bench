# T07: a temperatura faz o erro variar entre repetições?

## 1. Para que serve

O estudo pergunta quanto um método se engana por causa do ruído. Em temperatura zero, os modelos locais quase
não variam. Este teste mede quanto a nota de uma pergunta muda de um sorteio para outro em quatro temperaturas:
0, 0,3, 0,7 e 1,0. O resultado decide quais entram na coleta completa. A regra foi escrita antes.

São 4.800 tentativas nos três modelos já instalados. A previsão é de **3 a 5 horas**. Não usa chave nem serviço
pago. A linha `about USD 0.80` do registro é o preço calculado pelo tamanho do modelo, e nada é cobrado.

## 2. Passo a passo (PowerShell)

Deixe o computador na tomada, sem suspender, e feche programas pesados. Rodar durante a noite é uma boa opção.

### Passo 1: conferir

```
nvidia-smi
Invoke-RestMethod http://127.0.0.1:11434/api/version
```

Se o Ollama não responder, abra o aplicativo pelo menu Iniciar. A pasta deve ter `medir_ruido.py`,
`suite-0.12.0.zip` e `hotpot_dev_distractor_v1.json` (cerca de 46 MB).

### Passo 2: executar, em segundo plano

```
python "G:\My Drive\paper\1_para_executar\T07_ruido\medir_ruido.py"
```

Se a pasta aparecer como `G:\Meu Drive`, ajuste o caminho. O teste trabalha em `%USERPROFILE%\mollm-exec\T07\` e
mostra o andamento a cada 5 minutos. Se ele parar por qualquer motivo, o mesmo comando continua de onde parou.

### Passo 3: conferir a entrega

- **Última linha começando com `OK`:** confira `T07_resultado.json`, `T07_log.txt` e a pasta `T07_releases\` em
  `2_resultados\`. A tarefa está concluída, qualquer que seja a linha `decision`.
- **`FAILED`:** rode o mesmo comando mais uma vez, porque ele retoma. Se falhar de novo, pare. O próprio teste
  já terá gravado `T07_FALHOU.txt`. Não altere o código.

Uma temperatura marcada `not enough` não é falha: é um dos resultados possíveis.

## 3. Os outros dois programas

`dimensionar.py` e `otimismo.py` rodaram antes, no PC principal, para dimensionar o teste e a coleta. Não precisam
ser executados aqui. Os números deles estão na
[evidência](../../docs/evidence/T15b-dimensionamento.txt).
