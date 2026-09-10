---
tags: [regra]
---

# Nunca identificar token por ticker/nome — só por endereço de contrato

Robinhood Chain (a rede usada pelos tokens do fomo.family) é permissionless: qualquer um pode
lançar um token com o ticker que quiser, e a própria Robinhood não audita nem garante que "BTC",
"TRUMP", "AAPLX" etc. tenham qualquer relação com o ativo real que o nome sugere.

**Por quê:** vi na prática, checando a carteira de um top trader, uma posição em "BTC" valendo uma
fração de centavo por unidade — claramente não é Bitcoin de verdade, é outro token que só usa o
mesmo ticker. Ver [[../decisoes/ADR 007 - Confirmado que o fomo.family reflete dados on-chain reais]].

**Como aplicar:** todo sinal, checagem anti-scam e execução (mesmo simulada) resolve e registra o
token pelo endereço de contrato. Nunca comparar, deduplicar ou exibir prioridade por
ticker/nome sozinho — isso é abertura direta para uma compra em cima do token errado.
