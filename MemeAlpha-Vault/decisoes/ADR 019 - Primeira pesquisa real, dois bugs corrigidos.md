---
tags: [decisao]
---

# ADR 019 — Primeira pesquisa real do Snipe Discovery: dois bugs corrigidos e um achado

Testando o snipe discovery de verdade (pedido do usuário: "1x/dia, pode testar"), dois problemas
apareceram antes de funcionar:

**Bug 1 — `--json-schema` exige objeto no nível superior.** `PORTFOLIO_SCHEMA` e `SNIPE_SCHEMA`
eram `{"type": "array", ...}` — a API devolvia `400 tools.N.custom.input_schema.type: Input should
be 'object'` e o Claude CLI saía com exit 1 sem nem tentar pesquisar. Não está documentado no
`--help`; só apareceu rodando de verdade. Corrigido embrulhando a lista dentro de
`{"type":"object", "properties":{"items":{"type":"array",...}}}` - `claude_research._items()`
desembrulha depois.

**Bug 2 — Agent-Reach nunca foi registrado como Skill.** Mesmo instalado via pip (ADR 005), o
Claude Code não sabia que a ferramenta existia: a primeira pesquisa real voltou
`{"items":[]}` com `web_search_requests:0` e `web_fetch_requests:0` - o modelo nem tentou
pesquisar, só "pensou" e desistiu. `pip install` só instala o pacote Python; falta rodar
`agent-reach skill --install` pra registrar o `SKILL.md` em `~/.claude/skills/agent-reach` (nível
de usuário, funciona independente do cwd neutro que `claude_research._neutral_cwd()` usa).
Rodei esse comando manualmente - falta automatizar isso em
`scripts/setup-ferramentas-pesquisa.sh` (ver ADR 005).

**Depois dos dois fixes, a pesquisa funcionou de verdade**: achou 3 candidatos reais em 85s por
~$0,22 - um memecoin real do Hunter Biden lançado no dia (com endereço de contrato de verdade), o
STONK já em alta (o mesmo token que já vimos no whale-tracking - bom sinal de consistência), e um
presale que o próprio modelo identificou como provável golpe (PR paga, sem contrato confirmado).

**Achado sobre o limiar de confiança:** os três vieram com confidence 0.35 / 0.30 / 0.10 - todos
abaixo do `SNIPE_MIN_CONFIDENCE` (0.5), então **nenhum virou `SnipeTarget`** nesta primeira rodada.
Não mexi no limiar ainda - é cedo pra saber se 0.5 está calibrado certo ou se está rejeitando
candidato bom demais; fica registrado como pergunta em aberto, não decisão a corrigir por
achismo (mesmo princípio de `MemeAlpha-Vault/medicoes/`).
