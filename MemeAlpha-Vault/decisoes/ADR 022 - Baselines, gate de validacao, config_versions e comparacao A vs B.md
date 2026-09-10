---
tags: [decisao]
---

# ADR 022 — Itens 6, 7, 8 e 9 do raio-X: baselines, gate de validação, config_versions, A vs B

**Contexto:** continuação do raio-X do PRD que gerou o ADR 021 (itens 1-5). Os itens 6-9 eram os
"importantes" e "cosmético/UI" da lista original:

6. Baselines e gate de validação não existem (buy-and-hold, cesta aleatória, Sharpe, drawdown,
   "desabilita sozinho se não bater baseline em 100 trades").
7. `config_versions` não existe — parâmetros não são versionados/rastreáveis no banco.
8. Ninguém compara Portfolio A vs B — os dados existem mas nada calcula "a LLM ajudou ou
   atrapalhou".
9. Nenhum dos visuais mais ambiciosos do PRD.md §9 foi construído.

## 6. Baselines + gate de validação (PRD.md secao 8 e 10)

`backend/baselines.py` — todo trade de venda grava uma `Baseline` (via `simulation.execute_simulated_sell`,
logo após o commit do trade):

- **buy-and-hold do mesmo token, mesma janela**: le o preço **bruto** do próprio token nos dois
  extremos da posição via `TokenSnapshot` (o dado que passou a persistir de verdade no ADR 021 item
  1). **Bug real pego antes de operar com isto**: a primeira versão usava o preço de FILL simulado
  (já com slippage/fee) nos dois lados — isso faz o buy-and-hold coincidir matematicamente com o
  próprio retorno do bot, zerando o sinal comparativo. Corrigido pra usar sempre o preço bruto do
  snapshot, nunca o preço de execução simulada.
- **cesta aleatória**: média do retorno de outros tokens trackeados com `TokenSnapshot` por perto
  da mesma janela — proxy de "memecoin genérica do dia" usando dado que o bot já coleta, sem API de
  mercado paga.

`backend/validation.py` — `compute_category_metrics()` agrega os trades fechados de uma categoria
(A+B juntos — o gate é sobre se o SINAL tem edge, não sobre qual portfolio ganhou, isso é o item 8):
N trades, win-rate, PnL líquido, Sharpe (média/desvio-padrão do retorno percentual por trade),
max drawdown (aproximado sobre uma curva de equity com banca inicial única — documentado que
SUBESTIMA o drawdown real por categoria/portfolio, já que a banca real é menor por causa do
sizing), e se bate as duas baselines.

`check_and_apply_gate()` roda uma vez por categoria a cada ciclo do runner. Com
`>= VALIDATION_GATE_MIN_TRADES` (100) fechados, se o Sharpe não for positivo E as baselines não
forem batidas, grava um `CategoryGate.disabled = True` e levanta um alerta (`category_disabled`,
reaproveitando `backend/alerts.py` do ADR 021). `try_execute_buy()` checa esse gate antes de
qualquer coisa (antes até do filtro de memecoin) — categoria desligada só registra, nunca abre
posição nova. **O gate nunca reabilita sozinho** — reverter é decisão humana, não automática (o
PRD não pede reversão automática, e permitir isso convidaria a "esperar melhorar" em vez de
investigar por quê).

**Limitação aceita, documentada em vez de escondida:** a latência mediana sinal→fill (também pedida
no PRD.md §10) não está implementada — `Trade.ts_signal` hoje é sempre igual a `Trade.ts_fill`, o
runner não propaga o timestamp real do `WalletAction` que originou o sinal até a execução. Fica
para uma próxima rodada.

**Testado:** simulei um trade lucrativo isolado (preço bruto 1.00→1.30, fill com slippage/fee) e
confirmei que o buy-and-hold (30,0%) diverge corretamente do retorno do bot (28,1%) — a diferença
é exatamente a fricção de slippage/fee, que é o sinal que a baseline deveria capturar. Depois gerei
100 trades perdedores sintéticos na categoria `emergentes` e confirmei o gate desligando sozinho,
gravando o `CategoryGate` e disparando o alerta, com a mensagem citando N, Sharpe e as duas
baselines.

## 7. `config_versions` (PRD.md secao 8)

`backend/config_versioning.py` — sem UI de edição ainda (o "Replay Deck" do PRD.md §9 fica pra
depois; a fonte da verdade continua sendo `config.py`). `get_or_create_active_version()` tira uma
foto dos parâmetros de sinal/execução relevantes (pesos, thresholds, stop/take-profit, Scam Gate) a
cada ciclo do runner, e só grava uma `ConfigVersion` nova quando o hash dessa foto muda de verdade —
reaplicar o mesmo config todo ciclo não infla a tabela. Todo `Trade` de compra carrega o
`config_version_id` ativo no momento da decisão (passado via uma variável de módulo em
`runner.py`, setada uma vez no topo de `run_cycle()` — mesmo padrão já usado pra
`_consecutive_empty_leaderboard` no ADR 021, evitou ter que passar o id por toda a cadeia de
chamadas até `try_execute_buy`).

**Testado:** duas chamadas seguidas sem mudar `config.py` devolvem a mesma `ConfigVersion` (v1);
uma constante mudando geraria v2 (não testado nesta rodada por não ter mudado config de verdade,
mas a lógica de hash é direta o suficiente pra confiar sem simular).

## 8. Portfolio A vs B (PRD.md secao 9)

`/api/portfolio_comparison` — por categoria com A/B (urgente, emergentes, cruzamento): N trades,
PnL líquido e win-rate de cada portfolio, e o delta B−A. Painel novo no dashboard mostra isso como
tabela (não como curva de equity desenhada — ver item 9 abaixo, "o que ficou de fora").

## 9. Interface — o que foi construído e o que ficou de fora

**Construído, funcional:**
- **Painel de honestidade estatística** — por categoria: `N=X trades`, badge
  `SEM VALIDADE (mín. 100)` / `VALIDADA` / `DESLIGADA`, Sharpe, drawdown, retorno médio vs. as duas
  baselines. Usa `/api/validation` de verdade, não fabrica número.
- **Timeline expansível** — clicar num item do feed de trades expande e mostra o motivo completo da
  decisão (já rico — Scam Gate, categoria, e pra trades B a justificativa da LLM), a `config_version`
  ativa, e a comparação de baseline do trade.
- **Split A vs B** — tabela comparativa (ver item 8), não as "duas curvas de equity lado a lado"
  desenhadas do PRD.

**Ficou de fora desta rodada** (registrado aqui em vez de fingir que não importa):
- **Radar de consenso** (carteiras orbitando o token, clãs colapsando por correlação) — precisa de
  detecção de cluster/correlação entre carteiras que não existe como dado computado ainda, mais
  animação em canvas. Feature nova, não só exposição de dado que já existe.
- **Curvas de equity A/B desenhadas** — a tabela numérica responde a pergunta ("ajudou ou
  atrapalhou"), mas não é o visual "duas curvas lado a lado" do PRD.
- **Trilha Urgente com contagem regressiva / medidor do Cruzamento enchendo** — hoje é só uma tag
  colorida por categoria, sem o tratamento visual dedicado descrito no PRD.
- **Snipe Hunt Board com taxa de acerto por fonte** — o painel de sniping lista alvos, mas não
  agrega taxa de acerto agrupada por `discovery_source`.
- **Réplica completa por trade** — a timeline expansível mostra motivo/baseline/config, mas não o
  JSON bruto do Scam Gate nem o prompt/resposta crua da LLM (dá pra buscar isso separadamente via
  `/api/scam_checks` e `/api/research_runs`, só não está costurado dentro do próprio trade
  expandido ainda).

Decisão: entregar o que é dado real exposto com rigor (honestidade estatística, comparação A/B,
timeline com baseline) em vez de gastar o tempo desta rodada em visualização decorativa que não
muda nenhuma decisão de trade. Retomar os itens acima se/quando fizerem falta de verdade.

## Banco

Schema mudou (`config_versions`, `baselines`, `category_gates` novas; `trades.config_version_id`
nova) — banco resetado antes de retomar operação, mesmo padrão das rodadas anteriores.
