# Como contribuir

## O portão

Um comando, rodado da raiz, em árvore limpa, depois da última edição:

```
bash scripts/gate.sh
```

Ele roda, nesta ordem:

1. **Estilo e formatação**, com `ruff check` e `ruff format --check` sobre código e testes.
2. **A suíte de testes**, sob medição de cobertura. Teste pulado conta como falha.
3. **As verificações estruturais**, que fazem parte da suíte: todo módulo tem o seu arquivo de
   teste, todo caminho citado por uma ADR existe, a numeração das ADRs não tem buraco, as regras
   do próprio portão estão declaradas onde deveriam, e os dois READMEs têm links válidos, as mesmas
   seções e um exemplo que imprime o que dizem. Os números dos experimentos publicados são refeitos a
   partir dos dados brutos ([ADR 0031](docs/adr/0031-experimentos-publicados-como-rodaram.md)).
4. **O piso de cobertura**, total e por módulo, com ramos contados.

Os pisos estão em `pyproject.toml` e em `scripts/check_coverage.py`, com a justificativa na
[ADR 0014](docs/adr/0014-piso-de-cobertura-e-estilo.md). Baixar um piso dentro de um PR de
funcionalidade não é permitido: se um piso precisa mudar, isso é tarefa própria, com o seu motivo.

O que o portão **não** verifica: tipos estáticos e desempenho. Enquanto não existir a verificação,
não existe a regra.

## O segundo comando: os métodos das bibliotecas

O portão não instala nada além das ferramentas. Cinco métodos do estudo dependem do pymoo e do BoTorch, e por isso têm
um comando próprio, que o CI também roda. Use um ambiente separado; são cerca de 230 MB:

```
pip install -e ".[dev,solvers]" -c scripts/solvers-versions.txt
bash scripts/solvers.sh
```

Rode-o quando mexer em `src/mollm_bench/solvers.py`, em `src/mollm_bench/external.py` ou no oráculo. O módulo que fala
com as bibliotecas fica fora do piso por módulo do portão e cumpre o mesmo piso aqui
([ADR 0046](docs/adr/0046-metodos-das-bibliotecas.md)).

## O teste vem primeiro e falha

Escreva o teste que mostra o problema, rode e guarde a saída falhando em `docs/evidence/`. Confirme
que o vermelho é o vermelho certo: um teste que falha por import quebrado não é evidência de nada.
Depois faça a mudança mínima que passa e guarde a saída verde.

Para modelo e estatística, teste contra verdade conhecida: um mundo sintético com parâmetro
conhecido, um caso derivado à mão ou uma forma fechada.

## Commits

- Um concern por commit. Cerca de cinco arquivos e 150 linhas alteradas, no máximo.
- Conventional Commits em inglês: `type(scope): imperative sentence (T<nn>)`.
- Nunca reescrever histórico de branch com PR aberto. Correção é commit novo, dizendo o que estava errado.
- Sem atribuição de IA em commits ou PRs.

## Decisões

Toda decisão real vira uma ADR em `docs/adr/`, com contexto, decisão, consequências, alternativas e
a seção "Sustentado por", que cita caminhos que existem. Quando a decisão ainda não é verificada por
teste, a ADR diz isso de forma explícita.

## Evidência

Toda alegação carrega o seu rótulo: PROVADO, OBSERVADO, SUSPEITO, INDETERMINADO, ou NÃO MEDIDO
quando nada rodou. O status de um achado vem da sua alegação mais fraca.

Em um artigo, isso tem consequência direta: nenhum número entra no texto sem o script que o gera e o
arquivo de saída correspondente em `docs/evidence/` ou `results/`.

## Idiomas

Documentos em português. A exceção é o `README.md`, a página de entrada, em inglês. A versão em
português é o `README.pt-BR.md`: quem muda um dos dois READMEs atualiza o outro no mesmo commit. Commits, código, nomes de arquivo e mensagens de ferramenta em inglês.
