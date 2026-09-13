---
tags: [medicao]
---

# Run 1 — resultado da Fase 1 (categorias + portfólios A/B)

Primeira run de verdade, encerrada na virada para **banca única + regra das baleias do top N**
([[../decisoes/ADR 025 - Banca unica, regra das baleias do top 30 e configuracao editavel]]). Isto
aqui é o registro que sobrevive: os dados brutos estão fora do git (`data/` é ignorado), em
`data/arquivo/` — **duas** pastas, `2026-09-13 - fase1 categorias A-B` (com as posições ainda
abertas) e `... (fechada)` (depois de fechar tudo a preço de mercado). Cada uma tem cópia integral
do banco, um CSV por tabela e o `config_vigente.json`.

**Período:** 10/09/2026 13:06 → 13/09/2026 14:44 (~3 dias, ciclo de 10 min).

## Configuração que gerou estes números

Cinco categorias (urgente, emergentes, cruzamento, sniping, relâmpago) × portfólios A (sinal puro)
e B (sinal + LLM), $10.000 de banca fictícia para cada combinação = $80.000 no total. Urgente
comprava com **uma** carteira classificada; cruzamento exigia ≥4 carteiras e score ≥0,60 em 120
min. Saídas por stop-loss/take-profit/time-stop (−50%/+100% na urgente, −35%/+80%/48h no
cruzamento).

## Resultado

| | |
|---|---|
| Trades | 126 (63 compras, 63 vendas) |
| Posições fechadas | 63 — **17 ganhos, 46 perdas** |
| PnL final | **−$1.826,77** sobre $80.000 (−2,3%) |
| Caixa final | $78.173,23 |
| Tokens vistos | 122 · Carteiras trackeadas: 142 |
| Scam Gate | 123 CLEAN · 47 SUSPECT · 28 BLOCKED |
| Pesquisa Claude Code | 4 rodadas, todas ok, $2,39 no total |

**Por gatilho de saída:** 12 stop-loss (−$1.270,48), 2 time-stop (−$150,67), 1 take-profit
(+$140,83, UBIK a +106,6%) — e 48 fechadas a preço de mercado pela própria migração (−$546,46).
Ou seja: **das 15 saídas que a estratégia decidiu sozinha, 14 foram perda.** As outras 48 não
chegaram a ter desfecho próprio; foram encerradas por decisão nossa, não por sinal.

**Por gatilho de entrada:** 41 compras vieram da Urgente (uma carteira basta), 14 da LLM no
portfólio B, 8 do Cruzamento.

## O que os baselines disseram (o número que importa)

Média dos 63 trades fechados: **buy-and-hold** do próprio token −12,8%, **cesta aleatória** de
outros tokens trackeados −6,3%. O mercado inteiro caiu na janela, e a cesta genérica caiu menos que
os tokens que o bot escolheu. Nas 15 saídas decididas pela estratégia o contraste era ainda pior
(buy-and-hold −34,6%, cesta −1,6%).

Com 63 trades ainda não dá para concluir (o gate exige 100), mas a direção é contrária à hipótese:
nesta janela, comprar memecoin genérica teria perdido menos que seguir o sinal.

## Ressalvas honestas sobre estes números

Dois bugs estavam ativos durante boa parte da run, e os dois **reduzem** o que o bot enxergava:

1. **PnL do leaderboard lido do @handle** ([[../decisoes/ADR 024 - Bug do leaderboard, o PnL era lido do handle da carteira]]):
   19 das 142 carteiras — as maiores do ranking — ficaram com PnL de $0 a $69 e nunca foram
   classificadas. O bot ignorou sinais de quem ele existe para seguir.
2. **Site respondendo em português** ([[../armadilhas/O site vem no idioma do navegador]]): durante
   a janela em que isso valeu, parser cego (leaderboard vazio, snapshot nulo).

Então: este resultado **não** é um teste limpo da estratégia. É o resultado de uma estratégia
rodando com visão parcial. Serve como linha de base do que existia, não como veredito sobre a
hipótese das baleias.

Terceira ressalva estrutural, sem bug envolvido: `ts_observed` é o momento em que o bot **leu** o
perfil, não o do trade da baleia — o que atrasa toda entrada e praticamente impede o Cruzamento de
juntar 4 carteiras na mesma janela de 2h.
