---
tags: [decisao]
---

# ADR 012 — Fase 1 implementada: SQLite (não Postgres), Scam Gate só com Porta A

**Decisão:** a implementação da Fase 1 (`backend/`) usa **SQLite**, não Postgres como o Conselho
recomendou (ver `PRD.md` §11). Rodou um ciclo completo de verdade: leu o leaderboard, classificou
16 carteiras como "urgente", cruzou sinais, passou pelo Scam Gate e **executou uma compra simulada
real** (~$200 em ETH/Solana, categoria Urgente, verdito `SUSPECT`).

**Por quê:** o usuário pediu para começar a operar agora. Não havia Postgres local rodando (Docker
Desktop parado) e subir a infraestrutura antes de ter uma linha de código testada teria adiado o
primeiro ciclo real por mais tempo. SQLAlchemy abstrai o dialeto - trocar para Postgres depois é
principalmente mudar a `DATABASE_URL`, não reescrever o schema.

**Limitações conhecidas desta primeira versão, documentadas para não virar surpresa:**

1. **Scam Gate só tem a Porta A** (Bubblemaps, via interceptação de resposta de rede - ver
   [[ADR 011 - Como cada fonte de dados e lida na pratica]]). A Porta B (honeypot/sell
   tax/mint authority/LP lock) não existe ainda. Por isso o veredito nunca chega a `CLEAN` de
   verdade, só no máximo `SUSPECT`. Como o risco aqui é zero (banca fictícia), a política v1 é:
   só `BLOCKED` impede o trade simulado; `SUSPECT` opera, mas fica marcado no motivo do trade.
   Isso muda quando dinheiro real entrar em cena (`PRD.md` §9 exige `CLEAN` de verdade).
2. **Classificação de carteiras cobre só as 20 primeiras do leaderboard por ciclo**
   (`PROFILE_REFRESH_TOP_N`), e todas as 16 classificadas nesta primeira rodada caíram em
   "urgente" - nenhuma "emergentes". Faz sentido: carteiras no topo do ranking por PnL tendem a já
   ter muitos seguidores. Achar carteiras "Emergentes" de verdade (pouco seguidores, bom
   histórico) vai precisar amostrar carteiras fora do topo do leaderboard, não só o topo - ainda
   não implementado.
3. **Signal Score da categoria Cruzamento usa indep_i = 1.0 fixo** (sem clusterização por clã) -
   ver comentário no topo de `backend/signal_engine.py`.
4. **Histórico de swaps sem timestamp real** - o layout do fomo.family no viewport usado não expôs
   a coluna de "tempo atrás" via `innerText`; `ts_observed` vira o momento da leitura. Efeito:
   dedupe colide trades idênticos repetidos (sub-conta em vez de duplicar - mais seguro).
5. Contrato de token só é resolvido quando o símbolo aparece também na lista de
   posições/trending daquela página - ações não resolvidas ficam logadas mas nunca viram sinal
   (ver `MemeAlpha-Vault/regras/Nunca identificar token por ticker, so por endereco de contrato`).

**Como rodar:**
```
python -m backend.runner              # um ciclo e sai
python -m backend.runner --loop 600   # loop continuo, 600s entre ciclos
python -m backend.report              # ve o estado atual (bancas, posicoes, trades)
```
