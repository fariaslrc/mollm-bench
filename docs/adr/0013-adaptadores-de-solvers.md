# ADR 0013: adaptadores de solvers de terceiros

- **Data:** 21/12/2026
- **Status:** aceita. Implementada em `src/mollm_bench/external.py`. A lista de métodos do
  contexto foi substituída pela da [ADR 0039](0039-desenho-do-estudo.md). A única exceção à regra de não
  reimplementar está na [ADR 0041](0041-porte-do-im-c-moead.md). A decisão 3 foi completada pela
  [ADR 0046](0046-metodos-das-bibliotecas.md): o solver de mentira não bastava.

## Contexto

O protocolo compara o método proposto com NSGA-II, NSGA-III, MOEA/D, SMS-EMOA, ParEGO e qEHVI,
entre outros. Reimplementar qualquer um deles é fonte conhecida de viés a favor do método
proposto: a versão publicada da biblioteca é a única comparação que um revisor aceita sem
discussão.

Isso colide com duas regras do repositório: o pacote não tem dependência de execução e o portão
roda offline. Instalar `pymoo` ou `botorch` para que o portão passe transformaria toda a suíte num
projeto com dependências pesadas, e o `CONTRIBUTING.md` promete o contrário.

Há ainda um descompasso de representação. Os solvers trabalham sobre vetores contínuos; o espaço
desta suíte é misto, com parâmetros que deixam de agir, e a suíte não interpola (ADR 0003): um
vetor proposto não é um ponto medido.

## Decisão

1. **O import acontece quando o solver é pedido**, não quando o pacote é importado. `require`
   levanta `MissingSolver` dizendo qual extra instala a biblioteca. O pacote continua importável
   sem nada instalado, e o portão continua offline.

2. **A biblioteca entra por um extra opcional**, `solvers`, declarado no `pyproject.toml` e nunca
   instalado no portão.

3. **O contrato é testado com um solver de mentira**, no formato `ask` e `tell` que o pymoo já
   fala. O que a suíte garante é o adaptador, não a biblioteca; testar a biblioteca seria testar o
   trabalho de outra pessoa, e exigiria instalá-la.

4. **A versão da biblioteca vai para o resultado**, no campo `version` de cada execução. Qual
   versão produziu um baseline é parte do resultado, não da prosa do artigo.

5. **Um ponto é codificado no cubo unitário**, na ordem dos parâmetros do espaço, a partir da
   forma canônica. Categóricos e ordinais viram índice sobre o tamanho do domínio; contínuos,
   posição no intervalo. Duas configurações que diferem só onde nada age codificam igual, como já
   compartilham a chave.

6. **Parâmetro inativo ocupa uma coordenada fixa**, zero. Ele divide a coordenada com o menor
   valor ativo, o que distorce um pouco a distância. Manter a largura fixa importa mais: um solver
   não recebe vetores de comprimento variável, e nada é decodificado a partir de um vetor, então a
   colisão custa geometria e nunca identidade.

7. **O vetor proposto é ancorado no ponto medido mais próximo**, por distância euclidiana no cubo,
   com empate resolvido pela ordem do catálogo. Coordenada fora do cubo volta para a borda:
   solvers extrapolam seus limites e isso não é motivo para perder uma avaliação.

8. **O orçamento é do oráculo, não do solver.** Por mais que ele peça, a execução para quando o
   orçamento acaba; se ele não pede nada, a execução termina e o que sobrou não é repassado a
   ninguém.

## Consequências

- A frente que um solver contínuo encontra é a frente do conjunto medido, não a do espaço
  declarado. O artigo precisa dizer isso: todos os métodos competem sobre a mesma amostra
  planejada, o que é justo entre eles e é uma limitação de todos.
- A ancoragem faz vários vetores vizinhos caírem no mesmo ponto medido. Isso gasta orçamento em
  reavaliação, o que sob ruído é um movimento legítimo e não um desperdício: a crença sobre aquele
  ponto melhora (ADR 0012). *(Substituída pela [ADR 0045](0045-uma-regra-para-pontos-ja-lidos.md): a
  ancoragem só olha as configurações menos lidas. Um mesmo ponto chegava a ser lido 31 vezes em 200.)*
- Uma biblioteca com interface diferente de `ask` e `tell` exige um adaptador próprio. O protocolo
  `AskTell` é o contrato. *(Este texto supunha que o pymoo já o seguia. Não segue: ele troca populações, e a
  ligação está em `src/mollm_bench/solvers.py`, desde a [ADR 0046](0046-metodos-das-bibliotecas.md).)*

## Alternativas consideradas

1. **Reimplementar os baselines dentro da suíte.** Rejeitada: viés conhecido a favor do método
   proposto, e um revisor de periódico A1 vai perguntar por quê.
2. **Instalar os solvers no portão.** Rejeitada: o pacote deixaria de ser leve e offline, e o
   portão passaria a depender da saúde de bibliotecas de terceiros.
3. **Deixar o solver propor pontos livres no espaço declarado.** Rejeitada: a suíte não interpola,
   então quase toda proposta seria recusada e o orçamento iria embora em erro.
4. **Ancorar por vizinho mais próximo só nos parâmetros ativos.** Rejeitada por ora: muda a
   dimensão do vetor conforme a região do espaço, o que nenhum solver aceita.
5. **Recusar a proposta fora do cubo.** Rejeitada: perderia avaliações por um detalhe numérico do
   solver, e a borda é a leitura honesta de uma proposta que extrapolou.

## Sustentado por

- `src/mollm_bench/external.py`
- `src/mollm_bench/study.py`
- `tests/test_external.py`
- `pyproject.toml`
- `docs/protocolo.md`
