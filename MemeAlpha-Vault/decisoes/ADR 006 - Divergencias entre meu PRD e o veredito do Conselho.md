---
tags: [decisao]
---

# ADR 006 — Onde o veredito do Conselho diverge do meu PRD (ainda sem decisão tomada)

**Status: incorporado ao `PRD.md` (v2)** — o usuário pediu para incorporar o veredito do Conselho
depois de resolver a pergunta que travava tudo (ver
[[ADR 007 - Confirmado que o fomo.family reflete dados on-chain reais]]). Este ADR fica como
registro histórico da divergência original. Veredito completo em
[[../sessoes/2026-09-10 - PRD MemeAlpha - veredito do Conselho]].

O Conselho (rodado com as 5 personas + Presidente adaptados para cripto/finanças, sobre um
briefing bruto que não incluía meu PRD) chegou a um desenho bem mais rigoroso e mais cético do que
o meu `PRD.md`. Os pontos onde ele diverge de forma relevante:

1. **A hipótese "muitos rankers comprando = sinal" não está validada — o objetivo da v1 vira
   provar ou refutar isso com rigor estatístico**, não construir um bot que já assume que o sinal
   funciona. Meu PRD tratava o cruzamento como um fato operacional; o Conselho trata como hipótese
   a testar.

2. **Fase 0, antes de qualquer backend (3-5 dias):** verificar se o saldo/PnL do fomo.family é
   on-chain real ou paper trading interno ao site (pergunta que, segundo o Conselho, "bloqueia
   tudo"); medir densidade real de sinal cruzado em 48h; checar se existe API JSON interna nos
   dois sites antes de assumir scraping; auditar Agent-Reach e Obscura antes de instalar (já
   instalei o Agent-Reach nesta sessão sem essa auditoria - ver
   [[ADR 005 - Agent-Reach instalado, public-apis vendorizado fora do git]]).

3. **Sniping (item 4) tem uma contradição estrutural**, segundo o Contrariador do Conselho: pesquisa
   2x/dia não serve para *disparar* uma compra de lançamento (que se decide em blocos/minutos) — só
   serve para *descobrir e configurar regra declarativa de gatilho*; um listener contínuo e
   separado é quem dispara. Meu PRD não fazia essa separação.

4. **Checagem anti-scam de uma porta só (bubblemaps) é insuficiente**, principalmente em token
   recém-lançado (sem histórico de holders para ler) — que é justamente o alvo do sniping. O
   Conselho propõe duas portas (concentração de holders + verificação de contrato: honeypot, sell
   tax, mint authority, LP lock) e resultado em três estados (`CLEAN`/`SUSPECT`/`BLOCKED`), nunca
   binário.

5. **A/B obrigatório entre score puro e score+LLM** — duas carteiras simuladas em paralelo, para
   medir se a camada de LLM realmente ajuda ou atrapalha, em vez de assumir que ajuda.

6. **Gate explícito e objetivo para sair da banca fictícia e ir para capital real** (mínimo de 100
   trades, ≥2 regimes de mercado, bate duas baselines, drawdown máximo, zero falso-negativo
   catastrófico do Scam Gate, confirmação humana nas primeiras 4 semanas de capital real, chave
   privada em host separado) — definido antes de rodar, para não virar racionalização depois de
   ver o resultado.

7. **Arquitetura de dados mais pesada**: Postgres em vez de SQLite, com tabelas para snapshots
   brutos, scam checks (inclusive os rejeitados, para medir falso positivo/negativo),
   `config_version_id` em tudo, e baselines por trade.

## O que eu não decidi sozinho

Não estou reescrevendo `PRD.md` a partir disto sem validar com o usuário — o veredito muda escopo
(corta ou adia sniping como pedido originalmente, propõe Fase 0 antes de qualquer código, troca
SQLite por Postgres) o suficiente para merecer uma conversa, não uma sobrescrita silenciosa.
