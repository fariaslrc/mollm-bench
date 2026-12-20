# ADR 0003: amostragem planejada em vez de grade completa

- **Data:** 20/12/2026
- **Status:** proposta. Nada implementado ainda; a coleta é T04.

## Contexto

O produto dos domínios do espaço de busca, com `temperature` discretizada em onze pontos, passa de
um milhão de configurações canônicas por tarefa. Com dez repetições, isso é dez milhões de chamadas
por tarefa. Inviável.

## Decisão

A coleta combina duas camadas:

1. **Núcleo enumerado.** Um subespaço reduzido, com `temperature` em três níveis e `top_k` em três
   níveis, enumerado por completo. Garante que exista uma frente exata conhecida para pelo menos um
   recorte do problema.
2. **Extensão amostrada.** Sobre o espaço completo, amostragem estratificada por modelo e por
   recuperador, com hipercubo latino nas dimensões ordinais e contínua.

Avaliações fora do que foi coletado são **erro**, não interpolação. O problema é tabular e diz com
clareza o que conhece.

## Consequências

- O núcleo enumerado dá verdade exata para validar métricas e para o regime de orçamento curto.
- A extensão dá realismo e tamanho, ao custo de buracos no espaço.
- Algoritmos precisam respeitar o conjunto coletado. A suíte oferece a projeção da configuração
  proposta para a configuração coletada mais próxima, com a distância registrada, e o estudo relata
  quantas propostas precisaram de projeção. Projeção frequente é sinal de que a amostragem é fina
  demais para o algoritmo, e isso é resultado, não detalhe.
- A escolha de estratos influencia o que o benchmark considera difícil. Declarada no release.

## Alternativas consideradas

1. **Grade completa com espaço reduzido.** Rejeitada: o espaço reduzido deixa de ser realista.
2. **Interpolação por modelo substituto para configurações não coletadas.** Rejeitada pelo mesmo
   motivo da ADR 0001: confunde o problema com uma das técnicas sob teste.

## Sustentado por

- `docs/problema.md`
- `docs/protocolo.md`
