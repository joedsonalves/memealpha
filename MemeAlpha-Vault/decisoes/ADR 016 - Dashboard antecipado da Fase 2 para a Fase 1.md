---
tags: [decisao]
---

# ADR 016 — Dashboard antecipado da Fase 2 pra Fase 1

**Contexto:** o roadmap original (`PRD.md` §15) colocava a UI só na Fase 2 ("UI funcional") e Fase
3 ("UI futurista completa") — eu tratei a Fase 1 como "só backend, `report.py` de CLI basta". O
usuário apontou que isso ignorava um requisito explícito do pedido original: "visual futurista e
comportamento visual incomum... botões úteis".

**Decisão:** construí o dashboard agora, não na Fase 2. `backend/api.py` (FastAPI) expõe o estado
do banco (bancas, posições, trades, carteiras classificadas, checagens do Scam Gate) e
`backend/static/index.html` é uma página única (sem build step — vanilla JS + fetch, não
React/Vite) com tema escuro neon, feed de trades com animação de entrada, badges do Scam Gate
tri-estado, e um botão de **kill switch** funcional.

**Desvio da ADR 004 (stack):** a ADR 004 previa TypeScript + React pro frontend. Entreguei em HTML
+ JS puro por velocidade — sem precisar de Node/Vite rodando como mais um processo em paralelo ao
runner e à API. Isso é trocável por React mais tarde sem tocar no backend (a API já é a fronteira
certa); não é a decisão final de stack, é o que deu pra entregar rápido com o que já tinha rodando.

**Kill switch:** implementado por arquivo (`data/kill_switch.flag`, fora do git) em vez de uma
tabela no banco - o runner confere a existência do arquivo antes de qualquer compra nova
(`backend/runner.py::kill_switch_active()`), e a API liga/desliga via `POST /api/kill-switch/on`
e `/off`. Escopo do botão: só pausa **novas entradas** - saídas por stop/take-profit/time-stop
continuam rodando (fechar posição existente é gestão de risco, não abrir posição nova).

**Como rodar:** `python -m backend.api` sobe o dashboard em `http://localhost:8420`, em paralelo
ao `python -m backend.runner --loop 600` (processos independentes, ambos só leem/escrevem o mesmo
SQLite).
