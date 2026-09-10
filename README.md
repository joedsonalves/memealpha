# MemeAlpha

Bot de trade de memecoins: trackeio cruzado de baleias, checagem anti-scam, caça de sniping e
pesquisa periódica via Claude Code — operando sobre banca fictícia enquanto o app está em
desenvolvimento.

Veja `PRD.md` para o desenho completo, `CLAUDE.md` para convenções e notas técnicas, e
`MemeAlpha-Vault/` (Obsidian) para a memória do projeto — decisões, regras, armadilhas e perguntas
em aberto.

Repositório privado.

## Como rodar (Fase 1 — tracker + scam gate + simulação)

### 1. Dependências (uma vez só)

```
pip install playwright sqlalchemy fastapi uvicorn
python -m playwright install chromium
```

### 2. Login no fomo.family (uma vez só, manual)

O bot precisa de uma sessão logada num perfil de Chrome próprio dele (não o seu Chrome do dia a
dia). Isso é feito **manualmente** — o próprio bot não automatiza login do Google (ver
`MemeAlpha-Vault/decisoes/ADR 010`).

```
"C:\Users\<voce>\AppData\Local\Google\Chrome\Application\chrome.exe" --user-data-dir="%USERPROFILE%\.memealpha\browser-profile" --no-first-run --no-default-browser-check "https://fomo.family/"
```

Clique em **Login → Continue with Google** e escolha a conta normalmente (é uma janela de Chrome
de verdade, não automatizada — não deve dar aviso de "navegador inseguro"). Depois de logar, feche
essa janela e salve a sessão pro bot reaproveitar:

```
python -c "
from playwright.sync_api import sync_playwright
from backend import secrets_crypto
with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(
        secrets_crypto.config.MEMEALPHA_HOME + '/browser-profile', channel='chrome', headless=False,
    )
    secrets_crypto.save_storage_state(ctx.storage_state())
    ctx.close()
"
```

A sessão fica **cifrada em repouso** (`~/.memealpha/secrets/fomo_storage_state.enc`, nunca texto
puro - ver `backend/secrets_crypto.py`). Isso só precisa ser refeito quando a sessão expirar (o bot avisa no log: "sessao do fomo.family
nao esta logada").

### 3. Rodar

**Opção rápida — Windows:** dê dois cliques em `start.bat`. Confere dependências (instala se
faltar), avisa se a sessão do passo 2 ainda não foi feita, e sobe o loop de trading e o dashboard
cada um na sua janela, abrindo o navegador sozinho.

**Opção manual:**

```
python -m backend.runner              # um ciclo e sai (bom pra testar)
python -m backend.runner --loop 600   # loop continuo, ~10 min entre ciclos
python -m backend.report              # ve o estado atual em texto (bancas, posicoes, ultimos trades)
python -m backend.api                 # dashboard visual em http://localhost:8420
```

O dashboard (`backend/api.py` + `backend/static/index.html`) roda em paralelo ao runner - os dois
só leem/escrevem o mesmo `data/memealpha.db`, nenhum depende do outro pra subir. Ele atualiza
sozinho a cada poucos segundos e tem um botão de **kill switch** que pausa toda compra nova sem
precisar matar o processo do runner (saídas por stop/take-profit continuam rodando).

O banco (`data/memealpha.db`, SQLite) e os segredos (`~/.memealpha/`) não são versionados — cada
máquina que rodar o bot monta o próprio estado. Apagar `data/memealpha.db` zera a banca fictícia e
o histórico; não afeta a sessão logada.

### Limitações conhecidas desta fase

Ver `MemeAlpha-Vault/decisoes/` (ADR 012 em diante) para a lista completa e atualizada — hoje
inclui: SQLite em vez de Postgres, Scam Gate só com a Porta A (Bubblemaps — sem checagem de
contrato/honeypot ainda), e descoberta de carteiras "Emergentes" ainda não resolvida (o leaderboard
geral não parece contê-las).
