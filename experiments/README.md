# Experimentos

Cada pasta guarda um experimento **como ele rodou**: programa, instruções, perguntas já usadas e saídas
brutas, sem edição posterior.

| Experimento | Pergunta | Regra ou plano | Estado |
| --- | --- | --- | --- |
| [T01](T01) | A RTX 2060 roda a coleta com modelos abertos, e em quanto tempo? | [Instruções](T01/README_START_HERE.md) | concluído em 23/12/2026 |
| [T02](T02) | Pedir resposta curta reduz o erro, ou só encurta o texto? | [ADR 0029](../docs/adr/0029-resposta-curta-pedida-no-prompt.md) | concluído em 23/12/2026 |
| [T03](T03) | O `cot` volta a raciocinar quando o prompt pede o raciocínio antes? | [ADR 0030](../docs/adr/0030-cot-escreve-o-raciocinio-antes.md) | concluído em 24/12/2026 |
| [T04](T04) | Por que chamadas do `llama3.1:8b` passaram de 300 s na T03? | [ADR 0032](../docs/adr/0032-limite-de-tokens-por-resposta.md), escrita depois dos dados | concluído em 24/12/2026 |
| [T05](T05) | A redação do `cot` faz o modelo se repetir sem fim? | [ADR 0033](../docs/adr/0033-cot-e-a-repeticao-sem-fim.md) | concluído em 24/12/2026 |
| [T06](T06) | A coleta guarda todas as respostas, mesmo interrompida? | [ADR 0036](../docs/adr/0036-cada-tentativa-fica-no-release.md) | concluído em 24/12/2026 |
| [T07](T07) | A temperatura faz o erro variar entre repetições, e a partir de qual? | [ADR 0042](../docs/adr/0042-catalogo-e-ruido.md) | concluído em 25/12/2026 |
| [T08](T08) | Quanto custam, erram e demoram as 432 configurações da primeira tarefa? | [ADR 0042](../docs/adr/0042-catalogo-e-ruido.md) | concluído em 31/12/2026 |
| [T09](T09) | O FinQA e o MBPP servem para a coleta completa? | [ADR 0054](../docs/adr/0054-finqa-e-mbpp.md) | concluído em 02/01/2027; as duas aceitas |
| [T10](T10) | Quanto custam, erram e demoram as 432 configurações do FinQA e do MBPP? | [ADR 0054](../docs/adr/0054-finqa-e-mbpp.md) | preparado, **não rodou** |
| [piloto](piloto) | Recuperação e raciocínio mudam erro, custo e latência em dois modelos? | [Plano do piloto](../docs/piloto.md) | concluído em 02/01/2027 |

O [`manifest.json`](manifest.json) registra o commit exato de cada versão da suíte, o SHA-256 do
conjunto de dados e o de cada arquivo daqui. Como conferir e repetir está em
[docs/reproducibilidade.md](../docs/reproducibilidade.md).

## O que saber antes de usar os dados

- **T01, energia e velocidade:** a medição de energia incluiu o tempo de baixar os modelos e não vale. A
  velocidade do `qwen2.5:3b` no registro (11,9 tokens/s) também saiu errada.
- **T02, energia:** a execução parou em uma chamada que passou de 300 s e foi retomada. A energia por
  tentativa do `qwen2.5:3b` e do `llama3.1:8b` precisa ser lida em `T02_PARCIAL.json`. As tentativas
  desse arquivo já estão no resultado final: não some os dois.
- **T03, tempo esgotado:** 22 chamadas do `llama3.1:8b` passaram de 300 s, e 8 tentativas falharam. A T04
  aponta repetição sem fim como causa provável. O programa as conta como falha; na suíte, uma espera estourada para a coleta
  ([ADR 0017](../docs/adr/0017-recusa-do-provedor-nao-e-falha-do-modelo.md)). A energia por tentativa
  desse modelo inclui as esperas e não vale.
- **T04, contagem:** o tamanho é contado em pedaços recebidos, cerca de 1 token cada. O registro do
  servidor guarda só as últimas 400 linhas, e não a execução inteira.
- **F1 gravado, da T01 à T05:** até a suíte 0.6.1, a nota diferia da oficial do HotpotQA em respostas de
  sim ou não e em apóstrofos. Muda 12 tentativas em 240 na T01, 19 em 1.440 na T02, 14 em 1.800 na T03 e 1
  em 2.520 na T05. Os arquivos guardam a nota da época; os valores corrigidos estão na
  [evidência](../docs/evidence/T04t-f1-oficial.txt).
- **T06, onde estão as respostas:** em [`releases/local-01`](../releases/local-01) e
  [`releases/local-01-corte`](../releases/local-01-corte), e não na pasta `saida`. O teste é do processo: 10
  perguntas não servem para comparar modelos.
- **T07, onde estão as respostas:** em [`releases/local-02`](../releases/local-02). Os valores e as ressalvas estão na
  [evidência](../docs/evidence/T15b-ruido-medido.txt). O teste mede ruído, e não serve para comparar modelos. Rodou com
  o Ollama 0.40.26; as anteriores, com o 0.40.25.
- **T08, onde estão as respostas:** em [`releases/hotpotqa-01`](../releases/hotpotqa-01), comprimidas
  ([ADR 0051](../docs/adr/0051-a-coleta-completa-fica-comprimida.md)). Os valores estão na
  [evidência](../docs/evidence/T15c-coleta-completa.txt). Rodou em outra máquina, com uma RTX 3060: os tempos não se
  comparam com os da T01 à T07. O registro começa depois das primeiras tentativas, porque a coleta foi retomada.
- **T09, dois tempos:** as respostas do MBPP saem sem nota, e só a recebem no contêiner do GitHub Actions. Quem decide é
  [`scripts/pilot.py`](../scripts/pilot.py), escrito antes dos dados.
- **Piloto:** a última retomada, em 02/01/2027, usou o programa publicado com duas mudanças: o valor já gasto e o prazo.
- **Caminhos:** os programas e as instruções citam as pastas dos computadores em que rodaram. Os
  programas aceitam `--results` e `--work`; o do piloto precisa de ajuste no início do arquivo.

As respostas de referência vêm do [HotpotQA](https://hotpotqa.github.io/), sob CC BY-SA 4.0.
