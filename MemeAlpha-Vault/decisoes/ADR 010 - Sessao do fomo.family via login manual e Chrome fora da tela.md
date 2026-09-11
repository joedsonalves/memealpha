---
tags: [decisao]
---

# ADR 010 — Sessão do fomo.family: login manual único + Chrome headful fora da tela

**Decisão:** o login inicial no fomo.family (via Google) é feito **manualmente pelo usuário**, uma
vez, num perfil dedicado do Chrome de verdade (`~/.memealpha/browser-profile`, fora do repo). A
partir daí, o backend reusa a sessão salva (`storage_state` do Playwright, em
`~/.memealpha/secrets/fomo_storage_state.json`) para todas as automações futuras, rodando em modo
**headful posicionado fora da tela** (`--window-position=-2400,-2400`), não headless.

**Alternativa recusada 1 — login automatizado via Playwright.** O Google bloqueia o fluxo OAuth
quando detecta um navegador controlado por automação ("Este navegador ou esta aplicação podem não
ser seguros"), mesmo sendo uma conta de teste. Além disso, automatizar a digitação de senha viola
uma regra própria (nunca inserir credenciais em formulário, mesmo com autorização do usuário) —
por isso o clique em "Continue with Google" e a escolha da conta são sempre manuais.

**Alternativa recusada 2 — modo headless para rodar em produção.** Tanto o headless clássico
quanto o `--headless=new` do Chrome são bloqueados pelo fomo.family mesmo com sessão válida — ver
[[../armadilhas/Fingerprint e Cloudflare podem bloquear o headless]]. `headless=False` com janela
fora da tela contorna isso sem abrir mão de rodar sem interface visível de verdade.

> **Atualizado pelo [[ADR 023 - Login do fomo.family abre sozinho quando a sessao vence]]:** os
> passos 1 e 3 abaixo deixaram de ser manuais — quem abre o Chrome, espera o login e salva a
> sessão é o `backend/session_login.py`. O que continua valendo é o essencial: o login é digitado
> pelo usuário, num Chrome de verdade.

**Como aplica:**
1. Setup único (feito nesta sessão): Chrome real aberto com `--user-data-dir` apontando para
   `~/.memealpha/browser-profile`, usuário loga manualmente com a conta de teste, sessão fica
   persistida no perfil.
2. O backend, a partir daí, abre contextos novos do Chrome (`channel="chrome"`, `headless=False`,
   janela fora da tela) carregando `storage_state` de `~/.memealpha/secrets/fomo_storage_state.json`
   — não precisa mais do perfil persistente completo a cada execução.
3. Quando a sessão expirar (cookie vence, Google desloga, etc.), o fluxo volta a exigir login
   manual único — precisa de alerta ativo quando isso acontecer (ver RF7 do `PRD.md` §11), não
   falha silenciosa.
4. Segredos (`storage_state`, perfil do Chrome) ficam em `~/.memealpha/`, fora da árvore do
   projeto e fora do git.
