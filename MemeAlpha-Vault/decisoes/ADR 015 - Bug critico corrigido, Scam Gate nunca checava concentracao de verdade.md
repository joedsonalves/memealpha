---
tags: [decisao]
---

# ADR 015 — Bug crítico: a Porta A do Scam Gate nunca checou concentração de verdade

**O que aconteceu:** o usuário perguntou sobre uma compra em "NET" a $640/unidade. Investigando,
achei que NET é "NetNet Capital Management", supply de só 76,9K tokens, e **93,5% do supply nos
top 10 holders** (dado do próprio fomo.family). Isso deveria ter dado `BLOCKED` — mas o trade
passou como `SUSPECT`. Checando as 16 linhas de `scam_checks` gravadas até então, **todas** tinham
o mesmo erro: `Page.goto: Timeout 30000ms exceeded` navegando pro Bubblemaps.

**Causa raiz:** `check_bubblemaps()` (`backend/scam_gate.py`) navegava com
`wait_until="networkidle"`. O mapa do Bubblemaps abre um canal de streaming do Firestore
(`firestore.googleapis.com/.../Listen/channel`) que fica pendurado de propósito — a página nunca
fica "idle" de verdade, então TODO `goto` estourava os 30s e caía no fallback `SUSPECT` sem dado
nenhum. Como `SUSPECT` não bloqueia trade simulado (só `BLOCKED` bloqueia — ver ADR 012), **o Scam
Gate esteve, na prática, sempre desligado** desde que a Fase 1 começou a rodar de verdade. Todo
trade até agora passou sem checagem real de concentração de holders.

**Segundo bug, encadeado:** mesmo corrigindo o timeout, `_sum_top_n_pct()` não reconhecia o
formato real do payload. A API devolve uma lista de holders com a fração em
`holder_data.share` (0-1), não em `percentage`/`percent`/`pct` no nível raiz do objeto como eu
tinha chutado — sem ter visto o payload de verdade antes de escrever o parser original.

**Correção:**
1. `page.goto(..., wait_until="domcontentloaded")` em vez de `"networkidle"`, seguido de polling
   (confere a cada 300ms, teto de 10s) até a resposta de `token-top-holders` chegar — mais rápido
   no caso comum e não depende da página nunca "descansar".
2. `_sum_top_n_pct()` agora lê `holder_data.share` primeiro, com os formatos antigos como
   fallback caso a API mude de novo.

**Verificado depois do fix:**
- NET: `top10_pct=94.6%` → `BLOCKED` (bate com o 93,5% que o fomo.family mostra).
- PONS: `top10_pct=41.8%` → `SUSPECT` (bate com o ~38-42% que o fomo.family mostra) — confirma que
  o fix não passou a bloquear tudo, só corrigiu o que realmente devia ser bloqueado.

**Lição pra próxima vez:** eu escrevi `_sum_top_n_pct` com formatos "plausíveis" antes de ver um
payload de verdade (documentei isso no próprio docstring original, mas não voltei pra validar
contra dado real cedo o suficiente). Da próxima vez que integrar uma API não documentada, validar
contra pelo menos um caso conhecido (como o NET, que o fomo.family já mostrava 93,5%) antes de
confiar que o parser funciona - "não deu erro" não é o mesmo que "leu certo".
