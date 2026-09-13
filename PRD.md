# PRD — MemeAlpha (v2)

> **Leia isto antes do resto (13/09/2026).** Boa parte do desenho abaixo foi substituída pelo
> [[MemeAlpha-Vault/decisoes/ADR 025 - Banca unica, regra das baleias do top 30 e configuracao editavel|ADR 025]],
> depois da Run 1. O que **mudou**: as cinco categorias de sinal (Urgente, Emergentes, Cruzamento,
> Sniping, Relâmpago) e os portfólios A/B deram lugar a **uma estratégia e uma banca**; o Signal
> Score ponderado com decay (§2.3) deu lugar a "N baleias do top X compraram"; stop-loss,
> take-profit e time-stop por categoria (§3) deram lugar a "sai quando a baleia do sinal sai";
> e a pesquisa por IA (§5 e §6) virou **consultiva e opt-in** — não abre nem fecha posição.
> O que **continua valendo**: o modelo de execução simulada e slippage (§7), o Scam Gate (§4), os
> baselines e o gate de falsificação automática (§8 e §10), o esquema de dados (§7) e os requisitos
> não-funcionais (§11). As seções superadas ficam aqui de propósito — é onde está escrito por que
> se tentou daquele jeito.

> v2: incorpora o veredito do Conselho (CLAUDE-CONCIL, adaptado para cripto/finanças — veredito
> completo em `MemeAlpha-Vault/sessoes/2026-09-10 - PRD MemeAlpha - veredito do Conselho.md`) e
> duas descobertas desta sessão: (1) confirmação de que o fomo.family reflete dados on-chain reais,
> não paper trading; (2) a categoria de sinal "urgente" por carteira lucrativa, definida pelo
> usuário. Substitui a v1.

## 0. O que mudou da v1 para a v2, e por quê

- **A pergunta que travava tudo (F0.2 do Conselho) está resolvida.** Verifiquei o contrato do
  token PONS (Robinhood Chain) no Blockscout oficial
  (`robinhoodchain.blockscout.com`): 90.404 holders e 7.372.307 transferências reais, batendo com
  os ~89K holders que o fomo.family mostra para o mesmo token. **Robinhood Chain é uma blockchain
  real e pública, de propriedade da Robinhood (a corretora)** — não é um ledger interno do
  fomo.family. O fomo.family reflete atividade on-chain real, não simulação. Ver
  `MemeAlpha-Vault/decisoes/ADR 007`.
- **Descoberta nova, não estava em nenhum PRD anterior: risco de impersonação de ticker.**
  Robinhood Chain é *permissionless* e a própria Robinhood não audita nem se responsabiliza por
  nenhum token nela (confirmado via busca). Isso significa que um token com ticker "BTC", "TRUMP"
  ou "AAPLX" na Robinhood Chain **não é** o ativo real — é qualquer pessoa que lançou um token com
  esse nome. Vi isso na prática: a carteira de um top trader tinha uma posição em "BTC" — 13.200
  unidades valendo $137, o que não faz sentido para Bitcoin de verdade. Regra dura daqui pra
  frente: **todo sinal, checagem e execução trabalha por endereço de contrato, nunca por
  ticker/nome.**
- **Nova categoria de sinal: "Urgente" (carteira individual lucrativa)**, definida pelo usuário.
  Distinta do cruzamento de múltiplas carteiras (que ainda existe, mas passa a se chamar categoria
  "Cruzamento"). Ver §2.
- Incorporado do Conselho: separação entre descoberta e gatilho no sniping, Scam Gate de duas
  portas e três estados, Signal Score com decaimento/independência em vez de contagem simples,
  A/B entre carteira só-sinal e carteira sinal+LLM, gate objetivo de saída da banca fictícia, e o
  roadmap por fases com um Fase 0 de validação empírica antes de escrever backend.

## 1. Problema e objetivo

Decisões de compra/venda de memecoin hoje dependem de inspeção manual de dois sites e memória de
curto prazo. Não há registro estruturado de *por que* uma entrada foi feita, nem forma de medir se
seguir carteiras de referência do fomo.family tem edge real.

**Objetivo v1 do produto.** Um motor de decisão instrumentado que opera em banca fictícia e produz
uma resposta numérica, não uma impressão, para: o sinal de carteira lucrativa (categoria Urgente)
tem taxa de acerto acima de baseline? O cruzamento de múltiplas carteiras (categoria Cruzamento)
também? A camada de pesquisa via Claude Code (2x/dia) melhora ou piora a decisão pura do sinal?

**Não-objetivo v1.** Lucro. Capital real. Competir em latência com bots de mempool.

## 2. As três categorias de sinal de whale-tracking

O tracking de baleias do fomo.family (contínuo, roda sozinho, sem depender de sessão de chat —
processo isolado, ver §11) alimenta três categorias de sinal distintas, com urgência e critérios
diferentes:

### 2.1 Categoria "Urgente" — carteira individual comprovadamente lucrativa

**Critério principal: a carteira tem histórico de lucro comprovado** (PnL realizado consistente no
fomo.family, não só uma posição aberta bonita). Número de seguidores é **fator secundário**, usado
no máximo como desempate ou contexto — nunca como gatilho por si só.

Quando uma carteira que passa nesse critério compra um token:
1. O bot prioriza a checagem anti-scam desse token (§4) o mais rápido possível — é uma corrida
   contra o tempo, porque quanto mais rápido confirmar que não é scam, melhor o preço de entrada
   (a lógica: se a carteira é lucrativa o suficiente para ter seguidores, outros também vão
   surfar o movimento dela, e quem entra achando mais cedo).
2. **Só entra (mesmo em banca fictícia) depois que a checagem anti-scam aprovar** — nunca antes,
   nunca em paralelo. Velocidade é na checagem, não em pular a checagem.
3. Meta de saída configurável, com **~100% de ganho como padrão sugerido** (ajustável na
   interface, não fixo no código) — por ser um sinal de alta convicção de uma fonte só, o
   dimensionamento da posição é menor que na categoria Cruzamento (uma fonte é mais arriscada que
   várias concordando).

### 2.2 Categoria "Emergentes" — carteira com bom histórico, mas ainda pouco seguida

Mesmo critério de fundo da categoria Urgente (histórico de lucro comprovado, não impressão), só
que aplicado ao **inverso do filtro de seguidores**: carteiras com **poucos seguidores** mas bom
histórico de trade. A aposta aqui não é surfar um movimento que a multidão vai empurrar (não há
multidão ainda) — é seguir habilidade antes dela virar hype, então entra mais cedo, sem a mesma
corrida contra o tempo da categoria Urgente.

Mecânica:
1. Fonte de dados: mesmo leaderboard e perfis de carteira do fomo.family (não só o topo do
   ranking — uma carteira habilidosa pode estar fora do top 10 em PnL absoluto e ainda ter bom
   histórico proporcional).
2. Filtro: seguidores abaixo de um limiar configurável **e** critério de "bom histórico" (mesmo
   tipo de evidência da categoria Urgente — PnL realizado consistente, não posição aberta bonita).
3. Uma vez que uma carteira entra nessa categoria, o bot passa a acompanhar **as compras atuais
   dela** — quando ela compra um token, isso vira sinal de entrada aqui, sempre depois da
   checagem de posição existente (§3) e do Scam Gate (§4), igual às outras categorias.
4. Se uma carteira Emergente cruzar o limiar de seguidores para cima, ela "graduaria" para a
   lógica da categoria Urgente — o critério de qual categoria uma carteira pertence é reavaliado,
   não travado no primeiro dia que ela foi vista.

Meta de saída e dimensionamento de posição: a definir junto com o histórico (§9/§10) — não faz
sentido herdar cegamente os números da categoria Urgente, já que a dinâmica de preço é diferente
(sem o empurrão de multidão que a categoria Urgente aposta).

### 2.3 Categoria "Cruzamento" — múltiplas carteiras concordando

Mantém a lógica original: quantas carteiras trackeadas estão comprando vs. vendendo o mesmo token.
Usa o Signal Score do Conselho em vez de contagem simples, porque 8 carteiras lendo a mesma
trending list não são 8 evidências independentes:

```
score = Σᵢ (dirᵢ × wᵢ × decay(Δtᵢ) × indepᵢ) / Σᵢ (wᵢ × indepᵢ)

dirᵢ    = +1 compra, −1 venda
decay   = exp(−Δt / τ),  τ = 30 min
indepᵢ  = 1 / √(tamanho do cluster correlacionado da carteira i)
          v1: clã declarado no fomo.family como proxy; v2: clusterização empírica por co-movimento
wᵢ      = 1.0 flat na v1
```

Gates duros antes de qualquer sinal desta categoria virar trade simulado:
- Liquidez do token ≥ $25k
- Mínimo de 4 carteiras distintas com `indep` somado ≥ 3.0
- Threshold de compra: `score ≥ +0.60` · venda: `score ≤ −0.50`
- Saídas: stop −35%, take-profit +80% (mais conservador que a categoria Urgente, por ser sinal
  agregado, menos "corrida"), time-stop 48h

**As três categorias rodam em paralelo, cada uma com seu próprio histórico** (ver §8), para poder
comparar depois qual tem melhor taxa de acerto — não é decisão de design travar uma como
superior antes de medir.

## 3. Checagem de posição existente — antes de tudo, até antes do Scam Gate

Antes de qualquer sinal (Urgente, Emergentes ou Cruzamento) seguir para a checagem anti-scam, o bot confere se
a carteira simulada **já está posicionada naquele token** (por endereço de contrato — ver §4).
Checagem barata, roda primeiro por ser mais rápida que consultar Bubblemaps/verificação de
contrato: evita duplicar entrada numa posição já aberta e evita gastar tempo/checagem anti-scam
num token que a resposta já é "não compra, já temos".

Não impede reação a um novo sinal na mesma posição — só decide se o resultado é "entrar do zero",
"ignorar" ou "ajustar posição existente" (reforçar/reduzir), em vez de tratar automaticamente
como uma compra nova. O comportamento exato (ignorar vs. reforçar) é configurável por categoria.

## 4. Scam Gate — duas portas, três estados, sempre por contrato

Nenhum sinal (Urgente, Emergentes ou Cruzamento) que passar pela checagem de posição acima vira trade simulado
sem passar por aqui.

- **Porta A — Bubblemaps:** concentração de holders / clusters de carteiras conectadas.
- **Porta B — Verificação de contrato:** honeypot check, sell tax, mint authority, LP lock/burn
  (via API pública de honeypot-check). Bubblemaps sozinho não detecta honeypot nem sell tax
  absurda, e em token recém-lançado (alvo do sniping) não há histórico de holders pra ler ainda —
  por isso a segunda porta é obrigatória, não redundante.

Saída: `CLEAN` / `SUSPECT (com motivo)` / `BLOCKED` — nunca binário. Token com menos de 6h de vida
reporta `INSUFFICIENT_HISTORY` explicitamente, e isso nunca conta como aprovação.

**Regra dura de identidade:** toda checagem, todo sinal e toda execução resolve o token pelo
**endereço de contrato**, nunca pelo ticker/nome exibido. Ver §0 — Robinhood Chain é permissionless
e não audita tokens, então "BTC" ou "TRUMP" na plataforma não é o ativo real.

**Todo token rejeitado continua sendo trackeado por 7 dias**, resultado logado — sem isso é
impossível saber se o filtro está barrando projeto legítimo ou deixando passar rug.

## 5. Sniping — descoberta separada de gatilho

Pesquisa 2x/dia via Claude Code (§6) não pode ser o que *dispara* a compra de um lançamento —
lançamento se decide em blocos/minutos, não em ciclos de 12h. Duas peças separadas:

- **Discovery (2x/dia, Claude Code):** encontra plataformas de lançamento, calendário, requisitos
  de participação, contrato/pool esperado. Produz uma **regra declarativa de gatilho**, não uma
  ordem de compra. Loga a fonte da descoberta — é o que permite responder depois "quais foram as
  melhores fontes de achado" (pedido original do usuário).
- **Trigger (contínuo, determinístico, sem LLM):** processo leve que faz polling do evento de
  criação de pool / abertura de negociação para os alvos registrados pelo Discovery. Quando
  dispara: passa pelo Scam Gate em modo `INSUFFICIENT_HISTORY` (aceitando esse estado, com
  tamanho de posição reduzido) e executa a compra simulada.
- **Instrumentação honesta:** cada snipe simulado registra o tempo entre o evento de liquidez e o
  fill, e quanto do movimento de preço já tinha acontecido nesse intervalo — é o dado que diz se
  essa perna do produto tem chance real ou se chega estruturalmente atrasada.

## 6. Pesquisa via Claude Code — 2x/dia, duas tarefas

O backend abre `claude --dangerously-skip-permissions` como subprocesso (autorizado pelo usuário,
mesmo padrão do SISYPHOS/ROLLOUTLOUD), duas vezes ao dia:

1. **Research de portfólio** — dado o estado atual das três categorias de sinal (§2): contexto de
   mercado/notícias via Agent-Reach. Regras não negociáveis: devolve **JSON estruturado**
   (`{token, ação, confiança, justificativa, fontes}`), nunca comando de execução direta; só pode
   opinar sobre tokens **já presentes no radar** (whitelist — fecha o vetor de prompt injection via
   resultado de busca malicioso); passa pelo mesmo Scam Gate.
2. **Snipe Discovery** — ver §5.

**A/B obrigatório:** cada categoria de sinal roda duas carteiras simuladas em paralelo —
`sinal puro` vs. `sinal + ajuste da LLM` — para medir se a camada de pesquisa ajuda ou atrapalha,
em vez de assumir que ajuda.

## 7. Motor de simulação com slippage

A banca é fictícia, o preenchimento não pode ser otimista:

```
impacto ≈ tamanho_ordem / (2 × liquidez_pool)
preço_fill = preço(t_sinal + latência_real_medida) × (1 + impacto) + taxa (0,3–1%)
```

Tamanho da ordem como percentual da liquidez do pool (teto 1%) e da banca (teto 5% na categoria
Cruzamento; teto menor, a definir na interface, na categoria Urgente — fonte única é mais
arriscada que várias concordando).

## 8. Dados, logs e métricas

Cada decisão carrega qual categoria de sinal a originou (Urgente/Cruzamento), a carteira ou
conjunto de carteiras envolvidas, o resultado do Scam Gate (inclusive os `BLOCKED`/`SUSPECT`,
não só os `CLEAN`), e (se aplicável) o prompt e resposta crua da LLM. Um `config_version_id`
acompanha toda decisão, para que pesos e thresholds sejam reaplicáveis retroativamente sobre o
dado bruto — sem isso, "qual foi a melhor configuração" (pedido original do usuário) não é
respondível com rigor.

```sql
sources(id, name, type, auth_status, last_success_at)
wallets(id, source_id, external_handle, clan_id, followers_count, realized_pnl_estimate, first_seen_at)
tokens(id, chain_id, contract_address, symbol, launched_at, first_seen_at)

token_snapshots(id, token_id, ts, price, liquidity, mcap, holders,
                top10_concentration, buy_count, sell_count,
                distinct_buyers, distinct_sellers, raw_json)

wallet_actions(id, wallet_id, token_id, action, ts, size_estimate)

signal_events(id, token_id, ts, category[urgente|emergentes|cruzamento], wallet_ids,
              weighted_score, independence_sum, config_version_id)

scam_checks(id, token_id, ts, bubblemaps_json, top10_pct, cluster_flag,
            contract_honeypot, sell_tax_pct, lp_locked, verdict,
            insufficient_history, decision_effect)   -- inclui os rejeitados

research_runs(id, ts, run_type, prompt_sent, raw_response,
              structured_output, tokens_referenced, cost_usd, status)

snipe_targets(id, token_name, platform, expected_launch_ts, requirements_json,
              trigger_rule_json, discovery_source, discovery_run_id, outcome)

decisions(id, token_id, category[urgente|emergentes|cruzamento], action, portfolio[A|B],
          triggered_by[wallet|score|llm|stop|timeout], scam_check_id,
          research_run_id, config_version_id, ts)

executions(id, decision_id, ts_signal, ts_fill, latency_ms, size_usd,
           pct_of_liquidity, modeled_slippage, fill_price, exit_price,
           pnl, max_drawdown_during, is_simulated)

baselines(id, decision_id, buyhold_same_token_pnl, random_basket_pnl, window)

config_versions(id, name, weights_json, thresholds_json, active_from, active_to, notes)
```

## 9. Interface

Visual futurista, comportamento incomum — cada elemento com função, não decoração:

- **Radar de consenso** — cada carteira trackeada é um ponto orbitando o token; carteiras do mesmo
  clã/cluster colapsam visualmente num nó único conforme a correlação sobe (torna visível que
  várias carteiras correlacionadas parecem consenso e são uma opinião só).
- **Trilha Urgente separada da trilha Cruzamento** — a categoria Urgente aparece como um alerta de
  alta prioridade e contagem regressiva (corrida contra o tempo da checagem anti-scam); a
  categoria Cruzamento como um medidor que enche conforme mais carteiras concordam.
- **Selo do Scam Gate tri-estado** — verde `CLEAN` / âmbar `SUSPECT` (motivo visível) / vermelho
  `BLOCKED`; em token novo pisca `INSUFFICIENT HISTORY` e nunca renderiza como aprovação.
- **Réplica/Timeline auditável** — cada trade clicável expande para: categoria, carteira(s)
  envolvidas, score/critério, scam check bruto, prompt e resposta da LLM (se houver), latência
  sinal→fill, slippage modelado, baseline de comparação.
- **Split A/B** — duas curvas de equity lado a lado, sinal puro vs. sinal+LLM, por categoria.
- **Painel de honestidade estatística** — em vez de "94% de acerto", mostra permanentemente
  `N=37 trades · 12 dias · SEM VALIDADE ESTATÍSTICA (mín. 100)`; só fica verde quando os critérios
  do §10 forem atingidos.
- **Snipe Hunt Board** — alvos rankeados por fonte de descoberta, com taxa de acerto por fonte.
- **Kill Switch global** sempre visível; pause por fonte/categoria; forçar research agora;
  reprocessar histórico com config atual; exportar dataset.
- **Toggle de banca fictícia** permanente e impossível de ignorar.

## 10. Gate de validação antes de capital real

Definido agora, antes de rodar, para não virar racionalização depois de ver o resultado.

- Mínimo de 100 trades simulados fechados por categoria, cobrindo ≥2 condições de mercado.
- Baseline duplo obrigatório por trade: buy-and-hold do mesmo token na mesma janela; cesta
  aleatória de tokens trending do mesmo dia.
- Métricas por `config_version`: PnL líquido pós-slippage, win-rate, Sharpe, max drawdown,
  latência mediana sinal→fill, falso-positivo/falso-negativo do Scam Gate.
- Falsificação automática: se o Sharpe simulado não for consistentemente positivo e o PnL não
  superar as duas baselines, o sistema desabilita sozinho a execução daquela categoria e volta a
  modo somente-log — escrito no código, não deixado ao julgamento de humor do momento.
- Para capital real (todos simultaneamente): amostra e baseline acima batidos; max drawdown
  simulado ≤ 30%; slippage modelado validado contra execuções reais de tamanho mínimo; zero
  falso-negativo catastrófico do Scam Gate nos últimos 30 dias; confirmação humana obrigatória por
  trade nas primeiras 4 semanas; chave privada em host separado, sem Claude Code, com limite de
  perda diária hard-coded. Faltando qualquer um, continua simulado — modo real é *outro PRD*.

## 11. Arquitetura técnica (resumo)

- **Backend:** Python (FastAPI). Playwright (Obscura como fallback se houver bloqueio por
  fingerprint/Cloudflare — não como default) para o navegador headless do tracking/checagem, com
  `storage_state` persistido e primeiro login em modo headful. Scheduler para as duas rodadas
  diárias de Claude Code e para o Snipe Trigger contínuo. Postgres para o storage (schema §8).
- **Frontend:** TypeScript + React.
- **Isolamento de processos:** whale tracker, research orchestrator e snipe listener são processos
  separados — timeout/crash do Claude Code CLI não pode derrubar o tracking.
- **Segredos:** fora da árvore do projeto, cifrados em repouso; alerta ativo quando a sessão
  morre, quando o coletor devolve dado vazio por ciclos seguidos, ou quando um ciclo de LLM falha
  — o modo de falha mais provável não é crash, é rodar "normal" devolvendo lixo sem ninguém notar.
- Nenhuma chave privada em nenhum host que rode Claude Code com skip-permissions.

## 12. Fora de escopo (v1)

- Execução real de compra/venda ou conexão de carteira com fundos reais — outro PRD.
- Ponderação do Signal Score por PnL da carteira como padrão (entra como `config_version`
  alternativa, comparada com dado, não adotada por intuição).
- Otimização automática de pesos (ML/bayesiana) — sem dado suficiente, overfita ruído.
- Fontes de sinal além do fomo.family, chains além da Robinhood Chain — interface pronta
  (`sources`, `chain_id` no schema), plug adiado.
- Mempool watching / MEV / múltiplos usuários.

## 13. Riscos

- **O sinal pode ser o próprio pump.** Leaderboard público de PnL cria incentivo para sinalizar
  compra e vender na força que a sinalização gera — e o site modela clãs nativamente, o que torna
  coordenação trivial.
- **Impersonação de ticker (achado desta sessão).** Robinhood Chain é permissionless e não
  auditada pela própria Robinhood — mitigado pela regra dura de identidade por contrato (§4).
- **Fonte única e frágil.** Sem confirmação de API JSON documentada ainda (ver §14), mudança de
  DOM ou anti-bot pode derrubar o produto sem erro fatal, só devolvendo dado velho.
- **Simulação otimista** se o slippage/latência não forem modelados com rigor — endereçado em §7,
  mas é o risco mais fácil de subestimar.
- **Sniping estruturalmente tarde** frente a bots de mempool em milissegundos — o desenho em §5
  existe para medir isso barato e matar a perna cedo, não para vencer a corrida.
- **Prompt injection** via resultado de busca influenciando decisão financeira — mitigado por
  whitelist de tokens e JSON estruturado (§6), não eliminado.
- **Conta Google de teste levar flag** por automação em horário fixo — aceitar reautenticação
  manual periódica, alertar quando a sessão morrer.
- **Overfitting disfarçado de otimização** ao escolher config vencedora sobre janela curta de
  mercado — mitigado pela exigência de ≥2 regimes no gate de validação (§10).

## 14. Perguntas em aberto

1. ~~O saldo do fomo.family é on-chain ou interno?~~ **Resolvida nesta sessão — é on-chain real**,
   ver §0 e `MemeAlpha-Vault/decisoes/ADR 007`.
2. Existe API JSON interna no fomo.family/bubblemaps, ou é preciso scraping de DOM? Muda o
   orçamento do projeto pela metade ou pelo dobro — checar DevTools/Network antes de escrever
   backend.
3. Densidade real de sinal: quantos tokens/dia atingem cruzamento claro (categoria Cruzamento) e
   quantas carteiras lucrativas geram sinal Urgente por dia? Define se a validação leva semanas ou
   meses — precisa de 48h de observação passiva.
4. Bubblemaps v2 tem acesso programático estável e a que custo?
5. Tamanho da banca fictícia inicial — precisa ser realista frente ao capital real futuro, senão
   o dimensionamento relativo (§7) mente.
6. Meta de ~100% de ganho na categoria Urgente: fica só como sugestão configurável, ou vira
   default testado desde o primeiro trade simulado?

## 15. Roadmap

> Status real (não o plano original): Fases 1 e 2 implementadas fora de ordem e em conjunto (ver
> ADR 012, ADR 016), Fase 3 (Claude Code 1x/dia + A/B + sniping Discovery/Trigger, incluindo o
> segundo sniper "Relâmpago") implementada em `backend/claude_research.py` - ver
> `MemeAlpha-Vault/decisoes/ADR 018` e `ADR 020`. Porta B do Scam Gate, segredos cifrados em
> repouso, alerta ativo (sessão morta/dado vazio/LLM falhando) e custo real do Claude Code também
> fechados - ver `MemeAlpha-Vault/decisoes/ADR 021`. Baseline duplo por trade, gate de validação
> automático (§10), `config_versions` rastreável e comparação Portfolio A vs B também fechados -
> ver `MemeAlpha-Vault/decisoes/ADR 022`; o painel de honestidade estatística e a timeline
> auditável expansível (§9) existem na versão funcional, não na versão visual ambiciosa desenhada
> (radar de consenso orbitando, curvas de equity A/B desenhadas, Snipe Hunt Board com taxa de
> acerto por fonte continuam não construídos - ver ADR 022 "o que ficou de fora"). Falta: Fase 0
> empírica completa e os gates de saída (volume de trades, dias estáveis) de todas as fases -
> ninguém foi medido ainda, só construído e operado por poucos dias.

| Fase | Entrega | Gate de saída |
|---|---|---|
| **0** | API vs. scraping (item 2), densidade de sinal 48h (item 3), auditoria de Agent-Reach/Obscura | Item 1 já resolvido nesta sessão |
| **1** | Whale Tracker + coleta bruta + Scam Gate (duas portas) + planilha de correlação, sem LLM, sem UI final, sem execução | Correlação sinal→preço existe, mesmo fraca, nas três categorias |
| **2** | Signal Score, simulação com slippage, carteiras A (as três categorias), UI funcional (Timeline + painel de honestidade) | 40+ trades limpos por categoria, pipeline estável 7 dias |
| **3** | Claude Code CLI 2x/dia, carteiras B, A/B ao vivo, snipe discovery + trigger, UI futurista completa | 100 trades por categoria, veredito sobre sinal puro / LLM / sniping |
| **4** | PRD separado de capital real | Todos os critérios do §10 |
