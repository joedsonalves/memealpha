---
tags: [decisao]
---

# ADR 005 — Agent-Reach instalado via pip; public-apis vendorizado fora do git

**Decisão:** `agent-reach` (Panniantong/agent-reach) foi instalado via pip diretamente no
ambiente Python já em uso, e `public-apis/public-apis` foi clonado (raso) em `vendor/`. Nenhum
dos dois é versionado no repo do MemeAlpha — `vendor/` está no `.gitignore`, e o pacote pip fica
no ambiente Python, não no controle de versão. O script `scripts/setup-ferramentas-pesquisa.sh`
reproduz os dois passos.

**Por quê:** são ferramentas de terceiros com vida própria (agent-reach evolui via `pip install
--upgrade`; public-apis é uma lista que muda toda hora). Versionar snapshots delas no repo do
MemeAlpha só criaria divergência com a fonte real e infla o histórico. O padrão aqui é o mesmo dos
`node_modules`/`.venv`: reproduzível por script, não commitado.

**Estado no fim desta sessão:** `agent-reach doctor` mostrou 4/15 canais disponíveis (web via Jina
Reader, RSS, V2EX, GitHub) sem configuração nenhuma. Twitter/Reddit e os demais precisam de cookie
próprio — fica para quando a pesquisa 2x/dia (ADR 003) for de fato implementada e alguém decidir
quais canais valem a pena configurar primeiro.
