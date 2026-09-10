---
tags: [decisao]
---

# ADR 001 — MemeAlpha e CLAUDE-CONCIL são repositórios separados

**Decisão:** o repo `memealpha` não inclui o `CLAUDE-CONCIL` (nem como submódulo, nem mergeado).
A pasta fica no disco, ignorada via `.gitignore`, como um repositório git independente
(`joedsonalves/CLAUDE-CONCIL`, já existia antes deste projeto).

**Alternativa recusada:** mover CLAUDE-CONCIL para dentro do repo memealpha (monorepo). Recusada
porque CLAUDE-CONCIL já tinha histórico e remoto próprios, e é uma ferramenta de apoio ao
desenvolvimento — não uma dependência de runtime do bot. Misturar os dois criaria um repo git
aninhado (gitlink vazio) sem trazer benefício real.

**Por quê:** [[Conselho so roda sob pedido]] — como o conselho nunca é chamado pelo bot em
produção, não há razão para acoplar os dois repositórios.
