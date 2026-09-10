---
tags: [decisao]
---

# ADR 002 — Tracking de baleias usa navegador headless próprio, não o Claude-in-Chrome da sessão

**Decisão:** o tracking contínuo do fomo.family (e a checagem do bubblemaps) roda com um
navegador headless controlado pelo próprio backend do bot (Playwright, com cookies persistidos em
disco e renovação de login quando expiram), agendado/rodando o tempo todo — não depende de uma
conversa do Claude Code estar aberta.

**Alternativa recusada:** dirigir o fomo.family/bubblemaps sempre através da ferramenta de browser
do Claude Code (como foi usado durante a fase de pesquisa deste PRD). Recusada porque só funciona
enquanto uma sessão de chat está ativa — não dá para agendar em background nem rodar
continuamente.

**Por quê:** o usuário foi explícito — o tracking de baleias precisa rodar constantemente, sem
depender de sessão de chat aberta. As duas pesquisas diárias (portfólio e sniping) são a parte que
*de fato* precisa do Claude Code, e usam o CLI elevado (ver ADR 003), não o navegador da sessão.

**Risco aberto:** fingerprinting/Cloudflare podem bloquear um navegador headless simples. Ver
[[Fingerprint e Cloudflare podem bloquear o headless]]. Candidato de mitigação: Obscura
(h4ckf0r0day/obscura), navegador headless feito para agentes de IA.
