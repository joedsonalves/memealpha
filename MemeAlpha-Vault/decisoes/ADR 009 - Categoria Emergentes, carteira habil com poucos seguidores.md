---
tags: [decisao]
---

# ADR 009 — Terceira categoria: Emergentes (carteira hábil, poucos seguidores)

**Decisão do usuário:** além de [[ADR 008 - Duas categorias de sinal, Urgente e Cruzamento|Urgente
e Cruzamento]], existe uma terceira categoria — "Emergentes" — carteiras com **poucos
seguidores mas bom histórico de trade**. O bot passa a acompanhar as compras atuais dessas
carteiras para comprar também.

**Por quê:** o mesmo critério de fundo da categoria Urgente (lucro comprovado, não impressão)
aplicado ao inverso do filtro de seguidores. A aposta é diferente: Urgente surfa o movimento que a
massa de seguidores vai empurrar; Emergentes aposta em habilidade antes dela virar hype — entra
mais cedo, sem a mesma corrida contra o tempo.

**Como aplica:**
- Fonte de dados igual às outras categorias (leaderboard + perfis do fomo.family), mas sem se
  limitar ao topo do ranking por PnL absoluto.
- Filtro duplo: seguidores abaixo de um limiar configurável **e** histórico de lucro comprovado.
- Uma carteira Emergente que cruzar o limiar de seguidores para cima passa a ser avaliada como
  Urgente — a categoria de uma carteira é reavaliada, não travada na primeira vez que foi vista.
- Passa pelas mesmas etapas de todas as categorias: checagem de posição existente antes do Scam
  Gate (ver `PRD.md` §3-§4).
- Meta de saída/dimensionamento ainda em aberto — não herda os números da categoria Urgente, por
  ter dinâmica de preço diferente (sem o empurrão de multidão).

Ver `PRD.md` §2.2 para o desenho completo.
