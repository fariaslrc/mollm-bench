# ADR 0014: piso de cobertura e estilo no portão

- **Data:** 21/12/2026
- **Status:** aceita. Implementada em `scripts/gate.sh`, `scripts/check_coverage.py` e
  `pyproject.toml`.

## Contexto

O `CONTRIBUTING.md` dizia, até aqui, que o portão não verificava cobertura nem estilo, e que
enquanto não existisse a verificação não existia a regra. Essa honestidade tem prazo: com catorze
módulos e mais de duzentos testes, a ausência de piso já permite que um módulo novo entre com
metade do seu comportamento sem teste, sem que nada avise.

Estilo é o mesmo problema em outra escala. Discussão de formatação em revisão é tempo gasto no que
uma ferramenta decide melhor, e divergência de estilo entre módulos é ruído que esconde diferença
de verdade.

## Decisão

1. **Cobertura com ramos contados**, não só linhas. Sem ramos, um piso esconde todo caminho não
   testado através de uma condição, que é justamente onde os erros moram.

2. **Dois pisos, não um.** Total em 93,00% e por módulo em 85,00%, com duas casas decimais. Um
   total sozinho esconde um módulo em quarenta por cento atrás de catorze em noventa e cinco. O
   piso por módulo é mais baixo de propósito: é uma linha sob a qual nada pode cair, não uma meta.

3. **Os pisos ficam abaixo do medido hoje**, que é 94,10% no total e 87,33% no módulo mais baixo
   (`providers.py`). Um piso colado no valor atual quebra no primeiro refatoramento legítimo; um
   piso muito abaixo não protege nada. A folga é de cerca de um ponto.

4. **Baixar um piso dentro de um PR de funcionalidade é proibido.** Se um piso precisa mudar, isso
   é tarefa própria, com o seu motivo registrado.

5. **`ruff check` e `ruff format --check` entram no portão**, com `E`, `F`, `I`, `UP` e `B`
   selecionados: o que está quebrado, o que está ilegível, imports em uma ordem só, o Python que o
   projeto declara, e as armadilhas conhecidas. Linha de 100 colunas, que é a largura em que os
   documentos do repositório já são escritos.

6. **Os documentos ficam fora do formatador.** São escritos à mão, em português, quebrados para
   leitura; reescrever os blocos de código dentro deles não é o que a ferramenta está aqui para
   fazer.

7. **As ferramentas são dependências de desenvolvimento declaradas**, não instaladas à mão. Um
   portão que só roda na máquina de quem instalou a ferramenta não é portão.

8. **O relatório não é versionado.** `coverage.json` é gerado, lido e apagado dentro do portão.

9. **O próprio portão é verificado por testes estruturais.** Que ele mede cobertura, que declara os
   dois pisos, que roda o estilo, que as ferramentas estão declaradas e que o `CONTRIBUTING.md` não
   diz mais que a regra não existe. Uma regra escrita só em documento se desfaz.

## Consequências

- `zip(..., strict=True)` passou a ser obrigatório (`B905`), o que transformou em erro vários
  pontos onde um comprimento diferente passaria calado. É ganho real de segurança, não só estilo.
- Módulos antigos foram reformatados numa passada só. O ruído está neste PR e não volta.
- Um módulo novo com pouco teste é barrado pelo piso por módulo antes de o total sequer se mexer.

## Alternativas consideradas

1. **Só piso total.** Rejeitada: é exatamente o que esconde um módulo fraco.
2. **Piso colado no valor medido hoje.** Rejeitada: quebra no primeiro refatoramento honesto e
   empurra quem contribui a escrever teste de fachada para recuperar décimos.
3. **Cobertura só de linhas.** Rejeitada: condição sem ramo testado é o caso comum de erro aqui,
   com tanta validação de domínio.
4. **Formatador sem verificador, ou o contrário.** Rejeitada: um arruma a forma, o outro acha o
   defeito; nenhum dos dois substitui o outro.
5. **Tipagem estática junto.** Adiada: é decisão própria, com custo próprio, e o `CONTRIBUTING.md`
   agora diz que ela não existe.

## Sustentado por

- `scripts/gate.sh`
- `scripts/check_coverage.py`
- `pyproject.toml`
- `tests/test_structure.py`
- `CONTRIBUTING.md`
