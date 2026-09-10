# CLAUDE.md — Notas técnicas do MemeAlpha

## O que é

Bot de trade de memecoins com tracking cruzado de baleias (fomo.family), checagem anti-scam
(bubblemaps.io), caça de sniping e pesquisa periódica via Claude Code — tudo operando sobre banca
fictícia enquanto o app está em desenvolvimento. Ver `PRD.md` para o desenho completo e
`MemeAlpha-Vault/` para o histórico de decisões.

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

## Arquitetura (resumo)

Ver `MemeAlpha-Vault/Arquitetura.md` para o detalhe e os ADRs em `MemeAlpha-Vault/decisoes/`.

- **Backend**: Python (FastAPI). Navegador headless próprio (Playwright, cookies persistidos) para
  o tracking contínuo de baleias e a checagem no bubblemaps — roda sozinho, sem depender de sessão
  de chat. Scheduler dispara `claude --dangerously-skip-permissions` duas vezes por dia para as
  duas tarefas de pesquisa (portfólio trackeado e caça de sniping), usando Agent-Reach para
  varredura de redes sociais/web.
- **Frontend**: TypeScript + React. Visual futurista, terminal de trade.
- **Dados**: banca fictícia, histórico de sinais/decisões/resultados e histórico de caça de
  sniping em storage local (SQLite), fora do git.

## Ferramentas de apoio ao desenvolvimento (não fazem parte do runtime do bot)

- `CLAUDE-CONCIL/` — conselho de 5 personas + Presidente, adaptado para cripto/finanças.
- Agent-Reach (`Panniantong/agent-reach`) — acesso a redes sociais/web para o Claude Code.
- public-apis (`public-apis/public-apis`) — catálogo de referência de APIs gratuitas.
- Obscura (`h4ckf0r0day/obscura`) — candidato a navegador headless caso fingerprint/Cloudflare
  bloqueiem o Playwright simples.
