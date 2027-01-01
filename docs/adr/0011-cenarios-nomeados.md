# ADR 0011: limiares dos cenários e verificação automática

- **Data:** 20/12/2026
- **Status:** aceita. Implementada em `src/mollm_bench/scenarios.py` e `src/mollm_bench/cli.py`.

## Contexto

A ADR 0002 decidiu que os limites de serviço entram como restrições duras agrupadas em cenários
nomeados, e deixou os números para o T05. Fixá-los exige enfrentar duas coisas.

A primeira é honestidade temporal. Um limiar escolhido depois de ver os resultados não é uma
restrição, é uma conclusão disfarçada. Os números precisam ser publicados antes da coleta da suíte
1.0, com a justificativa que os sustenta, e não serão os que fazem o método proposto parecer bom.

A segunda é mais silenciosa. Uma restrição que nenhuma configuração viola aparece como restrição
no texto do artigo e não faz nada nos dados: o estudo diz ser restrito e é irrestrito. Uma
restrição que todas violam deixa o estudo sem nada para buscar. Nenhum dos dois casos aparece numa
tabela de hipervolumes, e os dois invalidam a RQ que fala de restrições.

## Decisão

1. **Três cenários publicados, versionados em `SCENARIOS_V1`:**

   | Cenário | `g1` latência p95 | `g2` taxa de falha | `g3` custo por mil |
   | --- | --- | --- | --- |
   | `realtime` | ≤ 2,0 s | ≤ 2% | sem limite |
   | `batch` | ≤ 30,0 s | ≤ 5% | sem limite |
   | `low_budget` | ≤ 30,0 s | ≤ 5% | ≤ US$ 1,00 |

   Os limiares de latência vêm de uso, não de medição: dois segundos é o teto usual de uma resposta
   dentro de uma interação, trinta segundos é o de um trabalho assíncrono. Os de falha vêm de
   confiabilidade de serviço. O de custo é uma ordem de grandeza redonda, declarada antes da
   coleta para que não seja ajustada depois. **Nenhum deles foi medido:** são contratos, não
   observações, e mudá-los é mudar a versão.

2. **Todo cenário limita a taxa de falha.** Um pipeline que não responde é barato, rápido e
   estável. Sem `g2`, os três primeiros objetivos premiariam o silêncio.

3. **A viabilidade é lida na média de referência**, não numa repetição sorteada. O cenário é
   propriedade da configuração; o sorteio é ruído. Uma configuração cujas repetições discordam é
   contada à parte como **limítrofe**: sob ruído ela fica na fronteira, e um algoritmo a verá dos
   dois lados.

4. **A verificação reporta, o chamador recusa.** `check_scenario` devolve o que o cenário fez ao
   conjunto, incluindo quais limites de fato excluíram alguém. `raise_if_degenerate` existe para
   quem precisa recusar. Uma coleta em andamento pode ser degenerada com toda a legitimidade; um
   release publicado, não.

5. **O relatório é automático ao fim da coleta**, com um aviso por cenário degenerado, e não
   interrompe nada. O momento barato de descobrir que o cenário não restringe é ali, não no
   momento de escrever a análise.

6. **Nome desconhecido é erro**, nunca um cenário irrestrito por omissão. Um erro de digitação
   transformaria um estudo restrito em irrestrito sem deixar marca nas tabelas.

7. **O registro é imutável em tempo de execução.** Um cenário alterado entre duas execuções do
   mesmo estudo tornaria as duas incomparáveis sem nenhum sinal.

## Consequências

- O piloto de quatro configurações quase certamente será degenerado em algum cenário. Isso é
  esperado e aparece como aviso; a suíte 1.0 é que precisa de cenários vivos.
- Os limiares em segundos e dólares amarram a suíte à escala da tarefa escolhida. Uma tarefa nova
  com outra escala de latência exigirá discutir se os cenários valem para ela, e essa discussão
  tem de ser explícita.
- A contagem de limítrofes é um resultado próprio: ela mede quanto da fronteira de viabilidade é
  decidida pelo ruído, e não tem equivalente numa avaliação ao vivo.

## Emenda de 31/12/2026: o `batch` na primeira tarefa

Na coleta completa, as 432 configurações cumprem os limites do `batch`, que não exclui ninguém. O autor decidiu mantê-lo,
com os mesmos limites, e declarar a comparação sem restrição ativa nesta tarefa ([ADR 0052](0052-todos-partem-do-mesmo-lugar.md)). Os outros dois
excluem parte do catálogo: sobram 259 configurações no `realtime` e 395 no `low_budget`.

## Alternativas consideradas

1. **Limiares derivados dos quantis da coleta** (por exemplo, o percentil 25 da latência medida).
   Rejeitada: garante um cenário sempre vivo ao preço de fabricá-lo a partir dos próprios dados,
   e impede comparação entre artigos, que é a razão de nomear cenários.
2. **Viabilidade decidida por repetição sorteada.** Rejeitada: a mesma configuração mudaria de lado
   entre duas avaliações e a taxa de viabilidade deixaria de ser propriedade do release. O ruído
   continua visível, como contagem de limítrofes.
3. **Recusar um release degenerado na coleta.** Rejeitada: descartaria uma coleta cara e correta
   por uma propriedade do conjunto, que pode ser resolvida coletando mais.
4. **Restrições suaves, com penalidade.** Rejeitada na ADR 0002 e mantida aqui: a penalidade é mais
   um peso arbitrário, exatamente o que o estudo quer evitar.

## Sustentado por

- `src/mollm_bench/scenarios.py`
- `src/mollm_bench/cli.py`
- `src/mollm_bench/release.py`
- `tests/test_scenarios.py`
- `tests/test_cli.py`
- `tests/test_release.py`
- `docs/problema.md`
