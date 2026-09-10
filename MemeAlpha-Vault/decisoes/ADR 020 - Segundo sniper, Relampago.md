---
tags: [decisao]
---

# ADR 020 — Segundo sniper: "Relâmpago" (compra e flip quase imediato no lançamento)

**Contexto:** o usuário esclareceu que o sniping original (o que já estava implementado -
Discovery acha candidato, Trigger resolve contrato e compra, saída pelas regras normais de
stop/take/time-stop em horas) não era exatamente o que ele queria dizer originalmente. A ideia
original é mais agressiva: memecoin que **ainda não lançou**, comprar o mais rápido possível no
lançamento e **vender quase no mesmo instante**, capturando só a valorização imediata do
lançamento (o pump inicial), sem segurar a posição.

O usuário gostou do sniping como ficou e pediu pra manter os dois - o original vira o primeiro
sniper, este novo é o segundo, batizado de **"Relâmpago"**.

## Como funciona

- **Discovery único, dois destinos.** `claude_research.build_snipe_discovery_prompt()` agora pede
  pro Claude Code classificar cada candidato em `already_launched` (true/false). `false` vira
  `SnipeTarget.strategy = "relampago"`; `true` (ou ausente/legado) vira `"sniping"`. Não precisa de
  uma segunda chamada ao Claude Code - o mesmo research já sabe distinguir.
- **Trigger roteia por strategy.** `check_snipe_triggers()` resolve o contrato do mesmo jeito pras
  duas (via busca no site), mas ao disparar chama `execute_relampago_flip()` pra `relampago` em vez
  de `try_execute_buy()` direto.
- **A janela de observação roda DENTRO da própria função de compra**, não espera o próximo ciclo
  do loop (~10 min - devagar demais pro propósito). `execute_relampago_flip()` compra, depois faz
  polling de preço a cada `RELAMPAGO_POLL_SECONDS` (15s) por até `RELAMPAGO_MAX_HOLD_SECONDS` (5
  min), e vende assim que bater `RELAMPAGO_TAKE_PROFIT_PCT` (+20%) ou `RELAMPAGO_STOP_LOSS_PCT`
  (-15%), ou quando o tempo acabar (vende de qualquer jeito - não é pra segurar).
- **Rede de segurança:** `check_exits()` também tem uma entrada `relampago` com os mesmos números,
  caso a venda dentro da própria função falhe por algum motivo (crash no meio da janela, etc.) e a
  posição fique aberta.
- **Banca própria**, só portfolio A (mesma lógica do sniping normal - não tem A/B, o Discovery já
  É a etapa de LLM).

**Limitação aceita, documentada:** `time.sleep()` dentro de `execute_relampago_flip()` bloqueia o
resto do ciclo do runner por até 5 minutos. Se dois alvos Relâmpago dispararem no mesmo ciclo, um
espera o outro terminar. Aceito por ora - o volume esperado de disparos simultâneos é baixo, e
paralelizar isso é complexidade que não se paga ainda.

**O que isto NÃO é:** não é sniping de mempool/bloco (milissegundos) - o Contrariador do Conselho já
apontou isso como fora de alcance sem infraestrutura de MEV (ver
`MemeAlpha-Vault/sessoes/2026-09-10 - PRD MemeAlpha - veredito do Conselho`). "Quase imediato" aqui
significa "o mais rápido que o ciclo de ~10 min do runner permite resolver o contrato", não
literalmente o bloco de lançamento. Isso fica registrado pra não virar expectativa errada depois.

**Testado:** mecânica de compra/venda/PnL confirmada isoladamente (compra $100, preço +25%, venda
com lucro de $23,48, banca `relampago` atualizada corretamente). Não testei ainda um flip real de
ponta a ponta (precisa de um alvo Relâmpago de verdade vindo do Discovery).
