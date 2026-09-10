---
tags: [decisao]
---

# ADR 004 — Backend Python, frontend TypeScript/React

**Decisão:** backend em Python (FastAPI, Playwright, subprocess para o Claude CLI); frontend em
TypeScript + React.

**Por quê:** o backend reaproveita diretamente os padrões já validados no CLAUDE-CONCIL
(`backend/claude_cli.py`, uv para dependências) — não precisa reinventar a chamada ao Claude CLI
local nem o parsing de saída. O frontend em TypeScript (em vez do JS puro do CLAUDE-CONCIL) porque
o ecossistema de bibliotecas de mercado/gráficos/web3 é mais maduro em TS, e a UI aqui é bem mais
densa (terminal de trade) do que a interface simples de chat do conselho.

**Alternativa recusada:** stack única Node/TypeScript full-stack. Recusada porque perderia o
reaproveitamento direto do padrão de subprocess do CLAUDE-CONCIL e do setup uv já existente no
projeto.
