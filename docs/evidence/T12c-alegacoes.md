# Como as alegações do manuscrito foram confirmadas

Em 31/12/2026, o autor decidiu as 52 alegações do manuscrito sobre trabalhos de outras pessoas: **45 confirmadas como
estavam e 7 com a redação ajustada**. Os registros, com o trecho literal de cada fonte, estão em `paper/evidence.jsonl`.
As decisões e as duas leituras estão em `docs/evidence/T12c-alegacoes.jsonl`.

## O procedimento

1. **Primeira leitura (Claude).** Separou, para cada frase, o trecho da fonte que a sustentaria.
2. **Segunda leitura (Codex), independente.** Recebeu as frases, os mesmos trechos e os resumos, sem a primeira leitura.
   Considerou 42 sustentadas e sugeriu ajustar 10.
3. **Revisão da primeira leitura.** Conhecida a segunda, o Claude aceitou 7 dos 10 ajustes e retirou uma ressalva sua
   (c-0043).
4. **Decisão do autor.** Viu as duas leituras lado a lado, decidiu uma a uma as 11 divergências e confirmou em lote as 41
   em que não havia divergência.

## O que limita esta confirmação, e que o artigo precisa declarar

- **Os dois leitores são modelos de linguagem.** A concordância entre eles não mede acerto, e as 41 confirmadas em lote
  não foram revistas uma a uma pelo autor.
- **O autor viu a recomendação do Claude junto de cada divergência**, e a decisão dele coincidiu com ela nas 11.
- **Quarenta das 52 foram conferidas pelo resumo da fonte** na primeira leitura, e não pelo texto completo. As outras
  doze vieram do texto completo ou, em c-0007, da documentação do repositório.
- **Três trechos citados pelo Codex não foram localizados** na conferência (c-0043, c-0046 e c-0050), porque os textos
  completos não estavam acessíveis. Nenhum deles está em `evidence.jsonl`.

## O que não está aqui

Os textos e os resumos das fontes são de terceiros e não são publicados. Por isso o `check_paper` do Papernization,
rodado neste repositório, responde que não conseguiu verificar os trechos. Quem tiver as fontes pode pôr o texto de cada
uma em `paper/sources/<bib_key>.txt` e repetir a conferência.
