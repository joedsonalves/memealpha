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
pip install playwright sqlalchemy fastapi uvicorn cryptography
python -m playwright install chromium
```

### 2. Login no fomo.family

Não tem comando pra copiar: **o bot abre a janela de login sozinho** quando precisa — na primeira
vez (`start.bat`) e sempre que a sessão vencer (o runner detecta no ciclo e abre; o dashboard
mostra o botão **FAZER LOGIN** no banner de alerta). Se quiser disparar na mão:

```
python -m backend.session_login            # loga se a sessão estiver vencida
python -m backend.session_login --force    # abre a janela mesmo com sessão válida (trocar de conta)
```

Abre um Chrome de verdade, num perfil só do bot (`~/.memealpha/browser-profile`, nunca o seu
Chrome do dia a dia). Clique em **Login → Continue with Google** e escolha a conta normalmente —
quem digita a senha é você, o bot só observa a página até ficar logada, salva a sessão e fecha a
janela (ver `MemeAlpha-Vault/decisoes/ADR 010` e `ADR 023`). Se ele avisar pra você fechar a
janela quando terminar, é o plano B — feche mesmo, a sessão é lida do perfil logo depois.

A sessão fica **cifrada em repouso** (`~/.memealpha/secrets/fomo_storage_state.enc`, nunca texto
puro — ver `backend/secrets_crypto.py`).

### 3. Rodar

**Opção rápida — Windows:** dê dois cliques em `start.bat`. Confere dependências (instala se
faltar), abre a janela de login se ainda não houver sessão, e sobe o loop de trading e o dashboard
cada um na sua janela, abrindo o navegador sozinho.

**Opção manual:**

```
python -m backend.session_login       # checa a sessao do fomo.family e loga se preciso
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
