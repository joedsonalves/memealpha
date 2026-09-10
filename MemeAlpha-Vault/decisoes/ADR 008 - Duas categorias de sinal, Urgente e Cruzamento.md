---
tags: [decisao]
---

# ADR 008 — Duas categorias de sinal: Urgente (carteira lucrativa) e Cruzamento (múltiplas carteiras)

**Decisão do usuário:** além do cruzamento de múltiplas carteiras (o desenho original), existe uma
segunda categoria de sinal — "Urgente" — disparada por uma única carteira com **histórico de
lucro comprovado**. Número de seguidores da carteira é fator **secundário**, nunca o critério
principal.

**Por quê:** carteiras lucrativas tendem a ter mais seguidores, e quanto mais seguidores, maior a
chance de outros surfarem o mesmo movimento e empurrarem o preço — então quanto mais rápido o bot
confirmar que o token não é scam, melhor o preço de entrada. Isso é uma corrida diferente da do
cruzamento (que depende de várias carteiras concordarem, processo mais lento por natureza).

**Como aplica:**
- Critério de entrada na categoria Urgente = lucratividade comprovada da carteira, não seguidores.
- Seguidores só entra como desempate/contexto, nunca como gatilho isolado.
- A velocidade extra é toda gasta na checagem anti-scam (Scam Gate, §3 do PRD) — nunca pulando
  essa etapa. "Rápido" significa checar rápido, não comprar antes de checar.
- Meta de saída configurável, sugerida em ~100% de ganho por padrão (não fixa no código).
- Dimensionamento de posição menor que na categoria Cruzamento, por ser sinal de fonte única.

Ver `PRD.md` §2 para o desenho completo e `MemeAlpha-Vault/decisoes/ADR 007` para a confirmação de
que os dados de carteira/PnL do fomo.family são on-chain reais (pré-condição para esse critério
fazer sentido).
