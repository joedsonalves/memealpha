---
tags: [decisao]
---

# ADR 003 — Pesquisa via Claude Code elevado, disparado pelo próprio app

**Decisão:** o backend abre `claude --dangerously-skip-permissions` como subprocesso, duas vezes
por dia, para duas tarefas distintas: (1) research sobre as memecoins já trackeadas e (2) caça de
lançamentos novos para sniping. Mesmo padrão já usado e autorizado pelo usuário em
`SISYPHOS` e `ROLLOUTLOUD`.

**Alternativa recusada:** replicar a arquitetura completa de bridge/HTTP + múltiplas "chairs" do
SISYPHOS (sessões interativas resumíveis, coordenadas por um servidor local). Recusada por ora:
o MemeAlpha precisa de duas execuções pontuais e agendadas por dia, não de um orquestrador
multi-agente interativo — o padrão mais simples do `claude_cli.py` do CLAUDE-CONCIL (subprocess,
prompt via stdin, modo não-interativo) resolve sem a complexidade extra. Pode ser revisitado se o
projeto crescer para precisar de múltiplos agentes coordenados.

**Por quê:** o usuário autorizou explicitamente a abertura de CLI elevada com skip-permissions
para essas pesquisas, citando os dois projetos acima como precedente.

**Como aplicar:** cada execução usa o Agent-Reach (instalado como skill/CLI) para pesquisa em
redes sociais/web, recebe como contexto o estado atual do tracking de baleias, e grava o resultado
em log — ver [[Historico de pesquisa e sniping]].
