---
tags: [medicao]
---

# Quantas baleias do topo concordam de verdade

**Pergunta:** `min_baleias` (quantas baleias do top N comprando o mesmo token disparam a compra) é
o número mais importante da estratégia nova. Qual valor produz sinal de verdade, e não silêncio?

## Medido em 13/09/2026, sobre os 3 dias da Run 1

Rodei a regra nova para trás, sobre as 9.454 ações de baleia coletadas. Filtrando só as carteiras
que hoje estão no top 30: **288 compras, de 26 carteiras, em 50 tokens.**

| janela | tokens que atingiriam 2+ baleias | 3+ baleias |
|---|---|---|
| 6h | **12** | **0** |
| 12h | 12 | 0 |
| 24h | 14 | 0 |

Nenhum token, em nenhuma janela, teve **três** baleias do top 30 comprando. O máximo observado foi
dois — em 12 tokens: SHROOM, STONK, PONS, MEME, CASHCAT, FATCOIN, TENDIES, CTO, ICOIN, AI, 4Stock,
HODL.

## O que isso decide

- **`min_baleias = 2`** dá ~4 sinais por dia. É o valor em uso.
- **`min_baleias = 3` ou mais** teria dado **zero trades em 3 dias**. O pedido original era "mais de
  3 baleias"; se tivesse sido implementado ao pé da letra, o bot não teria comprado nada.
- A janela quase não importa entre 6h e 24h (12 vs 14 tokens). Quem manda é a **cobertura da
  coleta**, não o tamanho da janela.

## Ressalva que muda o número para cima

Esses 3 dias foram coletados com a política antiga: 20 perfis por ciclo, metade do topo e metade do
fundo do ranking, revisitando cada carteira só a cada 6h. Ou seja, **a maior parte das compras das
baleias do topo nunca foi vista**. A coleta nova lê 30 perfis do topo por ciclo com revisita a cada
20 min — cada carteira do top 30 passa a ser lida ~3x por hora. A frequência real de "2+ baleias no
mesmo token" deve ser **maior** que estes 12; quanto maior, só medindo.

**Como refazer esta medição:** o script está no histórico desta sessão; a query é agrupar
`wallet_actions` (action='buy', resolved=1) por token dentro de uma janela deslizante, contando
`wallet_id` distintos de carteiras com `leaderboard_rank <= top_n`. Refazer depois de ~3 dias com a
coleta nova e comparar — se der muito mais que 4 sinais/dia, subir `min_baleias` para 3 passa a ser
uma opção real.

Ver [[../decisoes/ADR 025 - Banca unica, regra das baleias do top 30 e configuracao editavel]].
