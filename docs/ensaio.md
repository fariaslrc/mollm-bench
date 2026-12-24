# O ensaio: provar a cadeia contra um provedor real

Rótulo de evidência: **NÃO MEDIDO**. Nada neste documento foi executado contra um provedor. Ele
existe para que a primeira execução real seja curta, barata e verificável.

Tudo no repositório hoje é correto por construção e verificado offline. O que nunca aconteceu é uma
chamada de verdade. Enquanto isso não acontecer, o maior risco do projeto continua aberto, e ele
não é de algoritmo: é de contrato com o provedor.

O ensaio responde a cinco perguntas, nesta ordem:

1. A chave funciona no endpoint compatível com OpenAI?
2. O endpoint aceita os campos que o gerador envia, `seed` inclusive?
3. A resposta traz `usage`? Sem ela, a suíte recusa a medição, porque precificar a zero
   subestimaria o objetivo de custo.
4. O laço do agente extrai resposta no formato que o protocolo espera?
5. Um release mínimo fica escrito, legível e com o relatório de cenários?

## 0. O mesmo caminho, sem chave nenhuma

Antes de qualquer chamada, rode o mesmo percurso com um provedor de mentira no lugar do real:

```powershell
python examples/ensaio_offline.py
```

Ele usa os mesmos itens, escreve o mesmo release e imprime o mesmo relatório de cenários, sem
tocar a rede. Se isso falhar, o problema é do ambiente e não da chave. O portão roda esse exemplo
a cada execução, então ele não enferruja.

## 1. Quais modelos a sua chave enxerga

Não adivinhe o nome do modelo. Pergunte à sua conta:

```powershell
curl.exe -s -H "Authorization: Bearer $env:GEMINI_API_KEY" https://generativelanguage.googleapis.com/v1beta/openai/models
```

A resposta lista os identificadores que a chave pode chamar. Escolha **um** modelo da camada
gratuita para o ensaio. O nome que sair daí é o nome que entra em `--models`, e é ele que o espaço
de busca passa a declarar: desde o T04e, os nomes de modelo de um release são os nomes do provedor,
guardados no manifesto.

## 2. A chave na variável de ambiente

A chave nunca entra na linha de comando, nem em arquivo do repositório. Ela fica numa variável, e
o gerador a lê a cada chamada:

```powershell
$env:GEMINI_API_KEY = "cole-a-chave-aqui"
```

## 3. O ensaio seco, que não gasta nada

```powershell
python -m mollm_bench.cli --dataset data/ensaio/itens-de-ensaio.json --release releases/ensaio --models MODELO --price "MODELO=0.0,0.0" --items 1 --seeds 1 --repetitions 1 --budget 0.05 --base-url https://generativelanguage.googleapis.com/v1beta/openai --api-key-env GEMINI_API_KEY --price-basis list --per-minute 5 --daily-quota 50
```

Troque `MODELO` pelo identificador do passo 1. Sem `--yes`, nada é chamado e nada é escrito: o
comando só imprime quantas configurações seriam medidas, a estimativa e o aviso de prazo sob a
cota diária.

São quatro configurações no piloto, uma avaliação cada, com até duas chamadas por passe do laço
do agente. Espere algo entre quatro e oito chamadas.

## 4. O ensaio de verdade

Acrescente `--yes` ao comando acima. Se o endpoint recusar o campo `seed`, acrescente também
`--no-seed`: a amostragem do provedor deixa de ser variável controlada e passa a ser ruído, que é
justamente o que a suíte sabe guardar (ADR 0009).

## 5. O que olhar depois

- `releases/ensaio/manifest.json`: `price_basis` deve dizer `list`, `models` deve trazer o nome
  real, `space_version` deve dizer `v1`.
- `releases/ensaio/records.jsonl`: uma linha por configuração, com as repetições guardadas, nunca
  a média.
- A saída do comando termina com o relatório de cenários. Com quatro configurações, é quase certo
  que algum cenário saia degenerado, com aviso. Isso é esperado e não é falha: um piloto não
  sustenta um estudo restrito.

## 5.1 Se o provedor recusar

Dois códigos param a coleta de propósito, em vez de virarem medida: 429 (cota) e 503 (modelo sob
demanda). Em ambos a suíte espera o tempo longo entre as tentativas e, se a recusa sobreviver a
todas elas, encerra dizendo `stopping: provider answered ...`. O que já foi escrito continua
escrito, e basta rodar o mesmo comando outra vez para retomar de onde parou. Se o 503 insistir,
tente mais tarde ou troque de modelo; não há nada a corrigir no comando. O porquê está na
[ADR 0017](adr/0017-recusa-do-provedor-nao-e-falha-do-modelo.md).

## 5.3 Se a chave for recusada

401 e 403 param a coleta na primeira chamada, sem nova tentativa e sem escrever nada: uma chave
errada continua errada um minuto depois, e tentar de novo só gastaria cota. A linha nomeia a
variável a corrigir, nunca a chave:

```
stopping: provider answered 401: the credential was refused; check GEMINI_API_KEY
```

Vale para chave trocada, revogada, restrita a outro projeto ou com a API não habilitada. Se a
chave mudou enquanto a coleta rodava, lembre que ela é lida do ambiente do processo: reinicie o
comando. O porquê está na
[ADR 0022](adr/0022-credencial-recusada-nao-e-falha-do-modelo.md).

## 5.2 Se a chamada demorar

O teto de espera de uma resposta é de 180 s, acima de tudo que o ensaio mediu, e `--timeout` o
ajusta. Um modelo que raciocina gasta quase todo o tempo antes do primeiro token: 95 s numa única
chamada foi o maior valor visto. Estourado o teto, a coleta para em vez de registrar falha do
modelo, pelo motivo da [ADR 0018](adr/0018-paciencia-do-cliente-nao-e-falha-do-modelo.md).

Cada resposta também tem limite de 1.024 tokens, que `--max-output-tokens` ajusta. A resposta cortada
por ele conta como falha do modelo. Se um modelo que raciocina em segredo falhar muito, suba o limite e
calibre de novo ([ADR 0032](adr/0032-limite-de-tokens-por-resposta.md)).

## 6. O que me contar

O que importa não é o número de acertos, e sim o que quebrou. Em particular: mensagem de erro
exata se houver, se `usage` veio na resposta, se `seed` foi aceito, e os quatro valores de `f1` a
`f4` da primeira linha de `records.jsonl`.

## Sobre os itens

`data/ensaio/itens-de-ensaio.json` **não é HotpotQA**. São quatro perguntas de duas etapas,
escritas à mão no mesmo formato, com respostas curtas e sem ambiguidade. Elas servem para provar a
cadeia, não para medir qualidade: nenhum número saído delas entra no artigo. Para uma coleta de
verdade, troque o arquivo pelo conjunto *distractor* de validação do HotpotQA, como diz
[`coleta.md`](coleta.md).

## Sobre o preço

Na camada gratuita nada é cobrado, e é por isso que `--price-basis list` existe: os preços vêm da
tabela publicada e o manifesto diz que vêm. Para o ensaio, `0.0,0.0` basta, porque o objetivo é a
cadeia. Para qualquer coleta que vire resultado, os preços da tabela do dia precisam entrar, ou o
objetivo `f2` deixa de significar alguma coisa.
