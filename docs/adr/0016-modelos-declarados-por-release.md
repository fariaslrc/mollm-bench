# ADR 0016: os nomes de modelo são declarados por release

- **Data:** 21/12/2026
- **Status:** aceita. Implementada em `src/mollm_bench/space.py`, `src/mollm_bench/cli.py` e
  `src/mollm_bench/release.py`.

## Contexto

O parâmetro `model` do espaço de busca vinha com cinco nomes de mentira, do tipo `model-a-small`,
escritos quando não havia provedor nenhum à vista. Eles serviram para construir e testar tudo
offline, e esconderam um defeito que só aparece na primeira coleta real: o espaço recusa qualquer
nome que não esteja nessa lista, de modo que uma coleta contra um provedor de verdade falharia na
validação, depois de já ter gasto as chamadas.

Qual é o conjunto certo de nomes, porém, este pacote não tem como saber. Ele depende da conta, do
provedor e do momento: modelos entram, saem e são roteados para substitutos.

## Decisão

1. **O conjunto de modelos entra pelo release, não pelo código.** `search_space(models)` constrói
   o espaço da versão com os nomes que aquela coleta realmente mediu, e o comando o constrói a
   partir de `--models`.

2. **A versão do espaço não se mexe quando os modelos mudam.** `v1` nomeia a estrutura: quais
   parâmetros existem, seus domínios, o que ativa o quê. Os modelos são dado do release, e o
   manifesto já os registra.

3. **Quem relê um release constrói o espaço a partir do manifesto**, com `space_of`. Um release
   lido contra o domínio de modelos errado recusaria cada um dos seus próprios registros.

4. **Os nomes de mentira continuam, e dizem que são de mentira.** `MODELS_V1` passa a ser
   declaradamente um conjunto de marcadores, para os testes e para o exemplo offline.

## Consequências

- Comparar dois releases que mediram modelos diferentes continua possível, e continua sendo
  responsabilidade de quem compara: a suíte diz quais modelos entraram, não que sejam os mesmos.
- Um erro de digitação em `--models` produz um release legítimo com um modelo que não existe, e o
  provedor é quem recusa. Não há como esta camada saber a diferença.
- A ameaça de validade externa do protocolo ganha forma concreta: a suíte mede os modelos de um
  momento, e o manifesto é onde esse momento fica escrito.

## Alternativas consideradas

1. **Trocar os cinco nomes por nomes reais no código.** Rejeitada: congelaria no pacote uma lista
   que envelhece em semanas, e quebraria todo teste a cada troca de geração de modelo.
2. **Versão do espaço derivada do conjunto de modelos.** Rejeitada: dois releases com modelos
   diferentes passariam a ser estruturalmente incompatíveis, o que não é verdade.
3. **Aceitar qualquer string como modelo.** Rejeitada: o domínio é o que permite ao espaço recusar
   um ponto inventado, e a suíte inteira se apoia nisso.

## Sustentado por

- `src/mollm_bench/space.py`
- `src/mollm_bench/release.py`
- `src/mollm_bench/cli.py`
- `tests/test_space.py`
- `tests/test_cli.py`
- `docs/ensaio.md`
