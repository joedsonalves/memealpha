---
tags: [decisao]
---

# ADR 031 — O rank do leaderboard era um carimbo que nunca vencia

**Contexto:** o dashboard mostrava "53 baleias no top 50" e a lista de carteiras tinha dois #1,
dois #2 e dois #3. Parecia enfeite quebrado; era o conjunto de baleias que gera sinal estando
errado.

**A causa, em duas partes independentes.**

**1. Rank nunca era apagado.** `ingest_leaderboard_and_profiles` percorria as linhas lidas e
gravava `wallet.leaderboard_rank = row["rank"]`. Quem *não* aparecia na leitura não era tocado —
então a carteira que caía fora do ranking ficava com o número do último dia em que apareceu, para
sempre. O ranking do site tem **100 linhas** (conferido ao vivo em 15/09/2026; o `limit=150` do
código nunca foi atingido), e o banco tinha **142 carteiras com rank**, com 14 empilhadas no #100 e
7 no #99 — cada uma parada na posição em que estava quando sumiu. No topo isso virava sinal:
`signal_engine` seleciona `leaderboard_rank <= top_n`, então o "top 50" operava com 53 carteiras.

**2. Leitura curta era aceita como ranking.** Em 14/09 às 23:01 um ciclo leu **3 linhas** e
carimbou #1, #2 e #3 em @sharingan, @gogson e @FuzzyGrumpyOpossum — carteiras que não estão no
ranking, com PnL all-time de $68M, $66M e $28M contra $10M do #1 de verdade, ou seja, vindas de
outra aba de filtro. A lista do site é virtualizada e o pódio vem **sem número na tela**, então
`get_leaderboard` caiu no fallback "rank = ordem de leitura" e produziu um pódio inventado. As
três nunca mais apareceram numa leitura, e por isso também nunca mais tiveram o perfil atualizado:
viraram baleias-zumbi, contando para o `top_n` sem nunca trazer ação nova.

**A correção:**

- leitura com menos de `MINIMO_LEADERBOARD` (50) linhas é tratada como **quebrada, não como
  ranking menor**: o rank anterior fica de pé, os perfis do ciclo são pulados e a função devolve 0
  — que é o mesmo caminho que já alimenta o alerta `empty_data` depois de três ciclos seguidos;
- depois de uma leitura boa, quem **não** está nela perde o rank (`leaderboard_rank = None`).

Conferido em cópia do banco, com leitura ao vivo: 142 carteiras com rank → 100, "top 50" de 53 →
50, 21 ranks duplicados → 0, e o #1/#2/#3 voltando a ser @unipcs, @DumbCrayonEater e @Salem. O
banco se conserta sozinho no primeiro ciclo bom; não precisa de migração.

**Alternativa recusada — apagar todos os ranks e reconstruir do zero a cada ciclo.** Deixaria o
bot sem baleia nenhuma durante qualquer leitura falha, que é justamente quando não se quer mexer
em nada. Manter o ranking anterior e recusar a leitura ruim erra para o lado seguro.

**Lição, a mesma de [[ADR 024 - Bug do leaderboard, o PnL era lido do handle da carteira]] e de
[[ADR 015 - Bug critico corrigido, Scam Gate nunca checava concentracao de verdade]]:** nenhuma
das duas falhas levantou exceção. Uma leitura de 3 linhas e um rank de cinco dias atrás têm
exatamente a mesma cara de dado válido. Onde um número vem de fora, é preciso perguntar não só "é
um número?" mas "veio de uma leitura que faz sentido?" e "de quando ele é?".
