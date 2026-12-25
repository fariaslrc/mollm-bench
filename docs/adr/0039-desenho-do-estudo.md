# ADR 0039: o desenho do estudo, fixado antes dos dados

- **Data:** 24/12/2026
- **Status:** aceita pelo autor em 24/12/2026, antes de qualquer comparação entre algoritmos. Escrita no
  [protocolo](../protocolo.md). As sementes próprias entraram na suíte 0.12.0, e a análise por tarefa e cenário
  está na [ADR 0043](0043-analise-por-tarefa-e-cenario.md). Os dez métodos rodam desde a
  [ADR 0046](0046-metodos-das-bibliotecas.md).

## Contexto

O protocolo tinha três perguntas, catorze métodos e nenhuma métrica principal. A infraestrutura está pronta
para rodar, então é a última hora de escolher sem conhecer os resultados. Quatro fatos pesam na escolha:

1. O pós-teste de Nemenyi usa uma tabela publicada que vai até dez métodos
   ([ADR 0020](0020-analise-estatistica.md)).
2. Em temperatura 0, os modelos locais quase não variam: o erro mudou em 1 de 12 configurações
   ([ADR 0036](0036-cada-tentativa-fica-no-release.md)).
3. Cenários com a mesma semente recebem os mesmos sorteios. Na
   [conferência](../evidence/T14-desenho.txt), tratá-los como blocos separados contaria a mesma evidência até
   três vezes.
4. A transferência entre tarefas não tem código, nem dados, nem protocolo.

## Decisão

1. **A pergunta central é a RQ2:** quanto cada método promete além do que entrega, por causa do ruído. A RQ1,
   qual método entrega a melhor frente, vem em apoio.
2. **A RQ3 sai deste artigo** e fica para outro. Os números das perguntas não mudam, para que os documentos
   antigos continuem legíveis.
3. **São dez métodos, no máximo:** busca aleatória, grade reduzida, NSGA-II, NSGA-III, SMS-EMOA, ParEGO,
   qNEHVI, IM-C-MOEA/D, o proposto e o proposto sem reavaliação.
4. **Um método só entra depois de completar uma execução real** com a biblioteca, as restrições e o orçamento
   do estudo. Troca ou retirada é registrada antes da comparação, com o motivo.
5. **A métrica principal é o hipervolume entregue, com 200 avaliações.** O erro de crença responde à RQ2 e é
   descrito com a sua dispersão, sem ranking, porque o sinal dele não tem ordem
   ([ADR 0010](0010-metricas-do-estudo.md)). O resto é secundário e não sustenta conclusão sozinho.
6. **O teste é feito em cada tarefa e em cada cenário**, com as 31 sementes como blocos. São nove testes
   principais, corrigidos pelo método de Holm a 5%. Nemenyi só é lido onde o teste corrigido rejeita.
7. **A conclusão de cada teste vale para a tabela medida.** Sementes repetem o sorteio, não a coleta. Entre
   tarefas, o artigo descreve se o resultado se repete, sem um teste que junte as três.
8. **A coleta usa temperatura maior que zero, e cada repetição usa sementes próprias.** Um teste curto, com
   regra escrita antes, mede se isso produz ruído no erro e em que temperatura.
9. **Os modelos locais são a base, e o Gemini é uma verificação externa.** Os dois não se misturam na mesma
   tabela.

## Consequências

- **Saem quatro métodos.** O qNEHVI, feito para observações com ruído, substitui o qEHVI. O IM-C-MOEA/D
  representa a família do IM-MOEA/D. MOEA/D, SO-SA-NSDE e MOEA/D-UR saem pelo limite de dez, com a conta
  fechada pela entrada do qNEHVI. O artigo cita os que saíram e diz por quê.
- Sem o SO-SA-NSDE, a RQ1 deixa de falar em "assistidos por modelo substituto".
- Não existe implementação do IM-C-MOEA/D em Python. A exceção é um porte conferido contra o código
  original, registrado na [ADR 0041](0041-porte-do-im-c-moead.md).
- As ablações 1, 2 e 4 do protocolo ficam fora dos dez e se comparam só com o método proposto.
- O erro de crença diz quanto o método se enganou, e não quanto desempenho o ruído custou. Medir esse custo
  pediria uma execução sem ruído, com as médias.

**Pendências que travam a coleta completa:**

- ~~O custo do modelo local.~~ Resolvida na [ADR 0040](0040-custo-do-modelo-local.md). A
  estimativa é que o `low_budget` passe a excluir alguém com o catálogo ampliado.
- ~~O catálogo de configurações e as sementes de cada repetição.~~ Resolvidas na
  [ADR 0042](0042-catalogo-e-ruido.md). Faltam o teste de ruído e o número de repetições.
- As duas tarefas que faltam.

## Alternativas consideradas

1. **Manter os catorze métodos.** Rejeitada: exigiria outra tabela de valores críticos e tornaria mais larga a
   diferença mínima que o teste enxerga.
2. **Juntar tarefas e cenários em um teste só.** Rejeitada: os blocos não são independentes.
3. **Usar o erro de crença como métrica principal.** Rejeitada: um método que promete pouco e entrega pouco
   teria erro perto de zero.
4. **Só o Gemini.** Rejeitada: a cota gratuita não comporta a coleta, e modelos locais podem ser medidos de
   novo por qualquer pessoa.

## Sustentado por

- `docs/protocolo.md`
- `docs/evidence/T14-desenho.txt`
- `docs/evidence/T04v-coleta-local.txt`
