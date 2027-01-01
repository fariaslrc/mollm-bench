# ADR 0012: execução do estudo, oráculo e baselines

- **Data:** 20/12/2026
- **Status:** aceita para a camada de execução e os baselines sem dependência. Implementada em
  `src/mollm_bench/study.py`. Os adaptadores de bibliotecas de terceiros ficam para o T06b. Desde a
  [ADR 0045](0045-uma-regra-para-pontos-ja-lidos.md), o oráculo também diz quais configurações foram menos
  lidas, e a busca aleatória sorteia sem reposição.

## Contexto

O estudo compara doze métodos em três cenários, trinta e uma sementes cada. Para que o resultado
seja defensável, a camada que executa precisa decidir quatro coisas que nenhum algoritmo deveria
decidir por conta própria: o que ele enxerga, quanto pode gastar, o que significa "a frente que
ele encontrou" e o que é reprodutível entre duas execuções.

Há ainda uma restrição do repositório: o pacote não tem dependência de execução, e o portão roda
offline. Trazer `pymoo` ou `botorch` para dentro do pacote quebraria as duas coisas.

## Decisão

1. **O algoritmo só enxerga um oráculo.** `Oracle` conta, recusa além do orçamento, sorteia
   repetições e **não tem caminho até a média de referência**. A ausência é o projeto: um
   algoritmo que pudesse ler a verdade responderia a RQ2 assumindo a conclusão.

2. **O orçamento é imposto, não confiado.** Uma avaliação a mais levanta `BudgetSpent`. Um
   algoritmo que gastasse a mais seria comparado aos outros sob orçamento diferente, e nenhuma
   tabela mostraria isso. Uma avaliação recusada por configuração não medida não custa orçamento:
   o algoritmo não paga por uma pergunta que a suíte não soube responder.

3. **A busca acontece sobre o conjunto medido**, exposto como `candidates`. A suíte não interpola
   (ADR 0003), então amostrar o espaço declarado livremente gastaria orçamento em pontos que não
   existem. É a mesma escolha do NAS-Bench-101, e é uma limitação que o artigo precisa declarar:
   o estudo compara métodos sobre uma amostra planejada, não sobre o espaço contínuo.

4. **A crença sobre uma configuração é a média dos sorteios que o próprio algoritmo viu**, não o
   último e não o melhor. Um método que gasta orçamento reavaliando um ponto o conhece melhor, e a
   crença precisa refletir isso, ou busca consciente de ruído ficaria invisível na medição.

5. **Duas frentes, as mesmas configurações.** A frente *acreditada* sai das crenças; a frente
   *verdadeira* sai da média de referência das mesmas configurações. O executor não reotimiza nada
   na segunda leitura: ele mantém as decisões do algoritmo e só troca a régua. A diferença entre os
   hipervolumes é o erro de crença da ADR 0010. *(Precisada pela
   [ADR 0037](0037-vale-a-frente-anunciada.md): só as configurações da frente anunciada são relidas.)*

6. **A frente é viável.** Num estudo restrito, um ponto inviável não é resultado. Pontos
   acreditados que violam o cenário são contados à parte, em `infeasible_believed`, porque
   acreditar em muito ponto inviável é um comportamento do método, não um detalhe.

7. **Dois fluxos aleatórios, uma semente.** O ruído vem de `Random(seed)`; o algoritmo amostra de
   `Random(seed + ALGORITHM_STREAM_OFFSET)`. Assim o sorteio que um algoritmo recebe depende da
   ordem das suas avaliações e não de quem perguntou: dois métodos na mesma semente encontram o
   mesmo ruído. São números aleatórios comuns, que é o que torna legítima a comparação pareada
   entre eles. Sem isso, metade da diferença entre dois métodos numa semente seria sorte.
   *(Corrigida pela [ADR 0052](0052-todos-partem-do-mesmo-lugar.md): dois métodos não leem na mesma ordem. O sorteio
   passa a depender da semente, da configuração e do número da leitura.)*

8. **O resultado é um registro, não um objeto vivo.** `RunResult` carrega algoritmo, versão,
   cenário, semente, orçamento, as duas frentes e o histórico completo, e vai para JSON Lines. O
   erro de crença é recalculável depois, com qualquer ponto de referência, porque as duas frentes
   estão guardadas.

9. **Baselines de terceiros entram como adaptadores**, atrás de um extra opcional, satisfazendo o
   mesmo protocolo `Algorithm`, com a versão da biblioteca registrada no resultado. O pacote
   embarca apenas os dois baselines que não exigem dependência: busca aleatória e grade reduzida.
   Reimplementar baseline é fonte conhecida de viés a favor do método proposto.

## Consequências

- O estudo é reprodutível por semente, do primeiro sorteio ao arquivo de resultados, sem rede.
- Comparações pareadas entre métodos na mesma semente são legítimas, o que fortalece o teste de
  Friedman do protocolo.
- Um algoritmo que precise de representação contínua terá de trabalhar sobre o conjunto medido. É
  limitação real e declarada; mitigá-la exigiria coleta muito maior.
- `RunResult` guarda o histórico inteiro. Trinta e uma sementes vezes doze métodos vezes três
  cenários a duzentas avaliações dá algo na casa de duzentos e trinta mil observações, o que é
  grande para JSON Lines mas ainda legível e versionável.

## Alternativas consideradas

1. **Dar ao algoritmo o problema inteiro.** Rejeitada: a média de referência ficaria a uma chamada
   de distância, e nada impediria um método de usá-la sem querer.
2. **Confiar que o algoritmo respeita o orçamento.** Rejeitada: o excesso é invisível no resultado.
3. **Crença igual ao último sorteio.** Rejeitada: apaga o valor de reavaliar, que é exatamente o
   que o método proposto quer explorar.
4. **Uma só sequência aleatória para ruído e algoritmo.** Rejeitada: mudar a amostragem de um
   método mudaria o ruído que ele vê, e duas execuções deixariam de ser comparáveis.
5. **Reotimizar a frente contra a verdade de referência.** Rejeitada: mediria o que o algoritmo
   poderia ter encontrado se soubesse a verdade, que não é pergunta nenhuma.

## Sustentado por

- `src/mollm_bench/study.py`
- `src/mollm_bench/problem.py`
- `tests/test_study.py`
- `docs/protocolo.md`
