---
tags: [decisao]
---

# ADR 017 — Light mode no dashboard

**Decisão:** `backend/static/index.html` ganhou um botão de alternar tema (☀/☾, ao lado do kill
switch). Implementado com CSS custom properties (`:root` para dark, `[data-theme="light"]` como
override) — todas as cores hardcoded (glow do título, overlay dos itens do feed, borda das
tabelas) viraram variável pra reagir ao tema. Preferência salva em `localStorage`; sem preferência
salva, respeita `prefers-color-scheme` do sistema.

**Testado:** os dois temas renderizam corretamente (verificado via screenshot Playwright) — no
light, os acentos neon (cyan/magenta/verde/vermelho/âmbar) ficam em tons mais escuros/saturados
pra manter contraste em fundo claro, badges e tags continuam legíveis.
