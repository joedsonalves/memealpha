---
tags: [medicao]
---

# Run 1 — resultado da Fase 1 (categorias + portfólios A/B)

Primeira run de verdade, congelada antes da virada para **banca única + regra das 3 baleias do top
30**. Isto aqui é o registro que sobrevive: os dados brutos estão fora do git (`data/` é ignorado),
em `data/arquivo/2026-09-13 - fase1 categorias A-B/` — cópia integral do banco, um CSV por tabela e
o `config_vigente.json` com os limiares que geraram estes números.

**Período:** 10/09/2026 13:06 → 13/09/2026 13:34 (~3 dias, ciclo de 10 min).

## Configuração que gerou estes números

Cinco categorias (urgente, emergentes, cruzamento, sniping, relâmpago) × portfólios A (sinal puro)
e B (sinal + LLM), $10.000 de banca fictícia para cada combinação = $80.000 no total. Urgente
comprava com **uma** carteira classificada; cruzamento exigia ≥4 carteiras e score ≥0,60 em 120
min. Saídas por stop-loss/take-profit/time-stop (−50%/+100% na urgente, −35%/+80%/48h no
cruzamento).

## Resultado

| | |
|---|---|
| Trades | 78 (63 compras, 15 vendas) |
| Posições fechadas | 15 — **1 ganho, 14 perdas** |
| PnL realizado | **−$1.280,31** |
| Posições ainda abertas no corte | 48, custo de $8.164,49 |
| Caixa somado | $70.555,20 de $80.000 |
| Tokens vistos | 122 · Carteiras trackeadas | 142 (83 classificadas) |
| Scam Gate | 123 CLEAN · 47 SUSPECT · 28 BLOCKED |
| Pesquisa Claude Code | 4 rodadas, todas ok, $2,39 no total |

**Por gatilho de saída:** 12 stop-loss (−$1.270,48), 2 time-stop (−$150,67), 1 take-profit
(+$140,83, UBIK a +106,6%).

**Por gatilho de entrada:** 41 compras vieram da Urgente (uma carteira basta), 14 da LLM no
portfólio B, 8 do Cruzamento.

## O que os baselines disseram (o número que importa)

Média dos 15 trades fechados: bot em linha com o **buy-and-hold** do próprio token (−34,6% médio),
mas a **cesta aleatória** de outros tokens trackeados fez **−1,6%**. Ou seja: nesta janela, comprar
memecoin genérica teria perdido ~20x menos que seguir o sinal. Com 15 trades não dá para concluir
nada (o gate exige 100 — `VALIDATION_GATE_MIN_TRADES`), mas é a direção contrária à hipótese.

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
