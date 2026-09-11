---
tags: [armadilha]
---

# O site vem no idioma do navegador (e o parser todo é em inglês)

O fomo.family é localizado e segue o idioma do navegador. Num Chrome pt-BR — que é o do usuário,
e portanto o do perfil do bot — a interface inteira vem em português: "Ranking" no lugar de
`Leaderboard`, "Alertas" no lugar de `Alerts`, "Depositar mais" no lugar de `Deposit`.

**Por que isso quebra tudo:** `backend/fomo_client.py` casa texto em inglês do começo ao fim —
`is_logged_in` procura "Alerts"/"Leaderboard", `get_leaderboard` clica no botão de nome
`Leaderboard`, os regex de snapshot procuram "Market cap", "Holders", "Top 10 holding", "All
swaps", "Buy"/"Sell", "buys"/"sells". Em português nada disso casa — e o sintoma não é erro, é
**tudo vazio**: leaderboard com zero linhas, snapshot com todos os campos `None`, e sessão viva
reportada como morta.

**Pego na prática (sessão do login simplificado, ADR 023):** a sessão estava perfeitamente válida
e o bot dizia `session_dead` porque o site tinha passado a responder em português.

**A solução, já aplicada:** todo contexto do Playwright abre com `locale="en-US"` e
`Accept-Language: en-US,en;q=0.9` (`fomo_client.browser_context` e o harvest em
`session_login._harvest_from_profile`). Isso pina o idioma do DOM independente do Chrome da
máquina.

**Antes de mexer:** ao criar QUALQUER contexto/navegador novo que vá ler o fomo.family, pinar o
locale junto — não herdar o do sistema. A exceção é a janela de login, que é o Chrome do usuário
no idioma dele: por isso `is_logged_in` aceita os marcadores nos dois idiomas.

Ver [[../decisoes/ADR 023 - Login do fomo.family abre sozinho quando a sessao vence]].
