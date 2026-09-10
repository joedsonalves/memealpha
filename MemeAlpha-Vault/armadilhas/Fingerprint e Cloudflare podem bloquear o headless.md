---
tags: [armadilha]
---

# Fingerprint e Cloudflare podem bloquear o headless

fomo.family e bubblemaps.io são apps modernos (provavelmente atrás de proteção anti-bot). Um
Playwright "cru" tende a ser detectado por fingerprinting de canvas/WebGL, timing, ou desafios
Cloudflare, especialmente rodando sem cabeça (headless) e de forma repetida/agendada.

**O que já sabemos:** o usuário indicou o `h4ckf0r0day/obscura` (navegador headless feito para
agentes de IA, Rust, Apache-2.0, ~26k stars) como candidato caso o Playwright simples esbarre
nisso.

**Antes de mexer:** não assumir que Playwright + cookies basta. Validar cedo (com poucas
requisições, não em loop agressivo) se o acesso agendado se mantém estável por alguns dias antes
de construir o resto do pipeline em cima dele. Ver [[ADR 002 - Navegador headless proprio em vez de sessao de chat]].

**Confirmado na prática (implementação da Fase 1):** `headless=True` do Playwright/Chrome é
bloqueado pelo fomo.family mesmo com sessão válida (`storage_state` de login real) — a conta
"falha ao carregar" (`Couldn't load your account`), tanto no modo headless antigo quanto no
`--headless=new`. **O que funcionou:** `headless=False` (Chrome real) com a janela posicionada
fora da tela (`--window-position=-2400,-2400`) — funcionalmente headless, mas sem a flag que o
site detecta. Ver [[../decisoes/ADR 010 - Sessao do fomo.family via login manual e Chrome fora da tela]].
