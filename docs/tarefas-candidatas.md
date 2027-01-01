# Segunda e terceira tarefas: candidatas

**Estado: decidido.** Em 01/01/2027 o autor escolheu o **FinQA** e o **MBPP**. A regra da nota e o critério do piloto estão
na [ADR 0054](adr/0054-finqa-e-mbpp.md), aprovada por ele no mesmo dia. O texto abaixo é a comparação que ele recebeu, com uma
correção marcada. Levantamento de 01/01/2027, feito só em páginas de
documentação e artigos. Nenhum conjunto de dados foi baixado.

## O que a tarefa precisa ter

1. **Família nova.** O [protocolo](protocolo.md) pede raciocínio, recuperação e geração de código. A
   recuperação já está coberta pelo HotpotQA.
2. **Nota automática, sem modelo como juiz** ([ADR 0005](adr/0005-primeira-tarefa-e-recuperacao-lexica.md)).
3. **Recuperação com sentido.** O catálogo tem 144 configurações por modelo, e só 30 delas não usam
   recuperação. Uma tarefa sem nada a recuperar ficaria com 90 linhas nos três modelos, menos que as 200
   avaliações de uma execução. Não haveria o que comparar.
4. **Licença que permita publicar as respostas** dos modelos.

O terceiro item pesa contra o GSM8K, que a ADR 0005 previa como segunda tarefa.

## Raciocínio

| | FinQA (recomendada) | GSM8K | TAT-QA |
| --- | --- | --- | --- |
| O que pede | conta sobre uma página de relatório financeiro, com texto e tabela | problema de matemática escolar | perguntas sobre texto e tabela financeiros |
| Tamanho | 8.281 perguntas, 1.147 de teste | 7,5 mil de treino e 1,3 mil de teste | 16.552 perguntas |
| O que se recupera | frases e linhas da própria página: em média 24 frases e 6 linhas | nada; só exemplos resolvidos, o que muda o sentido do parâmetro | texto e tabela do próprio contexto |
| Evidência anotada | sim | não se aplica | não informado |
| Nota | resultado numérico | número final | programa próprio, não conferido |
| Folga para errar | especialistas acertam 91%; leigos, 51% | pouca: os três modelos publicam de 84,5% a 91,6% | não verificada |
| Licença | MIT no repositório, sem licença separada para os dados | MIT | CC BY 4.0 para os dados |

O DROP (CC BY-SA 4.0) também traz o texto com a pergunta, mas a página não descreve a regra da nota nem
evidência anotada. Fica como reserva.

**Por que o FinQA.** Mantém a recuperação real e local, como no HotpotQA, e exige conta: 41% das perguntas
pedem dois passos ou mais.

**O que ele custa:**

- **A nota precisa de regra nossa.** A avaliação oficial compara o resultado de um programa por igualdade, com
  arredondamento na quinta casa. Os nossos modelos respondem com um número. É preciso fixar, antes de coletar, a
  tolerância e o tratamento de porcentagem, e declarar que não é a métrica oficial.
- **O contexto é curto:** 688 tokens em média. Com `top_k` 20, boa parte da página entra. *Correção de 01/01/2027: esta
  página dizia que `chunk_size` quase não agiria. Ele conta caracteres e junta frases vizinhas, então age também aqui.*
- **A nota vale 0 ou 1**, e não uma fração como o F1. O ruído precisa ser medido de novo.
- **A licença da origem tem uma incoerência:** o artigo chama a licença do FinTabNet de *permissive*, e o
  endereço citado é o da versão *sharing*. Convém esclarecer antes de publicar trechos. As respostas dos modelos
  podem citar a página.

## Geração de código

| | RepoBench Python v1.1 (recomendada) | MBPP | HumanEval | CrossCodeEval |
| --- | --- | --- | --- | --- |
| O que pede | a próxima linha de um arquivo, com trechos de outros arquivos do repositório | uma função curta a partir da descrição | uma função a partir da assinatura | completar código que depende de outros arquivos |
| Tamanho | 23,6 mil exemplos | 974, com 374 de treino | 164, sem treino | quantidade não conferida |
| O que se recupera | de 2 a 75 trechos candidatos por exemplo, com o correto marcado | só exemplos resolvidos | nada | contexto já recuperado |
| Nota | igualdade e semelhança de edição, sobre o texto | testes executados | testes executados | igualdade e semelhança de edição |
| Executa código gerado | não encontrei exigência | sim | sim, e os autores pedem isolamento | não encontrei exigência |
| Licença | CC BY 4.0 no repositório; só "cc" na página dos dados | CC BY 4.0 | MIT | Apache 2.0 |
| Download | cerca de 473 MB | menos de 1 MB | menos de 1 MB | não informado |

O CRUXEval (MIT, 800 funções) pede para prever a saída de um código. Não é geração, e não há o que recuperar.

**Por que o RepoBench.** É o que melhor repete a estrutura da primeira tarefa: os candidatos viajam com a
pergunta, a recuperação decide o que entra e a nota sai sem rodar código de modelo no seu computador. A
semelhança de edição vai de 0 a 1, como o F1.

**O que ele custa:**

- **Completar uma linha é menos que gerar um programa.** O artigo diria "completar código de repositório", e a
  semelhança não prova que o código funciona.
- **É preciso filtrar.** O contexto vai de 641 a 99,4 mil tokens, e a seleção teria de ficar nos exemplos curtos.
- **Foi pensado para modelos base**, e os nossos seguem instruções. O desempenho deles aqui não é conhecido.
- **Os dados são do fim de 2023**, anteriores aos modelos. Eles podem ter visto esses repositórios.

**Se for importante medir se o código funciona**, a opção é o MBPP. Ela pede um ambiente isolado no PC_UFPE e
muda o sentido da recuperação, que passaria a buscar exemplos resolvidos.

## Tempo de coleta

A primeira tarefa somou **80,6 horas** de espera em 216 mil tentativas, 1,34 segundo cada. As configurações com
`cot` levaram 57,7 dessas horas. Com o mesmo catálogo, repetições e perguntas, espero a mesma ordem de grandeza:
**de três a quatro dias por tarefa**, no PC_UFPE. É extrapolação. Só um piloto em cada tarefa dá o número.

## Recomendação feita antes da escolha

**FinQA e RepoBench**, com o mesmo catálogo de 432 configurações e os limites de cenário já publicados. Nesta
ordem, cada passo com a sua autorização:

1. aceitar as duas tarefas em uma ADR, com a regra da nota escrita antes de qualquer medição;
2. baixar os dados (do FinQA bastam validação e teste, 25,3 MB);
3. escrever os dois carregadores e as notas, com testes;
4. rodar um piloto curto de cada uma no PC_UFPE, para medir tempo, falhas, ruído e folga de desempenho;
5. só então fixar e fazer a coleta completa.

O piloto pode reprovar uma tarefa: se todos os modelos acertarem quase tudo ou quase nada, ou se não houver
ruído. O critério precisa estar escrito antes dele. Nenhum método de busca roda nessa fase, para que a escolha
não dependa de quem ganha.

## Fontes

- FinQA: [repositório](https://github.com/czyssrs/FinQA), [artigo](https://arxiv.org/abs/2109.00122), [avaliação](https://github.com/czyssrs/FinQA/blob/main/code/evaluate/evaluate.py)
- GSM8K: [repositório](https://github.com/openai/grade-school-math), [dados](https://huggingface.co/datasets/openai/gsm8k); desempenhos do [anúncio do Qwen2.5](https://qwenlm.github.io/blog/qwen2.5-llm/)
- TAT-QA: [repositório](https://github.com/NExTplusplus/TAT-QA)
- DROP: [dados](https://huggingface.co/datasets/ucinlp/drop)
- RepoBench: [repositório](https://github.com/Leolty/repobench), [dados](https://huggingface.co/datasets/tianyang/repobench_python_v1.1), [artigo](https://arxiv.org/abs/2306.03091)
- CrossCodeEval: [repositório](https://github.com/amazon-science/cceval)
- CRUXEval: [repositório](https://github.com/facebookresearch/cruxeval)
- MBPP: [dados](https://huggingface.co/datasets/google-research-datasets/mbpp)
- HumanEval: [repositório](https://github.com/openai/human-eval)

O tamanho do RepoBench e os detalhes da página dos dados vêm de um resumo automático da página. Convém
conferi-los antes do download.
