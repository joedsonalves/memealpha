---
tags: [decisao]
---

# ADR 011 — Como cada fonte de dados é lida na prática (F0.1 resolvido por engenharia reversa de rede)

Resolve o F0.1 do roadmap (`PRD.md` §15): não existe API JSON pública documentada em nenhum dos
dois sites, mas o comportamento de rede de cada um aponta caminhos diferentes.

## fomo.family — sem API, sem WebSocket capturável, DOM via `innerText`

É uma SPA React Router v7 (Remix) sem `loaderData` de servidor e sem chamada XHR/Fetch visível
para os dados de leaderboard/token (só telemetria PostHog/Facebook). Provável que os dados cheguem
por WebSocket, que a ferramenta de rede desta sessão não captura. **Scraping de DOM é o caminho**,
mas `textContent` bruto concatena linhas de elementos vizinhos sem separador — usar
`locator.inner_text()` (ou `el.innerText` via JS), que respeita quebras de layout e retorna campos
já separados por `\n`, testado e funcionando em: linhas do leaderboard
(`a[href^="/profile/"]` → `"Nome\n@handle\n+\n$pnl\ncontagem+"`) e cards de token
(`a[href^="/tokens/<chain>/<address>"]`).

## bubblemaps.io v2 — API JSON real, mas com auth de sessão própria

Ao contrário do fomo.family, o mapa de bolhas roda sobre uma API de verdade:
`api.bubblemaps.io/tokens/market/details/<chain>/<address>` (GET), `.../addresses/token-top-holders`
(POST), `.../relationships/subgraph` (POST, é o dado de cluster/carteiras conectadas — o coração
da Porta A do Scam Gate), precedida por uma chamada `session/credentials` (POST) que provavelmente
gera um token de curta duração. Um `fetch()` direto do console falhou (`Failed to fetch`) - a auth
não é só cookie simples.

**Caminho escolhido:** não replicar a autenticação manualmente. O Playwright carrega a página do
mapa (`https://v2.bubblemaps.io/map?address=<contrato>&chain=<chain>`) normalmente e **intercepta
as respostas de rede** (`page.on("response", ...)`) da própria página para capturar o JSON de
`token-top-holders` e `relationships/subgraph` direto — o navegador já resolve a autenticação
sozinho, o bot só espia o resultado.

## Próximo passo se isso não for suficiente

Se a interceptação de resposta se mostrar frágil (a API muda, o payload não tem o que precisa),
o caminho de fallback é o mesmo do fomo.family: DOM scraping do painel lateral do mapa
(`RightPanel`), que também mostra os números de concentração em texto.

## DexScreener — só link de consulta humana, nunca fonte de dado do bot (15/09/2026)

O botão de gráfico do dashboard aponta para `https://dexscreener.com/<slug>/<endereço>`. Conferido
na API pública (`api.dexscreener.com/latest/dex/tokens/<endereço>`) para as cinco redes que
aparecem no banco: o `chainId` deles bate com o nosso `chain` em `solana`, `base`, `ethereum` e —
o que eu não esperava — **`robinhood` também está lá** (par `uniswap` v4 contra USDG). A única
divergência de nome é a BNB Chain, que lá se chama `bsc`. Por isso o mapa no
`backend/api.py` tem uma entrada só.

Fica explícito que isso é **link, não fonte**: o preço que o dashboard mostra continua vindo do
snapshot que o runner tirou (Mobula), com a hora da leitura ao lado. Trocar a fonte de preço por
DexScreener seria outra decisão, e passaria por medir latência e cobertura primeiro.
