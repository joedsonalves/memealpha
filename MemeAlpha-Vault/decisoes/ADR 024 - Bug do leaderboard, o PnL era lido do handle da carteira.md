---
tags: [decisao]
---

# ADR 024 — Bug do leaderboard: o PnL estava sendo lido do @handle da carteira

**Contexto:** investigando por que o bot não comprou o FLYBRAIN
(`robinhood/0x4eb990547bce4a982432ca88cf5fae7eed1a2d35`), que cinco carteiras trackeadas compraram,
caiu a ficha: as compradoras não estavam classificadas porque o PnL all-time delas estava gravado
como **$8, $3, $4 e $0**. Os valores reais eram $863k, $1,3M, e $2,1M.

**A causa:** `get_leaderboard` fatiava a linha por índice — `_parse_money("".join(lines[2:-1]))`.
Só que o layout não é fixo: linhas fora do pódio começam com a posição (`"12."`) e as do pódio não
(o site põe medalha). Com a linha de rank empurrando tudo, a fatia passou a incluir o `@handle`, e
o regex de dinheiro aceita o primeiro número que encontrar — que vinha do handle:

| carteira | handle vira | PnL gravado | PnL real |
|---|---|---|---|
| @trencHog8 | `8` | $8 | $863.172 |
| @cryptochi3f_ | `3` | $3 | $1.346.024 |
| @kv4rl | `4` | $4 | — |
| @0xAvast, @0xleo, @0xdetweiler | `0` | $0 | até $2,1M |
| @aki11a, @notanicecat69 | `11`, `69` | $11, $69 | — |

Quem tem handle **sem** dígito (@RunningClam, @unipcs) escapava por sorte — o regex pulava direto
pro `$`.

**O estrago:** 19 das 142 carteiras ficaram abaixo de `CATEGORIA_MIN_PNL_USD` ($1.000) e nunca
foram classificadas — e eram justamente as **maiores** do ranking (@0xAvast tem 316 mil
seguidores). O bot estava cego para exatamente quem ele existe para seguir. De quebra, 139 das 142
tinham `display_name` gravado como o número do rank ("72.") em vez do nome.

**A correção:** `fomo_client.parse_leaderboard_row()`, separada de `get_leaderboard` para dar para
testar sem navegador. Nada mais é por índice: o rank é a linha que casa `"N."`, o nome é a primeira
linha que não é rank nem `@handle`, o PnL é a primeira linha com `$` (sinal vem em linha própria),
e trades é a última — a menos que a última seja a do `$`. Verificado ao vivo: de 19 carteiras com
PnL quebrado para **zero**.

**Alternativa recusada — só ajustar o índice para `lines[3:-1]`.** Consertaria as linhas com rank
e quebraria o pódio, que não tem a linha. O layout variar é a regra aqui, não a exceção: casar por
conteúdo (`"$"`, `"@"`, `"N."`) é o que sobrevive à próxima mudança de tela.

**Efeito colateral aproveitado:** o rank agora é lido e persistido (`Wallet.leaderboard_rank`) —
era dado que já estava na tela e o bot jogava fora. `backend/db.py` ganhou um passo de migração de
colunas (`_migrate_columns`), porque `create_all()` cria tabela nova mas nunca coluna nova.

**Lição que vale além deste bug:** o parser errado não levantou exceção nenhuma. Ele devolveu `8.0`
com a maior cara de número válido, e o sintoma foi silencioso por dias — o bot "funcionando",
comprando menos do que devia. Ver a mesma família de problema em
[[../armadilhas/O site vem no idioma do navegador]] e em
[[ADR 015 - Bug critico corrigido, Scam Gate nunca checava concentracao de verdade]].
