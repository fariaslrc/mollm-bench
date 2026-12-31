# ADR 0024: o artigo mora neste repositório e é produzido pelo Papernization

- **Data:** 22/12/2026
- **Status:** aceita, parcialmente implementada. Existem o briefing, o corpus e a triagem em
  `paper/`; a extração e a redação ainda não foram feitas. O item 5 foi revisto em 23/12/2026.

## Contexto

O T12 pede preprint, DOI no Zenodo e submissão. Duas perguntas precisam de resposta antes de
qualquer linha de LaTeX: onde o artigo mora, e quem o reprova.

O [Papernization](https://github.com/fariaslrc/paper) existe e foi construído exatamente para a
segunda pergunta. Ele tem dez estágios, nove implementados, e um portão que confere quatro coisas
que um artigo escrito com apoio de modelo erra com frequência: chave de citação sem entrada,
entrada sem DOI, DOI que não resolve, e frase que afirma sem âncora para o registro de evidência
que a sustenta. O portão recusa compilar o que não conseguiu conferir, e não apenas o que
conseguiu reprovar.

Escrever o artigo em LaTeX solto aqui jogaria isso fora. Escrevê-lo dentro do repositório do
Papernization confundiria a ferramenta com a saída dela: aquele repositório guarda o pipeline e um
artigo de exemplo, e um artigo de verdade morando lá seria produto dentro da fábrica.

## Decisão

1. **O artigo é um diretório deste repositório, `paper/`.** Ele afirma coisas sobre esta suíte e
   tira os seus números deste código. Num repositório à parte, os dois andariam separados, e um
   release traria o artigo descrevendo uma versão que já mudou.
2. **O Papernization é ferramenta apontada para esse diretório, nunca dependência deste pacote.**
   `dependencies = []` continua verdade: nada em `src/mollm_bench` o importa, e o portão daqui não
   o executa. Os estágios rodam com o `PYTHONPATH` apontando para o outro checkout.
3. **O portão do artigo é o `check_paper` do Papernization, e não o `scripts/gate.sh` daqui.**
   Isso está dito em vez de subentendido: o portão deste repositório não confere uma única frase do
   artigo, e quem ler o verde dele não deve concluir nada sobre o texto.
4. **A busca de literatura fica gravada, não só o resultado dela.** `corpus.jsonl` e
   `corpus-descartados.jsonl` entram no histórico, o segundo com o motivo de cada descarte. Uma
   revisão cuja busca ninguém pode refazer não é revisão.
5. **A triagem é do autor e é um arquivo no diff**, como fixa a ADR-0012 do Papernization.
   *Revisto em 23/12/2026.* A redação original dizia que este repositório "não automatiza, não sugere
   e não preenche decisão de inclusão". Não foi o que aconteceu, e a seção abaixo diz o que foi.
6. **O título de trabalho está em português**, como todo documento daqui. O título submetido, em
   inglês, é decisão de quando houver resultado medido para nomear.

## Como a triagem foi feita

Dois modelos de linguagem avaliaram os 323 trabalhos, e o autor decidiu onde eles discordaram. O
resultado são **100 incluídos e 223 excluídos**.

1. **Primeira avaliação (Claude).** Recomendou incluir 106 e excluir 217, com motivo e confiança. O
   autor aceitou o conjunto em bloco.
2. **Segunda avaliação (Codex), independente.** Recebeu a lista em outra ordem, com os critérios e os
   resumos, sem as recomendações nem as decisões. Recomendou incluir 182 e excluir 141. A instrução
   proibia consultar este repositório, onde a primeira avaliação já era pública; nada impedia o acesso
   tecnicamente.
3. **Desempate (autor).** Os dois concordaram em 229 trabalhos: 97 inclusões e 132 exclusões. Das 94
   divergências, o autor incluiu 3 e excluiu 91. Uma das inclusões, o trabalho sobre roteamento entre
   modelos em nuvem híbrida, foi uma revisão: ele a tinha excluído e mudou a decisão depois que o
   primeiro avaliador apontou que ela trata de acurácia, latência e uso de API.

| Concordância | Valor |
|---|---|
| Observada | 229 de 323 (0,71) |
| Kappa de Cohen | 0,44 |

**O que limita esta triagem, e que o artigo precisa declarar:**

- **Os dois avaliadores são modelos**, e a concordância entre eles não mede acerto. As 229 decisões em
  que eles concordaram não foram revistas uma a uma pelo autor.
- **O kappa mistura discordância de julgamento com critério mal alinhado.** Os critérios foram escritos
  pelo primeiro avaliador e saíram mais abertos do que os que ele havia aplicado. Isso pesa nas 85
  divergências em que só o segundo incluiu, a maioria variantes de otimização com avaliação cara.
- **O desempate foi restritivo.** Há métodos com substitutos e otimização bayesiana entre os incluídos
  e entre os excluídos. O corpus não serve para afirmar cobertura completa dessas famílias.
- **O autor viu, junto de cada divergência, uma sugestão do primeiro avaliador**, feita depois de
  conhecer as duas opiniões. Das 58 sugestões de incluir, ele
  recusou 57 no primeiro desempate e reviu uma delas em seguida.
- **A leitura foi de título e resumo, nunca do texto completo.** Em 80 trabalhos a primeira avaliação
  não tinha resumo; na segunda, esse número foi 74.

As avaliações, as instruções dadas ao segundo avaliador e cada desempate estão em `docs/evidence/`.
Mudar uma decisão é editar `paper/triagem.jsonl` e rodar o estágio `triage` de novo.

## A busca complementar na Web of Science

A primeira busca trouxe uma página por consulta. Em 28/12/2026, sete consultas na Web of Science trouxeram
1.285 registros, dos quais 1.185 eram novos. O processo foi o mesmo: dois modelos recomendaram e o autor
decidiu. O resultado são **289 incluídos e 896 excluídos**, que se somam aos 100 da primeira triagem.

| Recomendação | Segundo inclui | Segundo exclui |
|---|---|---|
| Primeiro inclui | 283 | 16 |
| Primeiro exclui | 187 | 699 |

| Concordância na Web of Science | Valor |
|---|---|
| Observada | 982 de 1185 (0,83) |
| Kappa de Cohen, segunda busca | 0,62 |

O autor decidiu as 203 divergências uma a uma: incluiu 6 e excluiu 197. Os 982 acordos ele aprovou em
lote, em 31/12/2026, sem rever um a um.

**O que limita esta segunda triagem:**

- **O segundo avaliador não era de todo cego.** Em 29/12, o mesmo sistema (Codex) comentou 253 dos 1.185
  trabalhos vendo as recomendações do primeiro. A avaliação usada aqui foi pedida depois, com instrução de
  não consultar a primeira. Nada impedia o acesso tecnicamente.
- **O kappa das duas triagens não se compara.** Nesta, as instruções já traziam a regra do autor sobre
  variantes incrementais, que na primeira só apareceu no desempate.
- **O desempate voltou a ser restritivo.** Das 16 inclusões recomendadas só pelo primeiro avaliador, o autor
  não manteve nenhuma; das 187 recomendadas só pelo segundo, manteve 6.
- **Um dos incluídos é do próprio autor** (10.1016/j.swevo.2024.101703). O primeiro avaliador o tinha
  excluído como variante incremental, e o segundo o incluiu com dúvida.
- **A leitura foi de título e resumo.** Incluir aqui quer dizer candidato a citação, não trabalho citado.

As decisões ficam em um arquivo próprio, e não em `paper/triagem.jsonl`, porque o Papernization identifica
cada trabalho pelo DOI e 140 destes não têm um.

## Consequências

- O CI deste repositório não compila nem confere o artigo. Conferir exige os dois checkouts lado a
  lado, e o comando está no README.
- A versão do Papernization muda o que o portão do artigo cobra. O `paper/state.json` grava a
  versão de cada estágio que rodou; o corpus atual saiu do commit `76181e4`.
- O corpus está incompleto por construção: o estágio 1 traz uma página por consulta, e disse isso
  saindo 2. São 323 trabalhos de um universo que as próprias consultas estimam em dezenas de
  milhares. Ampliar a busca é decisão de método, não de código.
- Nada disto é verificado por teste neste repositório, e por isso não aparece no portão daqui. A
  evidência é a saída dos estágios, guardada em `docs/evidence/`.

## Alternativas consideradas

1. **O artigo dentro do repositório do Papernization.** Rejeitada: produto dentro da ferramenta, e
   o artigo deixaria de viajar com o código que ele descreve.
2. **Repositório próprio para o artigo.** Rejeitada: três repositórios para um trabalho, e a
   garantia de que artigo e suíte divergem na primeira semana corrida.
3. **LaTeX escrito à mão aqui.** Rejeitada: joga fora a âncora de evidência e a verificação de
   citação, que são a razão de o Papernization existir.

## Sustentado por

- `paper/brief.toml`
- `paper/corpus.jsonl`
- `paper/corpus-descartados.jsonl`
- `paper/triagem.jsonl`
- `docs/evidence/T12-brief-em-branco-reprova.txt`
- `docs/evidence/T12-brief-passa.txt`
- `docs/evidence/T12-discover.txt`
- `docs/evidence/T12-triagem-pendente.txt`
- `docs/evidence/T12-triagem-recomendacao.jsonl`
- `docs/evidence/T12-triagem-codex-instrucoes.md`
- `docs/evidence/T12-triagem-codex.jsonl`
- `docs/evidence/T12-triagem-divergencias.jsonl`
- `docs/evidence/T12-triagem-fechada.txt`
- `docs/evidence/T12d-busca-wos.md`
- `docs/evidence/T12d-triagem-wos.jsonl`
