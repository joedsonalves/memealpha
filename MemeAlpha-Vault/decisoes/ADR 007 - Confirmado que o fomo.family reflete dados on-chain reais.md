---
tags: [decisao]
---

# ADR 007 — fomo.family reflete dados on-chain reais (Robinhood Chain), não paper trading

**Pergunta que travava tudo** (levantada pelo Conselho, F0.2 em
[[../sessoes/2026-09-10 - PRD MemeAlpha - veredito do Conselho]]): o saldo/PnL do fomo.family é
on-chain real ou interno ao site?

**Resposta, verificada nesta sessão:** é on-chain real. A rede "Robinhood Chain" que aparece nos
tokens do fomo.family é uma blockchain pública de verdade, de propriedade da Robinhood (a
corretora), com explorador oficial em `robinhoodchain.blockscout.com`. Conferi o contrato do
token PONS (`0x39dbed3a2bd333467115de45665cc57f813c4571`) diretamente no Blockscout: **90.404
holders e 7.372.307 transferências**, batendo com os ~89K holders que o fomo.family mostrava para
o mesmo token. Não é uma economia fechada de um app só — é atividade on-chain pública e
verificável.

**Efeito colateral descoberto, importante:** Robinhood Chain é *permissionless* e a própria
Robinhood não audita nenhum token nela. Isso significa que um token com ticker "BTC", "TRUMP" ou
"AAPLX" na plataforma **não é** o ativo real — vi na prática uma carteira com posição em "BTC" (um
token da Robinhood Chain) valendo uma fração de centavo por unidade, nada a ver com Bitcoin de
verdade. Ver [[Nunca identificar token por ticker, so por endereco de contrato]].

**Efeito no PRD:** a Fase 0 do Conselho (§14 do PRD v2) fica menor — esse item já está resolvido,
restam a checagem de API vs. scraping, a medição de densidade de sinal, e a auditoria de
Agent-Reach/Obscura.
