---
tags: [decisao]
---

# ADR 021 — Cinco lacunas do PRD fechadas numa tacada: snapshot bruto, Porta B, criptografia, alertas ativos, custo do Claude Code

**Contexto:** o usuário pediu um levantamento honesto do que faltava do PRD (não achismo, conferido
via grep no código). Encontrei cinco lacunas reais e o usuário pediu pra fechar todas, na ordem: (1)
`TokenSnapshot` nunca gravava o dado bruto, só era lido e descartado; (2) Porta B do Scam Gate nunca
existia, então o veredito nunca chegava a CLEAN de verdade; (3) a sessão do fomo.family ficava em
texto puro no disco; (4) nenhum alerta ativo existia se a sessão caísse, o leaderboard voltasse vazio
ou a pesquisa via Claude Code falhasse silenciosamente; (5) o custo real do Claude Code (disponível na
resposta da API) nunca era gravado nem mostrado.

## 1. Persistência do snapshot bruto (PRD.md RF1)

`fomo_client.get_token_snapshot()` já existia e já era chamado em 5 pontos do `runner.py` (compra,
saída, duas vezes no flip do Relâmpago), mas o resultado só virava decisão — nunca virava linha na
tabela `token_snapshots`. Isso quebra o RF1 do PRD ("grava sempre o dado bruto, mesmo quando não há
trade") e destrói o dataset que decidiria depois se um sinal é real ou ruído.

**Fix:** `runner.fetch_and_record_snapshot(session, ctx, token)` — chama `get_token_snapshot()` e
grava o `TokenSnapshot` antes de devolver o dict, nos mesmos 5 pontos que antes chamavam
`fomo_client.get_token_snapshot()` direto.

## 2. Porta B do Scam Gate (PRD.md secao 4)

Existia só a Porta A (Bubblemaps/concentração de holders). O PRD é explícito: "sem a Porta B o gate é
teatro de segurança" — e de fato o veredito nunca subia a CLEAN, só no máximo SUSPECT.

**Fix:** `backend/contract_check.py`, novo módulo, sem dependência nova (só `urllib` da biblioteca
padrão, como o resto do projeto):
- **EVM:** `api.honeypot.is/v2/IsHoneypot` — honeypot e sell tax. Precisou de um header `User-Agent`
  de navegador (confirmado testando: sem ele a API devolve 403, bloqueio simples de bot, não
  autenticação de verdade).
- **Solana:** RPC direto (`api.mainnet-beta.solana.com`, `getAccountInfo` com `jsonParsed`) —
  `mintAuthority`/`freezeAuthority` ainda ativas. Testado contra o mint do USDC: corretamente
  reporta as duas autoridades ativas (a Circle de fato mantém as duas — resultado real, não
  fabricado).
- **Cobertura real, não fabricada:** `config.HONEYPOT_IS_CHAIN_IDS` só lista as chains que o
  honeypot.is de fato cobre. **A Robinhood Chain — a mais usada hoje pelo bot — não está na lista**
  (confirmado antes: chainID 4663 devolve "Invalid chain"). Pra ela (e qualquer chain fora do mapa)
  o retorno é `NOT_AVAILABLE`, nunca um veredito inventado.

`scam_gate.evaluate()` agora combina as duas portas: **BLOCKED** se qualquer uma bloquear, **CLEAN**
só se as duas rodarem limpas com dado real, **SUSPECT** em qualquer outro caso (incluindo Porta B
`NOT_AVAILABLE`/`ERROR` — nunca deixa subir a CLEAN sem dado de verdade). Na prática, hoje, tokens na
Robinhood Chain continuam sem conseguir chegar a CLEAN — limitação real e documentada, não escondida.

## 3. Sessão do fomo.family cifrada em repouso (PRD.md — segredos em repouso)

O `storage_state` do Playwright (cookies + tokens de sessão do Google login) ficava em
`~/.memealpha/secrets/fomo_storage_state.json`, texto puro.

**Fix:** `backend/secrets_crypto.py`, novo módulo — Fernet (`cryptography.fernet`, já era dependência
indireta do Playwright, sem instalar nada novo) simétrico. `save_storage_state()`/
`load_storage_state()` leem/gravam o blob cifrado; a chave fica num arquivo separado ao lado do
blob. `fomo_client.browser_context()` agora carrega o dict em memória (`load_storage_state()`) em vez
de apontar `storage_state=` pra um caminho de arquivo. Migração automática e única: se o arquivo
antigo em texto puro ainda existir, `load_storage_state()` lê, cifra, salva o novo e apaga o
original.

**Limitação aceita, documentada:** protege contra exposição casual (backup sem querer, outro
processo lendo o disco) — não contra o computador inteiro comprometido, já que a chave mora ao lado
do blob. Ver `MemeAlpha-Vault/regras/` se isso precisar virar regra dura mais pra frente.

**Testado:** migração do arquivo antigo + login real via `fomo_client.browser_context()` confirmado
(`LOGGED_IN: True`) de ponta a ponta.

## 4. Alertas ativos (PRD.md RF7)

O modo de falha mais provável deste sistema não é crash — é rodar "normal" devolvendo dado
velho/vazio por dias sem ninguém notar (sessão expirada, fomo.family mudou o HTML, Claude Code
começou a falhar toda vez). Nada disso gerava aviso nenhum além de uma linha de log.

**Fix:** `backend/alerts.py`, novo módulo — `raise_alert()`/`resolve_alert()` gravam num modelo
`Alert` novo (tabela `alerts`) e tentam um toast do Windows (`ShowBalloonTip` via PowerShell,
melhor-esforço, nunca derruba o ciclo se falhar). `raise_alert()` não duplica: se já existe alerta
aberto do mesmo tipo, só atualiza a mensagem — evita banner crescendo sem fim ciclo após ciclo com o
mesmo problema.

Três gatilhos em `runner.run_cycle()`/`main()`:
- **`session_dead`** — dispara onde antes só logava e retornava (sessão do fomo.family deslogada);
  resolve assim que o próximo ciclo consegue logar de novo.
- **`empty_data`** — `ingest_leaderboard_and_profiles()` agora devolve a contagem do leaderboard;
  `run_cycle()` mantém um contador de ciclos vazios seguidos (em memória, zera a cada reinício do
  processo) e dispara ao chegar em 3 seguidos, resolve assim que o leaderboard volta a ter dado.
- **`llm_failed`** — `process_portfolio_research()`/`process_snipe_discovery()` agora devolvem o
  `ResearchRun` (antes sempre devolviam `None`); `run_cycle()` confere `.status` e dispara/resolve
  conforme sucesso ou erro.

`/api/alerts` (novo endpoint) devolve os alertas em aberto; o dashboard mostra um banner vermelho
pulsante no topo quando há algum.

**Testado:** `raise_alert`/`resolve_alert` contra o banco de verdade (de-dupe confirmado, resolve
confirmado), `/api/alerts` e `/api/state.alerts_open` confirmados via curl contra a API real.

## 5. Custo do Claude Code (PRD.md secao 6)

A CLI já devolve `total_cost_usd` no JSON de resposta (`--output-format json`), mas nada gravava
isso — o gasto real das pesquisas 1x/dia ficava invisível.

**Fix:** `ResearchRun.cost_usd` (coluna nova) gravado em `claude_research.run_portfolio_research()`/
`run_snipe_discovery()`. `/api/state` soma (`claude_cost_total_usd`) e `/api/research_runs` devolve
por rodada; o dashboard mostra o total ao lado da contagem de pesquisas e o custo por rodada no feed.

## Banco

Schema mudou (tabela `alerts` nova, coluna `research_runs.cost_usd` nova) — banco resetado
(`data/memealpha.db` apagado e recriado com `init_db()`) antes de retomar a operação, seguindo o
padrão já usado nas mudanças de schema anteriores desta sessão.
