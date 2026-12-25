# ADR 0047: o que a reavaliação custa e o que ela rende

- **Data:** 25/12/2026
- **Status:** aceita pelo autor em 25/12/2026: a regra fica, e a hipótese sobre ela foi para o protocolo antes dos dados
  (D-1, abaixo). A medição seguiu a regra gravada antes, no commit `fc1250e`. O relatório
  calcula o critério desde a [ADR 0049](0049-o-veredito-da-reavaliacao.md). Nada mudou em `src/mollm_bench/proposed.py`. NÃO MEDIDO em dados reais.

## Contexto

A reavaliação do líder é a regra que distingue o método proposto ([ADR 0015](0015-metodo-proposto.md)). Duas medições em
tabelas inventadas não a favoreceram: sem ela, o método entregou mais em 41 de 60 execuções
([ADR 0044](0044-metodo-proposto-orcamento-e-escala.md)), e o quadro se repetiu na
[ADR 0046](0046-metodos-das-bibliotecas.md).

Só que aquelas tabelas não tinham ruído na latência: as repetições de uma configuração eram idênticas em custo e em
tempo. Na tabela real da T06, com temperatura zero, a latência variou nas 12 configurações: 6% da média na mediana, 37%
na maior. São só duas repetições por configuração. O teste tirava da reavaliação parte do que ela poderia corrigir.

## A pergunta e como medi-la

O que falta para a frente verdadeira se divide em duas parcelas exatas: o que a execução **nunca leu** e o que ela
**leu e julgou mal**. A reavaliação só reduz a segunda, e paga com a primeira, porque relê cerca de 20 pontos.

- **Tabelas:** 20, com sementes 201 a 220, que ninguém tinha visto; dois limites de latência e cinco sementes.
- **Ruído:** quatro níveis. O de antes; latência com 6%; latência com 35%; e latência com 35% com o triplo do ruído no
  erro e na instabilidade.
- **Comparações:** o método e a versão sem a regra, ambos com 200 avaliações; a versão sem a regra com 180, que mostra o
  preço das linhas perdidas; o método com 220, que mostra o ganho sem o preço; e uma variante de diagnóstico, que deixa
  as 20 releituras para o fim e as gasta no que está prestes a anunciar.

## A regra, escrita antes de medir

- **Intervalo:** a diferença é pareada por tabela, limite e semente, com intervalo de 95% por reamostragem de tabelas
  inteiras. Se ele inclui zero, a pergunta fica sem resposta naquele nível.
- **A reavaliação compensa** em um nível de ruído se a diferença na entrega, contra a versão sem ela, fica toda acima de
  zero. **Não compensa** se fica toda abaixo.
- **A causa** é lida em duas diferenças: o custo de 20 linhas a menos e o ganho de 20 releituras. Se o ganho não se
  distingue de zero, as releituras não servem. Se é positivo e menor que o custo, servem, mas saem caras.
- **O momento** é parte da causa se a variante do fim entrega mais do que o método como está.
- **O otimismo é relatado à parte.** Se a regra o reduz mesmo sem entregar mais, isso importa para a RQ2, mas não muda a
  resposta acima: a métrica principal é a entrega.
- **Nada muda no método por causa destes números.** O resultado é publicado seja qual for, e as opções voltam para o
  autor. A variante do fim é diagnóstico, e não proposta: adotá-la exigiria outra regra e outras tabelas.

## O que foi medido

São 200 execuções por linha ([evidência](../evidence/T17e-reavaliacao.txt)). A entrega é a fração da frente verdadeira, e
o otimismo é o quanto o método promete além do que entrega.

| Ruído | Entrega: com a regra | sem a regra | Diferença, com intervalo de 95% | Otimismo: com | sem |
| --- | --- | --- | --- | --- | --- |
| como antes | 0,9846 | 0,9887 | -0,0041 (-0,0066 a -0,0018) | 0,0014 | 0,0015 |
| latência 6% | 0,9842 | 0,9888 | -0,0045 (-0,0066 a -0,0027) | 0,0039 | 0,0054 |
| latência 35% | 0,9784 | 0,9821 | -0,0037 (-0,0061 a -0,0012) | 0,0455 | 0,0574 |
| latência 35%, erro x3 | 0,9771 | 0,9777 | -0,0006 (-0,0038 a +0,0026) | 0,0589 | 0,0820 |

- **Na entrega, a reavaliação não compensa** em três níveis. No mais ruidoso, a pergunta fica sem resposta.
- **A causa é o que não se lê.** Vinte linhas a menos custam cerca de 0,004 em qualquer nível. A releitura tem pouco a
  corrigir: julgar mal um ponto já lido custa no máximo 0,008, e ela recupera só uma parte.
- **O momento não explica.** Deixar as releituras para o fim não entrega mais em nenhum nível.
- **O otimismo cai de 21% a 29%** quando a latência varia. É o que a RQ2 pergunta.

A regra, então, não compra uma frente melhor. Ela compra uma promessa mais honesta, por cerca de 0,4% da frente.

## Decisão

**D-1: o que fazer com a reavaliação. O autor escolheu a opção A.** A hipótese e o critério que pode derrubá-la estão no
[protocolo](../protocolo.md), seções 1 e 6.

| Opção | O que muda | Custo |
| --- | --- | --- |
| **A. Manter, e escrever no protocolo a hipótese de que ela reduz o otimismo sem aumentar a entrega** (escolhida) | só o texto, antes dos dados | o método proposto pode ficar atrás da própria ablação na métrica principal |
| B. Tirar a regra do método principal | o método perde o que o distingue na RQ2 | nova versão, novo nome e outra contribuição a defender |
| C. Reler só quando o ruído observado justificar | um método novo | outra regra escrita antes e outras tabelas; nada garante ganho |

A opção A usa os dez métodos que já estão no desenho e deixa a coleta completa confirmar ou desmentir.

O protocolo dizia que um elemento não se justifica se a versão sem ele vence. Para a reavaliação, esse juízo passa a ser
feito no erro de crença. É uma exceção a favor de uma parte do método proposto, e por isso o artigo precisa declará-la,
com a data e com as tabelas inventadas que a motivaram.

## Limitações

- **31 sementes podem não resolver cada tabela.** Em dez tabelas inventadas, o critério do protocolo apoiou a hipótese em
  2 com a latência em 6%, e em 5 com 35%. Uma tabela sem resposta não conta contra nem a favor. O método e a sua
  ablação rodam em cerca de um segundo, e dar mais sementes só a esse par custaria pouco. Se for feito, tem de ser
  decidido antes dos dados.
- O ruído é inventado. A T06, que serviu de guia, tem 12 configurações, 2 repetições e temperatura zero. O ruído do erro
  em outras temperaturas depende do T07.
- Se os outros métodos também prometem demais nesses níveis de ruído, não foi medido aqui.

## Sustentado por

- `src/mollm_bench/proposed.py`
- `docs/protocolo.md`
- `docs/evidence/T17e-reavaliacao.py`
- `docs/evidence/T17e-reavaliacao.txt`
