# CLAUDE.md — Notas técnicas do MemeAlpha

## O que é

Bot de trade de memecoins que segue as baleias do topo do leaderboard do fomo.family (N delas
compram o mesmo token → compra; a primeira sai → vende), com checagem anti-scam (bubblemaps.io) e
pesquisa por IA consultiva via Claude Code — tudo sobre banca fictícia enquanto o app está em
desenvolvimento. Ver `PRD.md` para o desenho original, `MemeAlpha-Vault/decisoes/ADR 025` para a
dinâmica atual (que substituiu boa parte dele) e `MemeAlpha-Vault/` para o histórico completo.

## Antes de mexer

Toda sessão recebe um resumo do `MemeAlpha-Vault/` no início (hook `SessionStart` em
`.claude/settings.json` → `.claude/brain-digest.sh`). Abra a nota inteira da área que for tocar
antes de mexer nela; o resumo só diz que ela existe.

## Convenções deste repositório

- **Commits**: português, primeira pessoa (como se fosse o usuário falando), um commit por
  atualização, **sem trailer de ferramenta** (nem `Co-Authored-By`, nem link de sessão). Isso
  substitui, só neste repositório, a convenção padrão de atribuição.
- **Fluxo**: toda atualização, por menor que seja, vira branch → commit → PR → merge no GitHub
  (`joedsonalves/memealpha`, privado). Não commitar direto na `main`.
- **CLAUDE-CONCIL** (o conselho de personas, adaptado para cripto/finanças) é um repositório
  separado, fora deste (`joedsonalves/CLAUDE-CONCIL`, ignorado via `.gitignore`). Só é acionado
  manualmente, quando o usuário pedir — nunca a partir de um hook ou pipeline automático daqui.
- **Credenciais e cookies** (sessão do fomo.family, do bubblemaps, do Gmail de teste) nunca são
  commitados — ver `.gitignore`. Ficam em arquivos locais (`.env`, `cookies/`) fora do controle de
  versão.
- **Banca fictícia**: nenhuma execução de compra/venda real ou conexão de carteira com fundos
  reais sem autorização explícita do usuário — ver
  `MemeAlpha-Vault/regras/Banca ficticia ate autorizacao explicita.md`.
- **Sniping de lançamento não é escopo daqui** (decidido em 13/09/2026): virou projeto à parte, em
  outra pasta. O MemeAlpha é o bot de seguir baleia. O que fica deste assunto no repo é a pesquisa
  consultiva (whitelist de lançamento e lista de candidatos) — reconhecimento de terreno, nunca
  execução. Ver `MemeAlpha-Vault/medicoes/Carteira propria e em quantas redes fundear.md`.

## Arquitetura (resumo)

Ver `MemeAlpha-Vault/Arquitetura.md` para o detalhe e os ADRs em `MemeAlpha-Vault/decisoes/`.

- **Backend**: Python (FastAPI). Navegador headless próprio (Playwright, cookies persistidos) para
  o tracking contínuo de baleias e a checagem no bubblemaps — roda sozinho, sem depender de sessão
  de chat. O login no fomo.family abre sozinho quando a sessão vence (ADR 023).
- **Configuração**: o que governa a estratégia vive em `backend/settings.py` + tabela `settings`,
  editável no dashboard e lida no momento do uso (`settings.get(session, ...)` — nunca cachear em
  variável de módulo). `config.py` guarda só o que não muda em runtime.
- **Pesquisa por IA**: `claude --dangerously-skip-permissions` para portfólio, caça de sniping e
  whitelist de lançamento, usando Agent-Reach. Todas **opt-in e consultivas** — nenhuma abre ou
  fecha posição.
- **Frontend**: `backend/static/index.html` servido pela própria API - HTML/CSS/JS puro, sem
  build. Visual futurista de terminal de trade, com light mode (ADR 017). O PRD falava em
  TypeScript + React; não foi por aí, e não houve motivo pra mudar isso.
- **Dados**: banca fictícia única, histórico de sinais/decisões/resultados e dado coletado
  (snapshots de preço, ações de baleia) em SQLite local, fora do git. Antes de mudar a dinâmica,
  arquivar: `python -m scripts.arquivar_run "nome"` grava banco + CSVs + config em
  `data/arquivo/`.

## Ferramentas de apoio ao desenvolvimento (não fazem parte do runtime do bot)

- `CLAUDE-CONCIL/` — conselho de 5 personas + Presidente, adaptado para cripto/finanças.
- Agent-Reach (`Panniantong/agent-reach`) — acesso a redes sociais/web para o Claude Code.
- public-apis (`public-apis/public-apis`) — catálogo de referência de APIs gratuitas.
- Obscura (`h4ckf0r0day/obscura`) — candidato a navegador headless caso fingerprint/Cloudflare
  bloqueiem o Playwright simples.
