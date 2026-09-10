---
tags: [decisao]
---

# ADR 013 — Filtro de memecoin + amostragem do fundo do leaderboard

**Contexto:** o primeiro ciclo real (ver
[[ADR 012 - Fase 1 implementada, SQLite em vez de Postgres]]) executou uma compra simulada de
**ETH** — o usuário apontou corretamente que ETH não é memecoin. O MemeAlpha existe pra tradear
memecoin; o fato de uma carteira trackeada também ter ETH/stablecoin/ação tokenizada na carteira
(a Robinhood Chain é permissionless e mistura tudo isso - ver
[[ADR 007 - Confirmado que o fomo.family reflete dados on-chain reais]]) não faz desses ativos um
alvo do bot.

**Decisão 1 — Filtro de memecoin (`backend/token_filter.py`):** antes de qualquer checagem cara
(snapshot, Scam Gate), todo candidato passa por um filtro: lista de exclusão de símbolos
estabelecidos (ETH, BTC, SOL, stablecoins), padrão de ação tokenizada (ticker terminado em X,
estilo xStocks), substring de mercado de previsão, e teto de market cap (nenhum memecoin de
verdade chega na escala de bilhões que um ETH bridgeado atinge). Roda duas vezes: pelo símbolo
(barato, antes de tudo) e de novo depois do snapshot (agora com market cap real).

**Decisão 2 — Amostragem do topo E do fundo do leaderboard:** o usuário confirmou a suspeita do
ADR 009 — carteiras Emergentes não estão no topo do ranking. Mudei a seleção de carteiras pra
atualizar perfil (`PROFILE_REFRESH_TOP_N`) de "sequencial rank 1, 2, 3..." pra "metade do topo +
metade do fundo do leaderboard buscado". **Resultado dessa mudança, medido nesta sessão:** mesmo o
fundo do top 150 (rank ~90-100) tinha milhares de seguidores — ou seja, essa mudança sozinha
**não resolveu** achar Emergentes de verdade. Ver
[[../medicoes/Leaderboard pode nao conter carteiras Emergentes]] para a hipótese e o que falta
investigar (provavelmente precisa de outra fonte, não o leaderboard geral).
