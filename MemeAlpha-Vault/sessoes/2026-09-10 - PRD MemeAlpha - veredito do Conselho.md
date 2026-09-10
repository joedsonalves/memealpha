---
title: PRD MemeAlpha - veredito do Conselho
data: 2026-09-10T01:02:19
modelo: anthropic/claude-opus-5
tags: [sessão, conselho]
---

# PRD MemeAlpha - veredito do Conselho

## Pergunta

> Quero que vocês desenhem, do zero e de forma independente, o PRD completo de um aplicativo
chamado MemeAlpha. Não vou dar minha própria opinião de arquitetura ou de features — só o
briefing bruto abaixo, com fatos e restrições. Cheguem ao próprio veredito de como estruturar o
produto.

## O que o app precisa fazer

Quero um aplicativo de trade de memecoins que:

1. Trackeia os "rankers" (traders de referência / baleias) do site https://fomo.family/ para ver
   quais memecoins eles estão comprando e vendendo, e cruza isso: quantos desses traders estão
   comprando um determinado token vs. quantos estão vendendo. Se muitos estiverem vendendo, é
   sinal forte de venda; se muitos estiverem comprando, é sinal forte de compra.
2. Antes de qualquer compra baseada nesse sinal, verifica se o projeto não é scam indo no site
   https://v2.bubblemaps.io/ e pesquisando o token, para ver se o padrão de holders bate com um
   projeto legítimo.
3. É integrado com o Claude Code instalado localmente: o app junta as informações necessárias e
   manda um input via CLI para o Claude Code, que faz uma pesquisa na internet sobre o que
   recebeu. Isso acontece duas vezes por dia.
4. Também faz, duas vezes por dia, uma pesquisa procurando novos tokens em lançamento para dar
   "sniping" (comprar assim que o token lança, antes de subir) — para isso é necessário descobrir
   dia de lançamento, plataforma, requisitos para participar da compra do token, e configurar o
   sinal de compra sniper no app a partir do que for descoberto.
5. O trade normal de tracking de baleia (item 1) ocorre normalmente sem intervenção da LLM, mas
   esse mesmo tracking também pode ser analisado pela LLM (é o que acontece nas pesquisas 2x/dia
   do item 3): se ela constatar que há sinal de compra, o app realiza a compra (simulada); se
   constatar sinal de venda, realiza a venda (simulada).
6. O dinheiro usado é "dinheiro de troco" — pode perder, principalmente no início, quando o app
   ainda está sujeito a muitos erros. Por isso, o app roda sobre uma banca fictícia (dinheiro
   simulado) enquanto está em desenvolvimento, para testar o grau de assertividade das decisões.
7. Preciso de logs e histórico para verificar qual foi a melhor configuração ao longo do tempo,
   assim como um histórico de caça de sniping (quais foram as melhores fontes de achados) para
   otimizar a procura por sniping.
8. Minha conta no fomo.family já está logada no navegador; caso não esteja, o bot pode fazer login
   com um Gmail configurado só para esse teste (login por botão de Google, sem senha manual) — e
   deve guardar os cookies da sessão para não precisar logar de novo a cada consulta.
9. Qualquer arquivo de credencial (cookies, sessão, chaves) não pode ser versionado em git.
10. Quero visual futurista e comportamento visual incomum. Botões úteis — vocês podem propor o que
    fizer sentido, é uma decisão de vocês.

## Restrições já definidas (não são opinião minha, são decisão já tomada — não precisam
## reconsiderar isso, só desenhar em cima)

- O tracking contínuo de baleias (item 1) precisa rodar sozinho, o tempo todo, sem depender de uma
  sessão de chat do Claude Code estar aberta — ou seja, precisa de automação própria do app (não
  pode ser "eu preciso pedir pro Claude olhar o site").
- As duas pesquisas diárias (research de portfólio e caça de sniping) precisam necessariamente do
  Claude Code com acesso à internet — para isso o próprio aplicativo pode abrir uma sessão de CLI
  elevada do Claude Code com a flag de pular confirmação de permissões (o usuário já autoriza isso
  explicitamente para essas duas tarefas, e já usa esse mesmo padrão em outros dois projetos dele).
- Stack técnica já decidida: backend em Python, frontend em TypeScript/React.
- Repositório do produto é privado, separado de qualquer ferramenta de apoio ao desenvolvimento.

## Coisas que eu (e não vocês) já observei nos dois sites, só para contexto — não é pedido de
## opinião, é o que existe lá hoje

- **fomo.family**: é um terminal de trading social. Tem uma lista de "trending tokens", um
  leaderboard de traders ranqueados por PnL (com filtros 24h/7d/30d/all), "clãs" (grupos de
  traders), e cada token tem uma página com market cap, preço, variação, volume, liquidez, número
  de holders, concentração dos top 10 holders, e principalmente: contagem de buys/sells e de
  buyers/sellers distintos numa janela recente. O próprio site permite comprar/vender o token
  (tem saldo em "cash" e posições abertas/fechadas) — ou seja, parece ter seu próprio sistema de
  saldo/carteira embutido, não é só um leitor passivo de blockchain.
- **bubblemaps.io (v2)**: ferramenta de busca de token por nome/ticker/endereço, com visualização
  de "bolhas" de holders (para ver concentração/carteiras conectadas — é a ferramenta clássica de
  detecção de rug pull / scam por concentração de supply). Suporta várias chains (incluindo a
  mesma rede "Robinhood" usada por alguns tokens do fomo.family). Tem integração via API/iFrame
  para quem quiser embutir a visualização em outro produto.
- Existe um repositório open source chamado Agent-Reach (Panniantong/agent-reach, MIT, ~79k
  stars) que dá a um agente de IA acesso via CLI a Twitter/Reddit/YouTube/GitHub/RSS/busca na web,
  pensado para ser instalado como skill do Claude Code — candidato natural para as pesquisas do
  item 3 e 4.
- Existe também um repositório chamado Obscura (h4ckf0r0day/obscura, Apache-2.0, ~26k stars),
  descrito como "navegador headless para agentes de IA e web scraping" — candidato a resolver caso
  um navegador headless comum seja bloqueado por proteção anti-bot/fingerprinting nos dois sites
  acima.
- Existe o repositório public-apis (public-apis/public-apis) como catálogo de referência de APIs
  gratuitas, incluindo uma seção grande de "Cryptocurrency".

## O que eu quero como entrega

Um PRD completo e independente para o MemeAlpha: problema e objetivo, requisitos funcionais e não
funcionais, arquitetura proposta (dentro da stack já decidida), modelo de dados/histórico proposto,
proposta de interface (features e comportamento visual, já que pedi para vocês pensarem nisso),
riscos, o que fica fora do escopo da primeira versão, e perguntas em aberto. Discordem entre vocês
onde fizer sentido — quero o veredito do Presidente no final, não uma lista neutra.

---

## Veredito — O Presidente

### MemeAlpha — PRD v1

#### Veredito em uma página

Antes do documento, as cinco decisões que tomei e que divergem do briefing literal. Elas estão incorporadas em todo o resto.

1. **A hipótese central do produto não está validada e o app precisa ser desenhado para testá-la, não para assumi-la.** "N rankers comprando = sinal de compra" é uma hipótese de trading, não um fato. Pior: o leaderboard do fomo.family é filtrado por sobrevivência (quem quebrou não aparece) e é público — o trader sabe que está sendo visto. O objetivo da v1 não é ganhar dinheiro, é **provar ou refutar esse sinal com rigor estatístico**. Se o app não responder isso com número, ele fracassou mesmo com UI linda.

2. **Descoberta ≠ gatilho, no sniping.** A restrição que você já fechou é que *a pesquisa* precisa do Claude Code 2x/dia. Ela não diz que *a compra* acontece 2x/dia. Comprar num ciclo de 12h um token que se decide em blocos é categoricamente a atividade errada. Então: a rotina 2x/dia **descobre e configura regras declarativas de gatilho**; um listener contínuo e barato executa a compra simulada quando o evento acontece. E medimos a latência real, honestamente, para saber se essa perna do produto tem qualquer chance antes de sonhar com capital real.

3. **Bubblemaps não detecta scam — detecta concentração.** Um token pode ter bolhas lindas e ser honeypot, ter sell tax de 99% ou LP destravada. E em token recém-lançado (justamente o alvo do sniping) não existe histórico de holders para ler, ou o que existe é bundle de wallets do deployer simulando distribuição. O Scam Gate precisa de uma segunda porta de verificação de contrato, e o resultado precisa ser de três estados, nunca binário.

4. **Mantenho a execução 100% autônoma na simulação** — contra a sugestão de colocar humano no loop desde já. Humano confirmando trade simulado contamina o dataset e destrói a única coisa que a v1 existe para medir: a qualidade da decisão automática. O humano entra no loop exatamente **no momento da transição para dinheiro real**, e não antes.

5. **Sobre capital real, explicitamente:** a v1 inteira é banca fictícia. Não existe chave privada no sistema, não existe `--live=true`. "Dinheiro de troco" ainda é dinheiro real, e o modo real é **outro PRD**, com custódia de chave, host separado, e limite de perda diária hard-coded. O gate de saída da simulação está definido na seção 8 e precisa ser aceito **antes** de você ver qualquer resultado — senão vira racionalização pós-fato.

---

#### 1. Problema e objetivo

**Problema.** Decisões de compra/venda de memecoin hoje dependem de inspeção manual de dois sites e de memória de curto prazo. Não há registro estruturado de *por que* uma entrada foi feita, nem forma de medir se seguir os rankers do fomo.family tem edge real ou é eco correlacionado de gente lendo a mesma tela.

**Objetivo v1.** Um motor de decisão instrumentado que opera sozinho em banca fictícia e produz, em ≤60 dias, uma resposta numérica para três perguntas:
- O Signal Score de whale-tracking supera baselines cegos?
- A camada de LLM 2x/dia melhora ou piora a decisão do score puro?
- A descoberta de sniping 2x/dia chega cedo o bastante para ser executável?

**Não-objetivo v1.** Lucro. Capital real. Competir em latência com bots de mempool.

---

#### 2. Fase 0 — gate antes de escrever backend (3 a 5 dias)

Isto vem antes de qualquer arquitetura. Três respostas mudam o orçamento do projeto em ordens de grandeza:

**F0.1 — DevTools no fomo.family.** Abra Network → XHR/Fetch, navegue por trending, leaderboard e página de token. Anote endpoints, formato (JSON limpo ou HTML), e se funcionam em aba anônima. Se existir API JSON interna, o produto é "cliente leve" (dias). Se for DOM puro atrás de anti-bot, é "engenharia de scraping resiliente" (semanas, com manutenção recorrente). **Nenhuma linha de backend antes disso.**

**F0.2 — O saldo do fomo.family é on-chain ou interno?** Se os rankers estão movimentando dinheiro simulado dentro do próprio site, o PnL do leaderboard mede quem teve sorte numa simulação e o item 1 do briefing perde a base. Isso é verificável: pegue um trade visível de um ranker e tente encontrá-lo no explorer da chain. **É a pergunta mais importante do projeto inteiro.**

**F0.3 — Densidade de sinal.** Observe 48h e conte: quantos tokens/dia atingem um cruzamento claro (≥4 rankers distintos do mesmo lado)? Se forem 5–10/dia, os 100 trades necessários para validação saem em ~2–3 semanas. Se forem 1–2/dia, são 3 meses. Isso define o cronograma real, e é medição, não estimativa.

**F0.4 — Bubblemaps.** Confirmar se a API/iFrame é acessível, com que rate limit e custo, e se cobre a chain "Robinhood".

**F0.5 — Auditoria das dependências.** Ler o código de Agent-Reach e Obscura antes de instalar. Eles vão conviver com cookies de uma conta que compra e vende. Estrelas no GitHub não são auditoria de segurança. Uma tarde.

Saída da Fase 0: um documento de 1 página com essas 5 respostas + planilha de 48h. Se F0.2 mostrar que o leaderboard é paper trading, **pare e reformule a tese** antes de construir.

---

#### 3. Requisitos funcionais

##### RF1 — Whale Tracker (daemon contínuo, sem LLM)
Processo Python independente, roda 24/7, sobrevive a queda do resto do sistema. Poll a cada 60–120s (ajustável) de: leaderboard, posições/ações dos rankers, e por token em radar: price, liquidez, holders, top10%, buys/sells, buyers/sellers distintos.

Grava **sempre o dado bruto**, mesmo quando não há trade. Esse é o dataset que vai provar ou matar o produto, e ele só é reprocessável com pesos diferentes se o cru estiver lá.

##### RF2 — Signal Score (não é contagem simples)
Contar "8 comprando vs 2 vendendo" trata 8 pessoas lendo a mesma trending list como 8 evidências independentes. Não são. Fórmula v1:

```
score = Σᵢ (dirᵢ × wᵢ × decay(Δtᵢ) × indepᵢ) / Σᵢ (wᵢ × indepᵢ)

dirᵢ    = +1 compra, −1 venda
decay   = exp(−Δt / τ),  τ = 30 min
indepᵢ  = 1 / √(tamanho do cluster correlacionado do ranker i)
          v1: clã declarado como proxy; v2: clusterização empírica por co-movimento
wᵢ      = 1.0 flat na v1
```

**Deliberadamente não pondero por PnL do ranker na v1.** Isso importaria viés de sobrevivência direto para dentro do score. Ponderar por rank entra como `config_version` alternativa e é comparado com dado, não adotado por intuição.

**Gates duros antes de qualquer sinal virar trade:**
- Liquidez do token ≥ $25k (abaixo disso, o trade não é executável de forma realista nem por você nem pelo ranker que você copia)
- Mínimo de 4 rankers distintos com `indep` somado ≥ 3.0
- Threshold de compra: `score ≥ +0.60` · venda: `score ≤ −0.50`
- Saídas independentes do score: stop −35%, take-profit +80%, time-stop 48h

##### RF3 — Scam Gate (três estados, duas portas)
Executado antes de toda ordem simulada:

- **Porta A — Bubblemaps:** top10 concentration, presença de clusters de wallets conectadas.
- **Porta B — Contrato:** honeypot check, sell tax, mint authority, LP lock/burn. Via API pública de honeypot-check. **Sem essa porta o gate é teatro de segurança**, porque cobre o modo de rug menos comum e ignora os mais frequentes.

Saída: `CLEAN` / `SUSPECT (com motivo)` / `BLOCKED`. Binário mente sobre uma certeza que não existe.

**RF2.1 obrigatório:** todo token **rejeitado** pelo gate continua sendo trackeado por 7 dias e seu resultado é logado. Sem isso é impossível saber se o filtro está barrando projetos legítimos (falso positivo) ou deixando passar rugs (falso negativo) — e sem essa medição, "verificar se não é scam" não é um controle, é uma crença.

Em token com <6h de vida, o Scam Gate reporta explicitamente `INSUFFICIENT_HISTORY` e o Bubblemaps não conta como evidência a favor.

##### RF4 — Motor de simulação com slippage
A banca é fictícia, o preenchimento não pode ser. Fill simulado em:

```
impacto ≈ tamanho_ordem / (2 × liquidez_pool)
preço_fill = preço(t_sinal + latência_real_medida) × (1 + impacto) + taxa (0,3–1%)
```

Tamanho da ordem é **percentual da liquidez do pool (teto 1%) e da banca (teto 5%)**, nunca valor fixo. Isso é barato agora e é a única forma de o número da simulação sobreviver ao primeiro dólar real.

##### RF5 — Research de Portfólio (Claude Code CLI, 2x/dia)
Job agendado, processo separado. Monta payload com posições abertas + tokens em radar, chama `claude` com skip-permissions e Agent-Reach como skill.

Regras não negociáveis:
- A LLM devolve **JSON estruturado** (`{token, ação, confiança, justificativa, fontes}`), nunca comando de execução direta.
- A LLM só pode opinar sobre tokens **já presentes no radar do RF1**. Whitelist. Isso fecha o vetor de prompt injection: uma página maliciosa nos resultados de busca não consegue introduzir um token novo na carteira.
- O output passa pelo mesmo Scam Gate e pelos mesmos gates de liquidez do RF2.
- Prompt exato e resposta bruta são persistidos.

**A/B obrigatório:** o sistema roda duas carteiras simuladas em paralelo, sobre os mesmos sinais — `A: score puro` e `B: score + LLM`. Sem isso você nunca vai saber se a LLM está ajudando ou atrapalhando, e é a pergunta mais cara de responder depois.

##### RF6 — Snipe Discovery (Claude Code CLI, 2x/dia) + Snipe Trigger (contínuo)
Separados por desenho:

- **Discovery (2x/dia, LLM):** encontra plataformas de lançamento, calendário, requisitos de participação, contrato/pool esperado. Produz `snipe_targets` com **regra declarativa de gatilho**, não com ordem de compra. Loga a fonte da descoberta (query, skill, plataforma) — é o que permite otimizar a caça depois, conforme item 7 do briefing.
- **Trigger (contínuo, determinístico):** listener leve que faz polling agressivo do evento de criação de pool / abertura de negociação para os alvos registrados. Quando dispara, executa compra **simulada** com Scam Gate em modo `INSUFFICIENT_HISTORY` e tamanho reduzido (teto 1% da banca).

**Instrumentação honesta:** cada snipe simulado registra `Δt` entre o evento de liquidez e o fill, e quanto do movimento de preço já tinha acontecido nesse intervalo. Se a mediana mostrar que 70% do pump já passou quando o app age, esse é o veredito da perna de sniping — e é dado, não opinião.

##### RF7 — Sessão e credenciais
Playwright com `storage_state` persistido. Primeiro login em modo **headful** (login social costuma travar em headless), reaproveitando cookies do navegador se já logado. Renovação de sessão é tarefa recorrente, não evento único.

- Segredos em `~/.memealpha/secrets/`, **fora da árvore do projeto**, cifrados em repouso. `.gitignore` no primeiro commit — histórico de git guarda o que você apagar depois.
- **Alerta ativo obrigatório** quando a sessão morre, quando o coletor retorna dado vazio 3 ciclos seguidos, ou quando um ciclo de LLM falha. O modo de falha mais provável deste sistema não é crash — é rodar "normalmente" devolvendo lixo por dias sem ninguém notar.
- Obscura fica como **fallback** para o caso de bloqueio por fingerprinting, não como default. Não herde a complexidade antes de precisar dela.

##### RF8 — Histórico versionado
Toda decisão carrega `config_version_id`. Sem isso, "qual foi a melhor configuração ao longo do tempo" é impossível de responder com rigor. Todo peso e threshold é reaplicável retroativamente sobre o log bruto.

---

#### 4. Requisitos não funcionais

- **Isolamento:** tracker, research orchestrator e snipe listener são processos separados. Timeout ou crash do Claude Code CLI não pode parar o tracking.
- **Ciclo de coleta < 50% do intervalo de poll**, senão empilha.
- **Nenhuma chave privada em nenhum host que rode Claude Code com skip-permissions.** Vale para hoje (onde não há chave) e é regra permanente.
- **Redação de segredos em logs.**
- **Reprodutibilidade:** dado bruto persistido separado do score calculado.
- **Custo:** logar tokens gastos por rodada de LLM desde o dia 1. Estimativa inicial de US$3–6 por rodada completa → **US$90–200/mês**. Monitore antes de virar surpresa na fatura.
- **Uptime:** o tracking 24/7 num notebook que dorme não é 24/7. Decida VPS antes da primeira linha de deploy (ver perguntas em aberto).

---

#### 5. Arquitetura

```
┌──────────────────────────────────────────────────────────┐
│ Frontend React/TS — dashboard, replay, config, histórico  │
└─────────────────────────┬────────────────────────────────┘
                          │ REST + WebSocket
┌─────────────────────────▼────────────────────────────────┐
│ API (FastAPI)                                             │
└───┬──────────────┬──────────────┬──────────────┬─────────┘
    │              │              │              │
┌───▼────────┐ ┌───▼────────┐ ┌───▼─────────┐ ┌──▼────────┐
│ Whale      │ │ Scam Gate  │ │ Simulation  │ │ Session   │
│ Tracker    │ │ A: bubble  │ │ Engine      │ │ Manager   │
│ (daemon    │ │ B: contrato│ │ slippage +  │ │ cookies,  │
│  24/7)     │ │ 3 estados  │ │ sizing rel. │ │ refresh,  │
│ SignalSource│ └────────────┘ └─────────────┘ │ alertas   │
│ (interface) │                                 └───────────┘
└───┬────────┘
    │
┌───▼───────────────────┐   ┌──────────────────────────────┐
│ Decision Engine        │   │ Snipe Trigger Listener        │
│ carteira A (score)     │◄──┤ (contínuo, determinístico,    │
│ carteira B (score+LLM) │   │  consome snipe_targets)       │
└───┬───────────────────┘   └──────────────▲───────────────┘
    │                                        │ regras declarativas
    │                        ┌───────────────┴───────────────┐
    │                        │ Research Orchestrator (cron)   │
    │                        │ 2x/dia → claude CLI            │
    │                        │ --dangerously-skip-permissions │
    │                        │ + Agent-Reach                  │
    │                        │ → JSON estruturado, whitelisted│
    │                        └────────────────────────────────┘
    ▼
┌────────────────────────────────────────────┐
│ Postgres — raw snapshots, signals, scam    │
│ checks, decisions, executions, research,   │
│ snipe_targets, config_versions             │
└────────────────────────────────────────────┘
```

**Costuras baratas que deixo prontas** (custam horas agora, semanas depois): interface `SignalSource` mesmo com uma fonte só; `chain_id` obrigatório em `tokens`; position sizing relativo; `config_version_id` em tudo.

**Costuras que recuso na v1**, apesar de terem sido defendidas: adapters de execução multi-chain, barramento de eventos pub/sub, TWAP/anti-sandwich, schema pensado para produto B2B de dados. Isso é engenharia especulativa em cima de uma hipótese ainda não validada. Se o sinal for real, você adiciona; se não for, você economizou o trimestre.

---

#### 6. Modelo de dados

```sql
sources(id, name, type, auth_status, last_success_at)
rankers(id, source_id, external_handle, clan_id, first_seen_at)
tokens(id, chain_id, contract_address, symbol, launched_at, first_seen_at)

token_snapshots(id, token_id, ts, price, liquidity, mcap, holders,
                top10_concentration, buy_count, sell_count,
                distinct_buyers, distinct_sellers, raw_json)

ranker_actions(id, ranker_id, token_id, action, ts, size_estimate, is_onchain_confirmed)

signal_scores(id, token_id, ts, raw_count_buy, raw_count_sell,
              weighted_score, independence_sum, config_version_id)

scam_checks(id, token_id, ts, bubblemaps_json, top10_pct, cluster_flag,
            contract_honeypot, sell_tax_pct, lp_locked, verdict,
            insufficient_history, decision_effect)   -- inclui os SKIPADOS

research_runs(id, ts, run_type, prompt_sent, raw_response,
              structured_output, tokens_referenced, cost_usd, status)

snipe_targets(id, token_name, platform, expected_launch_ts, requirements_json,
              trigger_rule_json, discovery_source, discovery_run_id, outcome)

decisions(id, token_id, action, portfolio[A|B], triggered_by[score|llm|stop|timeout],
          score_at_decision, scam_check_id, research_run_id, config_version_id, ts)

executions(id, decision_id, ts_signal, ts_fill, latency_ms, size_usd,
           pct_of_liquidity, modeled_slippage, fill_price, exit_price,
           pnl, max_drawdown_during, is_simulated)

baselines(id, decision_id, buyhold_same_token_pnl, random_basket_pnl, window)

config_versions(id, name, weights_json, thresholds_json, active_from, active_to, notes)
```

As tabelas `scam_checks` (com os skipados), `baselines` e `config_versions` são as três que a maioria dos projetos deste tipo esquece, e são exatamente as que tornam o item 7 do seu briefing respondível.

---

#### 7. Interface

Visual futurista, sim — mas cada comportamento incomum tem função. Decorar antes de validar é investir na embalagem de um produto que ainda não existe, então a UI completa entra na Fase 2; na Fase 1, tabela funcional basta.

**Tela principal — Consensus Radar.** Radar circular onde cada ranker é um ponto orbitando o token; pontos do mesmo cluster correlacionado são conectados por linha e visualmente colapsam num nó único conforme a correlação sobe. Isso torna literal e imediato o insight mais importante do produto: 8 rankers correlacionados **parecem** consenso e **são** uma opinião.

**Replay Deck.** Sliders de peso, τ de decaimento e thresholds. Arraste e o PnL histórico da carteira simulada se recalcula ao vivo sobre o dado bruto já coletado. Botão "Congelar" cria um `config_version` nomeado para comparação A/B/C. Este é o coração do item 7.

**Split-screen A vs B.** Duas curvas de equity lado a lado o tempo todo, `score puro` vs `score + LLM`. Se elas convergirem, a LLM não está agregando e você economiza US$150/mês.

**Scam Gate como selo tri-estado.** Verde `CLEAN` / âmbar `SUSPECT` com o motivo textual visível / vermelho `BLOCKED`. Em token novo, o selo pisca `INSUFFICIENT HISTORY` e o app recusa mostrar verde — a ausência de dado nunca é renderizada como aprovação.

**Decision Timeline auditável.** Cada trade clicável expande para: score no instante, quem eram os rankers, scam check bruto, prompt exato enviado à LLM, resposta crua, latência sinal→fill, slippage modelado, e as duas baselines. Sem isso o histórico é decorativo.

**Snipe Hunt Board.** Alvos rankeados por fonte de descoberta, com win-rate por fonte. Responde "de onde vêm os melhores achados" com dado.

**Painel de honestidade estatística.** Em vez de "94% de acerto", o header mostra permanentemente: `N=37 trades · 12 dias · 1 regime de mercado · SEM VALIDADE ESTATÍSTICA (mín. 100)`. A barra só fica verde quando os critérios da seção 8 forem atingidos. Este é o botão que não existe em nenhum bot de trading e que é o mais útil de todos.

**Botões de controle:** Kill Switch global (para tudo, encerra posições simuladas), Pause por fonte, Forçar research agora, Reprocessar histórico com config atual, Exportar dataset.

---

#### 8. Critérios de validação (o gate para dinheiro real)

Definidos **agora**, antes de rodar. Se você renegociar isso depois de ver os resultados, o critério vira racionalização.

**Amostra mínima:** 100 trades simulados fechados, cobrindo ≥2 condições de mercado distintas (memecoin em expansão e em contração). Abaixo disso, qualquer PnL é ruído.

**Baseline duplo obrigatório por trade:** (a) buy-and-hold do mesmo token pela mesma janela; (b) cesta aleatória de 5 tokens trending do mesmo dia. Se o bot não bate consistentemente os dois, ele não tem valor incremental — está surfando a mesma volatilidade que uma aposta aleatória captaria.

**Métricas rastreadas por `config_version`:** PnL líquido pós-slippage, win-rate, Sharpe, **max drawdown** (PnL positivo com −80% no meio é uma config que quebra banca real), latência mediana sinal→fill, e falso-positivo/falso-negativo do Scam Gate.

**Falsificação automática:** se em N≥100 o Sharpe simulado não for consistentemente >0 em múltiplas janelas e o PnL não superar ambas as baselines, o app **desabilita sozinho** a execução baseada no sinal e volta a modo somente-log. Escrito no código, não no seu julgamento.

**Gate para capital real (todos, simultaneamente):**
1. ≥100 trades fechados em ≥2 regimes ✓
2. Bate ambas as baselines com margem ≥ 20% ✓
3. Max drawdown simulado ≤ 30% ✓
4. Slippage modelado validado contra ≥10 execuções reais de tamanho mínimo ✓
5. Zero falso-negativo catastrófico do Scam Gate (rug que passou como CLEAN) nos últimos 30 dias ✓
6. Confirmação humana obrigatória por trade nas primeiras 4 semanas de capital real ✓
7. Chave privada em host separado, sem Claude Code, com limite de perda diária hard-coded ✓

Faltando qualquer um: continua simulado. E o modo real é um PRD novo, não uma flag.

---

#### 9. Riscos

**Alto — o sinal pode ser o próprio pump.** Leaderboard público de PnL cria incentivo para sinalizar compra e vender na força que a sinalização gera. Se o MemeAlpha funcionar bem, ele vira liquidez de saída previsível para exatamente quem ele copia — e o site já modela clãs nativamente, o que torna a coordenação trivial. Mitigação parcial: peso de independência, medição de correlação empírica entre rankers, e logar "tempo desde o primeiro sinal até a ação" para detectar se você está sempre chegando depois.

**Alto — fonte única e frágil.** Sem API documentada, mudança de DOM ou anti-bot derruba o produto inteiro sem erro fatal, apenas devolvendo dado velho. Mitigação: alerta ativo de dado vazio, cruzamento de preço com uma API cripto pública independente, `SignalSource` plugável.

**Alto — simulação otimista.** Sem slippage por liquidez e sem penalidade de latência, os 100 trades validam um bot que não existe. Endereçado no RF4, mas é o risco que mais gente subestima.

**Médio-alto — sniping estruturalmente tarde.** Bots de mempool operam em milissegundos. Mesmo com o listener contínuo, é provável que a mediana mostre que a maior parte do movimento já ocorreu. O desenho aqui é feito para **medir isso barato e matar a perna cedo** se for o caso, não para vencer a corrida.

**Médio — prompt injection.** Uma página maliciosa nos resultados de busca influenciando uma decisão financeira via LLM com skip-permissions. Mitigado por whitelist de tokens, output em JSON estruturado, e Scam Gate a jusante. Não eliminado.

**Médio — flag na conta Google.** Login social automatizado em horário fixo é o padrão que os detectores procuram. Conta descartável é a decisão certa; adicione alerta de sessão morta e aceite reautenticação manual periódica.

**Médio — overfitting disfarçado de otimização.** Escolher a config vencedora sobre 3 semanas do mesmo regime é ajuste de curva. Mitigado pela exigência de 2 regimes e pelo painel de honestidade estatística.

**Baixo-médio — ToS.** Scraping autenticado pode violar termos e custar o acesso à fonte primária.

---

#### 10. Fora de escopo da v1

- **Execução real on-chain e custódia de chave privada.** Outro PRD.
- Ponderação do Signal Score por PnL do ranker (entra como `config_version` alternativa, não como default).
- Otimização automática de pesos (ML/bayesiana) — sem dado suficiente, isso overfita ruído.
- Fontes de sinal além do fomo.family — interface pronta, plug adiado.
- Chains além da usada hoje — `chain_id` no schema, adapters adiados.
- Mempool watching / MEV / Jito bundles / TWAP.
- Produto B2B em cima do histórico.
- Barramento de eventos e escalabilidade horizontal.

---

#### 11. Perguntas em aberto

1. **O saldo/PnL do fomo.family é on-chain real ou interno ao site?** Bloqueia tudo. Resolve-se em 1h cruzando um trade visível com o explorer.
2. Quantos tokens/dia produzem sinal cruzado claro? Define se a validação leva 3 semanas ou 3 meses. 48h de observação passiva.
3. Bubblemaps v2 tem acesso programático estável e a que custo, ou é scraping de UI?
4. Existe API JSON interna no fomo.family? (F0.1 — muda o orçamento do projeto pela metade ou pelo dobro.)
5. Você aceita rodar VPS 24/7, ou o tracking depende do notebook estar ligado? Muda "app local" para "serviço", e é decisão de arquitetura de deploy.
6. Dá para medir se algum ranker é wallet correlacionada ao deployer dos tokens que ele promove? Sem isso, o painel de correlação é meia-solução.
7. Qual o tamanho da banca fictícia inicial? Precisa ser realista em relação ao capital real futuro, senão o sizing relativo mente.

---

#### 12. Roadmap

| Fase | Duração | Entrega | Gate de saída |
|---|---|---|---|
| **0** | 3–5 dias | 5 respostas + planilha de 48h | F0.2 confirma sinal on-chain real |
| **1** | 2–3 sem | Tracker + coleta bruta + Scam Gate + planilha de correlação. Sem LLM, sem UI bonita, sem execução | Correlação sinal→preço existe, mesmo fraca |
| **2** | 3–4 sem | Signal Score, simulação com slippage, carteira A, UI funcional (Replay + Timeline + painel de honestidade) | 40+ trades limpos, pipeline estável 7 dias |
| **3** | 3–4 sem | Claude Code CLI 2x/dia, carteira B, A/B ao vivo, snipe discovery + trigger listener, UI futurista completa | 100 trades, veredito sobre score / LLM / sniping |
| **4** | — | PRD separado de capital real | Todos os 7 critérios da seção 8 |

---

**O que ainda não sei e o que resolveria.** A viabilidade inteira do MemeAlpha depende de duas medições que ninguém neste conselho tem e que você consegue em menos de uma semana sem escrever backend: se o fomo.family movimenta dinheiro real ou paper, e quantos sinais cruzados por dia ele produz. Tudo neste PRD é robusto o suficiente para sobreviver às duas respostas — mas se a primeira vier "paper", a tese muda de "copiar smart money" para "detectar hype social precoce", e vale reabrir a seção 1 antes de codar.

---

## Ranking agregado

Posição média nas avaliações cruzadas; menor é melhor.

| # | Conselheiro | Média | Votos |
|---|---|---|---|
| 1 | [[O Especialista em Dados]] | 2.4 | 5 |
| 2 | [[O Pensador de Primeiros Princípios]] | 2.6 | 5 |
| 3 | [[O Executor Prático]] | 2.8 | 5 |
| 4 | [[O Contrariador]] | 3.0 | 5 |
| 5 | [[O Expansionista]] | 4.2 | 5 |

---

## Etapa 1 — Respostas independentes

### [[O Contrariador]] — Advogado do Diabo

##### Antes de discutir arquitetura: a premissa central está furada

O pedido trata "quantos rankers estão comprando vs. vendendo" como um proxy de convicção de mercado. Não é. É um proxy de **comportamento de traders que sabem que estão sendo observados publicamente num leaderboard de PnL**. fomo.family é um terminal social — ranking, clãs, visibilidade pública. Isso não é sinal orgânico, é sinal performático. Traders de topo em leaderboards de curto prazo (24h/7d) chegam lá por variância (poucos trades grandes que deram certo), não por skill replicável — e mesmo os que têm skill real têm incentivo a **sinalizar compra publicamente e vender na força que essa sinalização gera**, porque agora eles têm audiência. Vocês não estão construindo um detector de convicção. Estão construindo um seguidor de isca.

Segundo furo: o próprio usuário observou que fomo.family tem "cash" e posições — ou seja, pode ser (parcial ou totalmente) um ambiente de paper trading social. Se os rankers estão arriscando dinheiro de mentira também, o PnL do leaderboard mede nada além de quem teve sorte numa simulação. Isso precisa ser verificado ANTES de qualquer linha de código, não depois — porque se for esse o caso, todo o item 1 desmorona, não é uma feature imperfeita, é um sinal vazio.

##### Modos de falha concretos, em ordem de quando vão aparecer

**Dia 1-3: scraping quebra.** Nenhum dos dois sites tem API pública documentada no briefing. fomo.family e bubblemaps v2 são alvos clássicos de anti-bot (Cloudflare, fingerprinting, rate limit por IP). Vocês vão precisar do Obscura (headless) desde o início, não como plano B. E mesmo com headless bom, mudança de classe CSS ou de estrutura de DOM num redesign do site quebra o scraper sem aviso nenhum — e como o pipeline roda autônomo, o app vai continuar "funcionando" (sem erro fatal) mas devolvendo dado velho, zero ou lixo, e ninguém vai notar até revisar o log.

**Semana 1: a conta Google leva flag.** Login por botão Google + guarda de cookie de sessão + acesso 2x/dia num horário fixo, com headless browser, é exatamente o padrão que sistemas de detecção de bot da Google e do próprio fomo.family foram desenhados pra pegar. Quando (não se) isso acontecer, a sessão cai, o app não consegue reautenticar sozinho porque login por botão Google frequentemente pede verificação adicional (device novo, captcha, "foi você?"), e o pipeline trava silenciosamente. Não existe no briefing um plano de alerta pra "sessão morreu" — precisa existir, senão vocês só descobrem quando olham os logs dias depois e vêem que não houve trade nenhum.

**Semana 1-2: a checagem de scam do item 2 é inútil justamente onde mais importa — sniping.** Bubblemaps mostra padrão de holders baseado em histórico de transações. Um token recém-lançado (que é exatamente o alvo do item 4) tem minutos ou horas de histórico — não há padrão nenhum pra ler ainda, ou pior, o padrão visível é artificial: bundle de wallets do próprio deployer comprando em bloco no bloco de lançamento pra simular distribuição orgânica, técnica padrão de rug pull moderno. O item 2 protege bem contra comprar um token estabelecido com 1 baleia segurando 40%. Não protege em nada contra o caso de uso do item 4. Vocês estão usando o cinto de segurança errado pro acidente errado.

**Contradição estrutural entre item 3/4 (2x/dia) e o próprio conceito de sniping.** Sniping de memecoin se decide em blocos, não em ciclos de 12 horas. "Pesquisar 2x/dia tokens em lançamento e configurar o sinal sniper" descobre lançamentos que ou (a) já mudaram de data/plataforma quando o app for agir, ou (b) já foram sniped por bots reais de MEV que monitoram mempool em tempo real, no primeiro bloco após a liquidez ser adicionada — os mesmos bots, aliás, que geram o "volume orgânico" inicial que o item 2 tentaria validar. O usuário está pedindo pra competir em latência com bots que operam em milissegundos usando uma pesquisa assistida por LLM que roda de manhã e à noite. Isso não é uma feature imperfeita — é categoricamente a atividade errada pra esse tooling.

**Latência sinal→execução no tracking de baleias.** Mesmo sem sniping: "muitos rankers vendendo" só vira ação de venda quando a análise 2x/dia rodar. Num memecoin, um dump de 30% acontece em minutos. Se o sinal de venda é processado 6-10 horas depois do movimento real, o app está vendendo depois que o preço já caiu — a decisão "correta" (do ponto de vista do sinal) chega tarde o suficiente pra ser inútil ou pra confirmar uma perda que já ocorreu, e isso vai aparecer bonito no backtest de PnL fictício porque o backtest não pune a latência com o mesmo rigor que o mercado real puniria.

**Mais tarde, quando aparecer um histórico de "boa taxa de acerto": overfitting disfarçado de otimização.** O item 7 pede logs pra achar "a melhor configuração ao longo do tempo". Rodando múltiplas configs sobre a mesma janela curta de mercado (algumas semanas de banca fictícia) e escolhendo a vencedora é ajuste de curva num regime específico — provavelmente um regime de mercado altista de memecoin, porque é quando dá vontade de construir esse app. Quando o regime mudar (memecoin season esfria, liquidez seca), a config "vencedora" quebra, e o usuário vai atribuir a queda a "bug" em vez de reconhecer que nunca houve edge, só sorte de período.

##### Riscos ocultos que só aparecem com dinheiro real

- **A arquitetura de execução autônoma (LLM decide → app compra/vende) não tem circuit breaker desenhado.** Hoje é simulado, mas se o pipeline de decisão→execução for o mesmo quando trocar pra dinheiro real, o primeiro dia em produção real vai ser o primeiro dia em que uma decisão de LLM sem revisão humana move dinheiro de verdade, com a mesma confiança de "94% de acerto" calculada sobre 3 semanas de banca fictícia sem custo real de slippage, taxa de gas, ou fila de mempool.
- **Slippage e liquidez não existem na simulação e existem, brutalmente, em memecoin real.** Um "sinal forte de compra" processado 2x/dia pode indicar um token cujo book já secou quando a ordem simulada "executaria" — a simulação, se não modelar profundidade de liquidez real no momento exato, vai reportar PnL fictício otimista que nunca vai se replicar com saída real.
- **`--dangerously-skip-permissions` num agente que roda scraping + decisão de compra automatizada**, mesmo que o usuário já use esse padrão em outros dois projetos, é uma superfície de risco diferente aqui porque o output da pesquisa alimenta uma decisão financeira, não um relatório informativo. Um resultado de pesquisa contaminado (prompt injection via página maliciosa que o Claude Code "pesquisa" na internet, por exemplo um site fake genuinamente inserido no resultado de busca) pode influenciar a decisão de compra sem qualquer camada de sanity-check no meio.
- **Cookies de sessão guardados fora do git (correto) mas onde exatamente?** Não versionar é necessário mas não suficiente — precisa de storage cifrado local com controle de acesso, senão "não vai pro git" só resolve metade do problema; a outra metade é "não fica em texto puro no disco de uma máquina que também roda outras coisas".

##### Quem perde se isso der certo

Se o MemeAlpha realmente funcionar bem o suficiente pra ser lucrativo seguindo rankers específicos do fomo.family, o efeito de segunda ordem é: **os rankers, ou o próprio fomo.family, eventualmente notam padrão de copy-trading em volume ao redor dos movimentos dos top do leaderboard.** Isso é publicamente visível — leaderboard de PnL é dado aberto. Um ranker esperto (ou um grupo de clã coordenado, que o site já modela nativamente com a feature de "clãs") aprende rápido que pode comprar um token ilíquido, deixar o exército de copy-bots empurrar o preço atrás dele, e vender no pico que o próprio bot ajudou a criar. O MemeAlpha, nesse cenário, não é um seguidor de smart money — é a liquidez de saída disfarçada de sinal de convicção. Quanto mais eficiente o app for em reagir rápido ao sinal, mais previsível e explorável ele fica pra quem está do outro lado.

##### O que sobrevive à crítica

Uma versão mais defensável existe, mas é mais modesta que o briefing:

1. **Cortar sniping (item 4) do escopo de v1 inteiramente.** A infraestrutura de latência necessária pra sniping real não é "pesquisa 2x/dia" — é monitoramento de mempool/criação de pool em tempo real, e isso é outro produto, com outros riscos (MEV, front-running, gas wars). Misturar isso com um app de whale-tracking baseado em ciclos de 12h é diluir foco em duas competências que exigem arquiteturas opostas.
2. **Tracking de baleias + checagem bubblemaps viram um dashboard de alerta, não um executor automático — mesmo em simulação.** O humano aperta "comprar (simulado)" depois de ver o sinal e o bubblemap. Isso preserva o valor de agregação de informação (que é genuinamente útil) sem fingir que a decisão automática de compra tem qualidade suficiente pra rodar sem review, nem em teste.
3. **Nunca usar uma única fonte pro sinal de compra.** Cruzar o dado do fomo.family com pelo menos uma leitura on-chain direta (holders reais via RPC/scan da chain, não via terminal social) evita que "sinal forte de compra" seja só o reflexo do próprio sandbox social do site.
4. **Tratar a taxa de acerto da banca fictícia como não-significativa até um mínimo de amostra e de regimes de mercado diferentes**, com isso explícito na interface — não como "94% de acerto", mas como "N trades simulados em M dias, sem cobertura de slippage real, sem validade estatística confirmada".

Essa versão entrega 60% do valor original com uma fração do risco de queimar a banca (fictícia ou não) em latência, scam de última hora ou manipulação de sinal — e não promete resolver sniping, que este design não tem como resolver de verdade.

### [[O Pensador de Primeiros Princípios]] — Desconstrução lógica

#### MemeAlpha — Reconstrução a partir de Primeiros Princípios

Antes de desenhar qualquer feature, preciso separar o que é **lei** do que é **hábito herdado do briefing**. Boa parte do pedido original mistura os dois, e se eu desenhar em cima do hábito, construo um produto que parece rigoroso mas é só teatro de dados.

##### 1. O que é verdade aqui, e o que é convenção

**Verdades reais (economia/matemática, não negociáveis):**

- Liquidez de pool nos primeiros blocos de um lançamento é uma fração pequena da liquidez "madura". Slippage de 30–80% no primeiro minuto é normal, não exceção. Qualquer simulação que não modele isso está simulando um mercado que não existe.
- Correlação de comportamento entre agentes que **leem a mesma fonte de dados** não é informação independente. Se 8 dos 10 "top rankers" do fomo.family compram um token, isso pode significar 8 convicções independentes — ou pode significar 8 pessoas olhando o mesmo trending list e reagindo ao mesmo estímulo, inclusive um estímulo criado por wallets do próprio deployer rotacionando saldo para simular tração ("wash trading" ranqueado). Contar "quantos compram" sem medir a independência estatística entre eles é medir eco, não sinal.
- Concentração de supply é condição necessária, não suficiente, para descartar scam. Um token pode ter distribuição de holders perfeita e ainda ser: honeypot de contrato (não dá pra vender), taxa de venda de 99%, ou liquidez destravada e removível a qualquer momento pelo deployer. Bubblemaps não vê nada disso — ele vê carteiras, não o contrato nem o LP lock.
- Velocidade de informação é vantagem competitiva **apenas** quando você age antes de quem gerou o sinal. Ler o mesmo terminal público que os outros 500 usuários do fomo.family leem, com um delay de scraping, não é vantagem de velocidade — é você chegando depois dos rankers, que já chegaram depois do movimento de preço que os colocou no leaderboard.

**Convenções herdadas que estão disfarçadas de requisito no briefing:**

- "Duas pesquisas por dia" para sniping. Isso não é uma decisão técnica, é um hábito de cron job importado de outro domínio (research de portfólio, isso sim cabe em 2x/dia). Lançamento de token com sniping tem janela de oportunidade em **minutos**, não em uma janela de 12h. Rodar a descoberta de plataformas/mecânicas 2x/dia é correto; usar essa mesma cadência como *gatilho de compra* sniper é uma contradição estrutural que precisa ser corrigida no PRD, não preservada por educação.
- Usar um "agente de IA para navegador" (Obscura) por padrão. Extrair DOM de uma página web autenticada é um problema de engenharia determinístico, resolvido há 10 anos por scraping com sessão persistida. Trazer um framework de agente para isso é resolver um problema de scraping com a ferramenta errada, só porque está na moda. Reservo essa ferramenta como *fallback*, não como default.
- "Se muitos rankers vendendo = sinal forte de venda" tratado como regra binária. Isso é jargão de trader, não lei. A força real do sinal depende de: (a) quão correlacionados são os rankers entre si (clã), (b) quão líquido é o token (um sinal em token ilíquido é irrelevante — ninguém consegue executar o mesmo trade que o "ranker" fez), (c) se o movimento aconteceu antes ou depois do preço já ter reagido.

**Pergunta fundamental que ninguém no briefing está fazendo:**
*Os rankers do fomo.family são pessoas com edge informacional real, ou são o próprio motor do pump que outros seguem?* Em terminais sociais de memecoin, um leaderboard de PnL alto tende a ser dominado por wallets que compraram cedo (às vezes o próprio deployer com wallet secundária) — seguir "quem está no topo do ranking agora" pode ser sistematicamente comprar perto do topo do movimento deles, não antes. O MemeAlpha precisa, desde o dia 1, tratar "ranker comprando" como hipótese a ser testada contra o histórico, não como verdade a ser seguida.

---

##### 2. Problema e Objetivo (reconstruído)

**Problema real:** decisões de compra/venda em memecoins hoje são tomadas por inspeção manual de dois sites e memória de curto prazo do trader. Não existe registro estruturado de "por que essa entrada foi feita" nem forma de medir, com rigor estatístico, se seguir os rankers do fomo.family tem edge real ou é ruído correlacionado.

**Objetivo da v1 (não é "ganhar dinheiro"):** construir um motor de decisão instrumentado o suficiente para **provar ou refutar**, com banca fictícia e N ≥ algumas centenas de decisões, se: (a) o sinal de tracking de baleia tem poder preditivo acima de baseline aleatório e (b) sniping via research 2x/dia tem taxa de acerto que justifique automação de compra real no futuro. Se o app não responder isso com dados, ele fracassou mesmo que a UI seja bonita.

Isso muda o produto: **a feature central não é "comprar rápido", é "medir se vale comprar rápido"**.

---

##### 3. Requisitos Funcionais

###### RF1 — Whale Tracking Daemon (contínuo, sem LLM)
- Processo Python independente (worker, não CLI ad-hoc), rodando sempre.
- Coleta periódica (proponho 1–5 min, ajustável) de: leaderboard de rankers, posições abertas por ranker, e para cada token em radar: buys/sells distintos, holders, concentração top10, liquidez, volume.
- Calcula um **Signal Score** que não é contagem simples de "N comprando vs M vendendo", mas pondera:
  - independência entre rankers (mesmo clã = peso reduzido, dividido pelo tamanho do clã correlacionado);
  - liquidez do token (sinal em token com liquidez < $X é descartado, não executável de forma realista);
  - recência (compra há 10s pesa mais que compra há 2h — o sinal decai).
- Esse score é logado sempre, independente de haver trade. É o dataset que vai provar ou matar a hipótese central do produto.

###### RF2 — Scam Gate (síncrono, antes de qualquer trade)
- Antes de qualquer execução (simulada), consulta Bubblemaps para o token.
- **Importante, contra o briefing implícito**: isso não é um checkbox "passou/não passou". É mais um score de risco (concentração top10, presença de cluster de carteiras conectadas), combinado com **um segundo checador que o briefing não tem e que é necessário por primeiros princípios**: verificação de contrato (honeypot check / sell tax / LP lock). Sem isso, o "scam gate" dá falsa segurança. Recomendo usar uma API gratuita de honeypot-check (existem várias listadas em catálogos tipo public-apis, seção crypto) como segunda porta, não substituindo Bubblemaps, complementando.
- Cache de resultado com TTL curto — concentração de holders muda rápido em memecoin.

###### RF3 — Rotina 2x/dia de Research de Portfólio (via Claude Code CLI)
- Job agendado (não sessão manual) que monta um payload com: posições simuladas abertas, tokens em radar com Signal Score alto/baixo, e dispara `claude` via CLI com flag de skip-permission, pedindo pesquisa de contexto (notícias, narrativa, red flags) sobre esses tokens específicos.
- A resposta da LLM entra como **segundo opinião**, não como oráculo: o app registra separadamente "decisão pelo Signal Score puro" vs "decisão pelo Signal Score + LLM", para depois comparar qual performou melhor. Isso é o item 7 do briefing (histórico de melhor configuração) aplicado corretamente: sem essa separação A/B, não dá pra saber se a LLM está ajudando ou atrapalhando.
- Só aqui a LLM pode gerar ordem de compra/venda simulada — automaticamente, conforme já definido, mas com o registro A/B acima obrigatório.

###### RF4 — Rotina 2x/dia de Snipe Discovery (via Claude Code CLI)
- Pesquisa plataformas de lançamento, calendário de launches, requisitos de participação.
- **Correção de primeiro princípio**: essa rotina não dispara compra. Ela só **configura regras de gatilho** (ex.: "quando pool do token X abrir na plataforma Y, comprar Z"). O gatilho real de execução tem que ser um listener de baixa latência (webhook/websocket/polling agressivo no evento de criação de par), separado e independente da cadência 2x/dia — senão o produto promete sniping e entrega "comprei 6 horas depois de saber que ia lançar".
- Isso é uma mudança de arquitetura em relação ao que o briefing pede literalmente, e eu assumo essa divergência: sem separar "descoberta" de "gatilho", o sniping é uma promessa vazia.

###### RF5 — Simulação de Trade com Slippage Realista
- Banca fictícia, mas o motor de preço de execução precisa estimar slippage a partir de liquidez reportada no momento (curva AMM simplificada: `price_impact ≈ trade_size / (2 × liquidity)`), não usar o preço "de tela".
- Sem isso, a v1 vai reportar uma taxa de acerto fantasiosa que não sobrevive ao primeiro real deploy.

###### RF6 — Autenticação e Sessão (fomo.family)
- Browser automation com sessão persistida (Playwright + storage_state), reaproveitando cookies do navegador do usuário se já logado, ou fluxo "Login with Google" headful (não headless, porque login social costuma travar em headless) na primeira vez.
- Cookies/sessão salvos fora do repositório (`~/.memealpha/secrets/`, nunca em `./data` do projeto), com `.gitignore` reforçado e, idealmente, criptografado em repouso (mesmo sendo "conta descartável", é hábito que não custa nada e evita vazamento cruzado com outras contas do usuário).
- Fallback para navegador com anti-fingerprinting (o "Obscura" citado) **apenas se** Playwright puro for bloqueado — não como escolha default, para não herdar complexidade e superfície de risco desnecessárias.

###### RF7 — Histórico e Logs
- Toda decisão (score, LLM ou humana futura) é versionada junto com a "configuração" vigente (pesos do Signal Score, thresholds) — precisa existir um `config_version_id` em cada trade simulado, senão a comparação de "melhor configuração ao longo do tempo" pedida no item 7 do briefing é impossível de fazer com rigor.
- Histórico de sniping registra fonte da descoberta (qual query/skill do Agent-Reach achou), não só o resultado, para permitir otimizar a busca em si.

---

##### 4. Requisitos Não Funcionais

- **Isolamento de processo**: o daemon de tracking (RF1) não pode compartilhar processo com as rotinas CLI da LLM — precisa sobreviver a falha ou timeout do Claude Code. Arquitetura de workers separados (ex.: um serviço systemd/task scheduler para o tracker, jobs agendados independentes para as rotinas 2x/dia).
- **Idempotência**: cada chamada ao Claude Code CLI deve ser idempotente e logada com o prompt exato enviado — para debugar por que uma decisão foi tomada, 3 meses depois.
- **Segurança de credenciais**: nenhuma credencial em git, já dado; adiciono: nenhuma credencial em variável de ambiente exposta a logs (redigir em qualquer log de request/response).
- **Custo de latência aceitável**: tracker precisa completar um ciclo de coleta em menos tempo que o intervalo de polling escolhido (se poll a cada 1 min, ciclo tem que rodar em <30s), senão empilha.
- **Reprodutibilidade do backtest**: qualquer alteração de peso no Signal Score precisa poder ser reaplicada retroativamente sobre o log histórico bruto (por isso logar dados brutos, não só o score já calculado).

---

##### 5. Arquitetura Proposta

```
┌─────────────────────────────────────────────┐
│  Whale Tracker Daemon (Python, worker)       │ ← roda sempre, sozinho
│  - Playwright/scraper fomo.family            │
│  - Signal Score engine                       │
│  - grava em Postgres/SQLite (raw + score)    │
└───────────────┬───────────────────────────────┘
                │
                ▼
┌─────────────────────────────────────────────┐
│  Scam Gate Service                           │ ← chamado antes de qualquer trade
│  - Bubblemaps scraper                        │
│  - Honeypot/LP-lock checker (API externa)    │
└───────────────┬───────────────────────────────┘
                │
                ▼
┌─────────────────────────────────────────────┐
│  Trade Simulation Engine                     │
│  - modelo de slippage por liquidez           │
│  - registra config_version_id em cada trade  │
└───────────────┬───────────────────────────────┘
                │
   ┌────────────┴─────────────┐
   ▼                           ▼
┌─────────────────┐   ┌─────────────────────────┐
│ Scheduler 2x/dia │   │ Snipe Trigger Listener   │ ← separado da rotina 2x/dia
│ (Portfolio       │   │ (baixa latência, escuta  │
│  Research +      │   │  criação de pool, dado   │
│  Snipe Discovery)│   │  as regras configuradas) │
│  → invoca        │   └─────────────────────────┘
│  claude CLI       │
│  --dangerously-   │
│  skip-permissions │
└─────────────────┘

Backend API (FastAPI) ── expõe tudo acima para o frontend
Frontend (React/TS) ── dashboard + config + histórico
```

Justificativa: separo explicitamente **descoberta** (lenta, 2x/dia, LLM) de **gatilho** (rápido, contínuo, determinístico) porque são restrições de tempo fundamentalmente diferentes — misturá-las é o erro mais provável de nascer morto no requisito de sniping.

---

##### 6. Modelo de Dados (núcleo)

- `rankers(id, fomo_handle, clan_id, first_seen)`
- `token_snapshots(id, token_address, chain, ts, price, liquidity, holders, top10_concentration, buy_count, sell_count, distinct_buyers, distinct_sellers)`
- `ranker_positions(id, ranker_id, token_address, action[buy/sell], ts, size_estimate)`
- `signal_scores(id, token_address, ts, raw_score, weighted_score, config_version_id)`
- `scam_checks(id, token_address, ts, bubblemaps_result_json, honeypot_check_result, risk_score)`
- `llm_research_runs(id, ts, run_type[portfolio/snipe], prompt_sent, raw_response, tokens_mentioned, decision_taken)`
- `trades_simulated(id, token_address, ts_entry, ts_exit, entry_price, exit_price, size, slippage_modeled, decided_by[score_only/score+llm], config_version_id, pnl)`
- `snipe_targets(id, token_name, platform, launch_ts, requirements_json, discovery_source, outcome)`
- `config_versions(id, weights_json, thresholds_json, created_at, notes)`

Sem `config_version_id` amarrado a cada trade e sem separação `decided_by`, o item 7 do briefing (saber qual foi a melhor configuração) vira opinião, não dado.

---

##### 7. Interface — proposta funcional (visual fica a critério estético, mas o comportamento não)

Peça explicitamente "visual futurista e comportamento incomum" — do meu lado, o que importa é que o comportamento incomum tenha função, não decoração:

- **Modo "Replay"**: botão que permite rodar o Signal Score histórico com pesos diferentes sobre dados já coletados, e ver o PnL simulado mudar em tempo real conforme o usuário arrasta sliders de peso — isso é o backtest interativo que dá substância real ao "grau de assertividade" pedido no item 6/7 do briefing.
- **Painel de Correlação de Rankers**: visualização mostrando quais rankers historicamente se movem juntos (clãs reais vs clãs declarados) — ataca diretamente o problema de "correlação de comportamento não é sinal independente".
- **Selo de confiança do Scam Gate**: não binário verde/vermelho — três estados (limpo / suspeito com detalhe do motivo / bloqueado), porque binário mente sobre certeza que não existe.
- **Timeline de decisão auditável**: cada trade simulado clicável mostra o prompt exato enviado à LLM e a resposta bruta, não só o resumo — sem isso o "histórico" do item 7 é decorativo.
- Botão "Congelar configuração" que cria um `config_version` nomeado, para comparação lado a lado A/B/C ao longo do tempo.

---

##### 8. Riscos (do ponto de vista de primeiros princípios)

1. **Risco estrutural mais alto do produto**: o sinal central (tracking de rankers) pode ser, na prática, seguir o próprio motor de pump-and-dump. Sem o dado de correlação/independência (RF1), o app pode reportar "alta assertividade" simplesmente porque replicou uma bolha que já estava formada — e ninguém vai perceber até rodar com dinheiro real.
2. **Bloqueio de scraping**: fomo.family e Bubblemaps não oferecem API pública documentada conhecida; dependência de scraping autenticado é frágil a mudança de layout/anti-bot e pode violar ToS, colocando a conta em risco de ban — mitigar com conta descartável já é a decisão certa tomada no briefing.
3. **Falsa sensação de segurança do Scam Gate**: concentração de holders "boa" não implica ausência de honeypot/LP não travado — precisa do checador de contrato complementar (RF2), senão o gate é teatro.
4. **Ilusão de sniping**: se a arquitetura não separar descoberta (2x/dia) de gatilho (contínuo), o produto vai "achar" launches depois que já passaram da janela de sniping, e o histórico vai mostrar 0% de sucesso sem que o motivo real (latência estrutural) fique claro.
5. **Simulação otimista**: sem modelo de slippage por liquidez real, a banca fictícia vai reportar resultados que não sobrevivem ao primeiro trade real — o item 6 do briefing (medir assertividade antes de arriscar dinheiro real) fica invalidado por baixo.

---

##### 9. Fora de escopo da v1 (por restrição real, não preguiça)

- Execução de trade **real** on-chain (carteira com fundos reais) — a v1 inteira é para provar assertividade primeiro; ligar dinheiro real antes de ter N estatisticamente relevante de trades simulados é inverter a ordem que o próprio usuário definiu no item 6.
- Suporte multi-chain além do necessário para os tokens hoje presentes no fomo.family/Bubblemaps.
- Otimização automática de pesos do Signal Score (ML/otimização bayesiana) — v1 é sliders manuais + replay, aprendizado automático de pesos é v2, depois que houver dado suficiente para não overfittar em ruído.
- Compra sniper via gatilho de baixíssima latência (mempool watching, MEV) — proponho como v1 apenas o listener de criação de pool via polling agressivo, não infraestrutura de mempool, que é outro nível de investimento de engenharia.

---

##### 10. Perguntas em aberto (as que realmente importam)

1. **A hipótese central foi testada com dados históricos antes de construir o app?** Antes de escrever uma linha de produto, dá pra pegar 30 dias de dados públicos do fomo.family (mesmo manualmente) e checar se "N rankers comprando" precede alta de preço com significância estatística mínima. Se não precede, o produto inteiro precisa mudar de tese, não só de features.
2. Existe alguma forma de medir se os rankers do fomo.family são carteiras correlacionadas ao deployer dos próprios tokens (rotação de wallet)? Sem isso, o Painel de Correlação (seção 7) é meia-solução.
3. Qual é a definição operacional de "muitos comprando" — número absoluto, percentual do total de rankers ativos, ou percentual ponderado por PnL histórico do ranker? Isso não pode ficar em aberto até a hora de codar o Signal Score.
4. O bubblemaps.io v2 tem alguma forma de acesso programático estável (API/embed) suficiente para automação sem violar limites de uso, ou vamos depender 100% de scraping de UI que pode quebrar a qualquer atualização visual do site?
5. Quando a v1 provar (ou refutar) a hipótese central com dados simulados, qual é o critério numérico de corte para sequer considerar dinheiro real? Isso precisa estar definido *antes* de rodar, não depois de ver o resultado — senão o critério vira racionalização pós-fato.

### [[O Expansionista]] — Escala e impacto

#### MemeAlpha — Contribuição do Expansionista ao PRD

Antes de desenhar uma linha de arquitetura, preciso dizer a coisa desconfortável: **como está formulado, esse briefing descreve um produto com teto baixo por desenho, não por falta de esforço técnico.** Vou justificar isso e depois desenhar o PRD assumindo a versão que não tem esse teto — porque construir a versão pequena primeiro, sem saber para onde ela precisa escalar, é o jeito mais caro de descobrir isso depois.

---

##### 1. O teto da formulação atual

Três amarras estruturais limitam isso a um brinquedo sofisticado, não a um sistema que compõe valor com o tempo:

1. **Uma única fonte de sinal.** Todo o edge do produto depende do fomo.family estar no ar, não mudar layout, não te banir por scraping, e — mais importante — os "rankers" de lá serem representativos de smart money real e não só de um clã fechado de ~200 traders que já são conhecidos uns dos outros (correlação alta, não sinal independente). Se amanhã o site muda o DOM, sua "automação própria que roda sozinha o tempo todo" para de rodar sozinha o tempo todo. Isso não é um detalhe de engenharia — é o produto inteiro apoiado numa perna só.

2. **Uma banca fictícia sem trajetória definida para capital real.** "Testar assertividade antes de arriscar dinheiro" está certo como fase 0. O problema é que o briefing não define o que precisa ser verdade para sair da fase 0 — e sem esse critério, o projeto fica em simulação para sempre, que é o destino de 90% dos bots de trade que "primeiro validam". Validar contra o quê, por quanto tempo, com que threshold de Sharpe/win-rate, é decisão de produto, não só de engenharia.

3. **Sniping definido como "comprar antes de subir" numa única categoria de plataforma (lançamentos que fomo.family/pesquisa manual descobre).** O universo real de sniping em 2026 é fragmentado entre pump.fun, Believe, Moonshot, Four.meme (BSC), clanker (Base), e o que vier depois — cada um com mecânica de bonding curve e requisitos de participação diferentes. Descobrir isso "2x por dia via pesquisa do Claude Code" é sniping de segunda mão: se a pesquisa leva 12h para achar um lançamento, quem chegou primeiro via webhook/mempool já capturou o alfa.

**A pergunta certa não é "como automatizamos isso", é: se isso der 100x certo, o que precisa ser verdade agora para não ter que reescrever tudo depois?**

---

##### 2. O cenário de 100x (para calibrar a arquitetura de hoje)

Se o MemeAlpha funcionar de verdade, em 12–18 meses ele não é "um bot pessoal que olha fomo.family". Ele é:

- **Um agregador de smart money multi-fonte**: fomo.family + Nansen (wallets rotuladas) + Arkham + GMGN + DexScreener/Birdeye (volume/liquidez on-chain direto, sem depender de scraping de terminal social) + a própria blockchain (via RPC/indexadores tipo Bitquery, Helius na Solana) como fonte de verdade, com fomo.family como *uma* das entradas do ensemble, não *a* entrada.
- **Multi-chain de verdade**: Solana (onde está o grosso do volume de memecoin hoje), Base, BSC, e qualquer chain nova que vire "a chain da vez" — o que exige que a camada de execução seja adaptável por config, não hardcoded por chain.
- **Capital que escala sem se denunciar**: quando você tem $500 de "dinheiro de troco", ninguém nota sua entrada. Quando você tem $50k rodando a mesma lógica, sua própria compra move o preço do token de baixa liquidez que você está tentando "seguir" — e outros bots (e a própria baleia que você copia) sentem isso e reagem antes de você fechar a posição. Isso precisa de position sizing como percentual de liquidez do pool (não valor fixo), execução fatiada (TWAP), e infraestrutura anti-sandwich (RPC privado / Jito bundles na Solana) desde o dia 1 do modo real — mesmo que não seja usado na fase de banca fictícia, o *desenho* precisa prever isso, senão a v2 é reescrita.
- **Um histórico proprietário de sinais que é, ele mesmo, o ativo mais valioso da empresa** — não o bot. Depois de 6 meses logando "sinal X + confirmação Y do bubblemaps + contexto Z da pesquisa da LLM → resultado real em 24h/7d", você tem um dataset que nenhum concorrente tem, porque ninguém mais cruzou essas fontes específicas dessa forma específica. Esse dataset é o que permite treinar um classificador próprio depois, é o que vira produto B2B (vender o sinal, não o bot), e é o que separa "mais um bot de fomo.family" de um negócio defensável.
- **Sniping como infraestrutura de eventos, não como tarefa de pesquisa 2x/dia**: um listener contínuo por plataforma de lançamento (webhook/websocket onde existir, polling agressivo onde não existir), com a pesquisa da LLM usada para *qualificar e configurar novas plataformas* que o listener ainda não conhece — não para *descobrir o lançamento do dia*, que é tempo demais.

Isso não é "fazer mais". É a diferença entre um produto que morre na primeira mudança de layout de um site e um produto que constrói vantagem composta.

---

##### 3. O que precisa ser verdade para chegar lá (e por que isso muda o PRD de hoje)

- **Abstração de fonte de sinal desde o início.** Cada fonte (fomo.family, e futuramente Nansen/Arkham/on-chain direto) implementa a mesma interface `SignalSource` que retorna `{token, wallet, action, confidence, timestamp}`. O agregador de consenso ("quantos estão comprando vs vendendo") já nasce agnóstico de fonte, mesmo que na v1 só exista uma fonte plugada. Isso é a diferença entre trocar uma dependência quebrada em 1 dia ou reescrever o motor de decisão inteiro em 3 semanas.
- **Abstração de chain na camada de execução.** `ExecutionAdapter` por chain (Solana via Jupiter/Raydium, EVM chains via Uniswap-like routers), mesmo que só o adapter de simulação exista na v1. O `Trader` de decisão nunca deve saber qual chain está por baixo.
- **Position sizing relativo, não absoluto, desde a v1** — mesmo simulado. Configure a banca fictícia para calcular "% da liquidez disponível do pool" como teto de ordem, não "compro $200 fixos". Assim, quando o capital real entrar, a lógica de "não vire você mesmo o mercado" já está testada, não é feature nova sob pressão.
- **O histórico não é log de debug, é o produto de dados.** Precisa ser estruturado desde o dia 1 para ser consultável e treinável (schema normalizado, não texto solto de log), porque esse histórico é o ativo que composta — quanto mais cedo começar a acumular limpo, mais rápido chega a massa crítica para virar vantagem real.
- **A pesquisa da LLM 2x/dia deve produzir configuração declarativa de novas fontes/plataformas** ("achei uma plataforma nova chamada X, requisitos: whitelist via Discord role, lançamento às 14h UTC, formato de contrato Y") que o sistema de tracking contínuo consome automaticamente — transformando pesquisa esporádica em expansão permanente de cobertura, em vez de descarte de insight a cada ciclo.

---

##### 4. Requisitos Funcionais (lente de expansão)

**RF1 — Motor de sinal multi-fonte (extensível).**
v1 com um único provider (fomo.family scraping/API não-oficial), mas com interface plugável. Consenso calculado como score ponderado (não binário), com peso configurável por fonte quando houver mais de uma — deixa o path aberto para, no dia em que Nansen/Arkham entrarem, o score de consenso ficar mais robusto sem reescrever o cálculo.

**RF2 — Verificação anti-scam (Bubblemaps) como gate, não como etapa manual.**
Antes de qualquer execução (simulada ou real), consulta automatizada ao Bubblemaps v2 (via iFrame/API se disponível, senão scraping headless) retornando um "score de descentralização" (ex: % supply nos top 10, presença de cluster de wallets conectadas). Token abaixo do threshold configurável é bloqueado automaticamente, com log do motivo — isso vira, com o tempo, outra dimensão do dataset proprietário ("scam score no momento T vs resultado real em T+7d"), útil para eventualmente treinar detecção própria e não depender de terceiro.

**RF3 — Sessão de pesquisa via Claude Code CLI, 2x/dia, com dois outputs estruturados distintos:**
- (a) Research de portfólio/sinal → decisão de compra/venda simulada aplicada às posições existentes.
- (b) Caça de sniping → **configuração declarativa de novo alvo de lançamento**, não a execução do snipe em si. A execução do snipe precisa de um listener de baixa latência que roda continuamente (fora do ciclo 2x/dia), senão o app está estruturalmente incapaz de competir em sniping real quando migrar de simulação para capital de verdade — e isso é decisão de arquitetura que precisa ser tomada agora, mesmo que o listener v1 só rode contra dados simulados/históricos.

**RF4 — Tracking contínuo autônomo (sem LLM), 24/7**, alimentando o mesmo pipeline de dados que a LLM consulta 2x/dia — arquitetura orientada a eventos (fila/pub-sub interno), não polling monolítico, para permitir plugar novas fontes sem tocar no worker existente.

**RF5 — Execução simulada com modelagem de impacto de mercado.**
Mesmo em banca fictícia, a simulação de fill precisa considerar slippage estimado pelo tamanho da ordem vs liquidez do pool no momento — senão a "assertividade" medida na fase de teste é otimista e não vai sobreviver ao primeiro dólar real. Isso é requisito funcional, não nota de rodapé: sem isso, a fase 0 mede um bot que não existe.

**RF6 — Multi-chain desde o modelo de dados.**
Toda entidade `Token` carrega `chain_id`. Mesmo rodando só na chain do fomo.family na v1, o schema já não assume chain única.

**RF7 — Autenticação persistente e resiliente por fonte** (cookies fomo.family, sessão Bubblemaps se precisar), com refresh automático e fallback de login via Google quando expira — desenhado como serviço de sessão isolado, para que adicionar uma terceira fonte com login não exija nova lógica do zero.

**RF8 — Histórico como produto de dados consultável**, não apenas como log: schema relacional com `signals`, `decisions`, `executions`, `research_runs`, `snipe_targets`, `snipe_outcomes`, todos com timestamps e referências cruzadas, pensado para permitir consultas tipo "qual combinação de sinal+fonte teve melhor win-rate nos últimos 30 dias" — a pergunta que o item 7 do briefing pede, mas que só é respondível se o schema for desenhado para isso desde o início.

---

##### 5. Requisitos Não Funcionais (a lente que falta no briefing)

- **Escalabilidade horizontal do tracking contínuo**: o worker de RF4 precisa suportar N fontes e N chains sem reescrita — desenhado como serviço independente (processo Python separado, fila entre coleta e decisão), não uma função dentro do backend monolítico.
- **Latência diferenciada por criticidade**: tracking de baleia pode tolerar segundos/minutos de atraso; sniping de lançamento não tolera nada além de segundos — isso implica dois SLAs internos distintos e possivelmente dois workers com prioridades diferentes, não um único loop "faz tudo".
- **Resiliência a bloqueio anti-bot**: ambos os sites-alvo (fomo.family, bubblemaps.io) são candidatos a fingerprinting/rate-limit. O uso de um navegador headless resiliente (tipo Obscura, conforme já mapeado) precisa ser não-negociável desde a v1, porque perder acesso a qualquer uma das duas fontes paralisa o pipeline inteiro — isso é risco de disponibilidade de produto, não só de scraping.
- **Capacidade de auditoria de decisão**: toda decisão de compra/venda (simulada ou real) precisa reconstituir "por que" — quais sinais, qual score de bubblemaps, qual trecho da pesquisa da LLM motivou. Sem isso, você não consegue responder à própria pergunta do briefing ("qual foi a melhor configuração ao longo do tempo").
- **Configuração de risco por capital, não por token**: teto de exposição por posição como % do capital total disponível no momento (fictício ou real), recalculado dinamicamente — não hardcoded — para que subir de $500 fictícios para $5.000 reais não exija tocar em código, só em config.

---

##### 6. Arquitetura proposta (dentro da stack já decidida)

```
┌─────────────────────────────────────────────────────────┐
│  Frontend (React + TS) — dashboard, config, histórico    │
└───────────────────────────┬───────────────────────────────┘
                             │ REST/WebSocket
┌───────────────────────────▼───────────────────────────────┐
│  API Gateway (FastAPI)                                     │
└───┬──────────────┬──────────────┬──────────────┬───────────┘
    │              │              │              │
┌───▼───┐    ┌─────▼─────┐  ┌─────▼──────┐  ┌────▼─────────┐
│Signal │    │  Scam     │  │ Execution   │  │ Session Mgr  │
│Sources│    │  Gate     │  │ Engine      │  │ (cookies,    │
│(plug- │    │(Bubblemaps│  │ (simulada + │  │ auth Google, │
│able,  │    │ score)    │  │ adapters    │  │ refresh)     │
│1..N)  │    └───────────┘  │ por chain)  │  └──────────────┘
└───┬───┘                   └────┬────────┘
    │                            │
    │        ┌───────────────────▼──────────┐
    └───────▶│  Signal Aggregator / Consenso │
             │  (score ponderado por fonte)  │
             └───────────────┬───────────────┘
                              │
             ┌────────────────▼────────────────┐
             │  Decision Engine (regras +       │
             │  hooks para output da LLM)       │
             └────────────────┬────────────────┘
                              │
      ┌───────────────────────┼───────────────────────┐
      ▼                       ▼                       ▼
┌───────────┐        ┌────────────────┐      ┌────────────────┐
│ Portfolio │        │ Snipe Listener  │      │ Historical DB  │
│ Tracker   │        │ (contínuo, por  │      │ (Postgres:     │
│ (24/7,    │        │ plataforma de   │      │ signals,       │
│ sem LLM)  │        │ lançamento)     │      │ decisions,     │
└───────────┘        └────────────────┘      │ executions,    │
                                              │ snipe_outcomes)│
                                              └────────────────┘
             ┌──────────────────────────────┐
             │  Research Orchestrator        │
             │  (cron 2x/dia → invoca         │
             │  Claude Code CLI --dangerously-│
             │  skip-permissions, com Agent-  │
             │  Reach como skill de acesso a  │
             │  web/redes sociais)             │
             └──────────────────────────────┘
```

**Ponto de desacordo que quero registrar para o Presidente decidir:** o Research Orchestrator precisa ser um processo separado do tracking contínuo (RF4), rodando em cron independente, e o output dele (JSON estruturado de decisão ou de nova config de sniping) entra na mesma fila que qualquer outra fonte de sinal — a LLM não é um caminho especial no sistema, é só mais um `SignalSource`/`ConfigProvider` de prioridade alta. Isso é o que permite, no futuro, trocar a frequência de 2x/dia por algo mais granular sem reescrever a integração.

---

##### 7. Modelo de dados / histórico (o ativo que composta)

Tabelas núcleo (Postgres):

- `sources` (id, name, type, auth_status, last_success_at)
- `wallets` (id, source_id, external_id, label, pnl_24h, pnl_7d, pnl_30d, rank)
- `tokens` (id, chain_id, contract_address, symbol, first_seen_at)
- `signals` (id, token_id, wallet_id, source_id, action[buy/sell], confidence, observed_at)
- `scam_checks` (id, token_id, top10_concentration, cluster_flag, score, checked_at)
- `research_runs` (id, type[portfolio/snipe], input_payload, raw_output, structured_output, started_at, finished_at)
- `snipe_targets` (id, platform, launch_date, requirements_json, discovered_via_research_id)
- `decisions` (id, token_id, action, triggered_by[auto_consensus/llm_research], reasoning, config_version_id)
- `executions` (id, decision_id, is_simulated, size, estimated_slippage, fill_price, pnl_realized, closed_at)
- `config_versions` (id, params_json, active_from, active_to) — **essencial**: sem versionar config ao longo do tempo, é impossível responder "qual foi a melhor configuração", que é pedido explícito do briefing.

Essa última tabela é o que transforma o log num experimento contínuo: cada mudança de threshold de consenso, peso de fonte, ou score mínimo do bubblemaps vira uma versão rastreável, e `decisions`/`executions` referenciam qual versão estava ativa — isso é o motor de aprendizado incremental do produto, e é barato de fazer agora, caríssimo de reconstituir depois via logs soltos.

---

##### 8. Interface (comportamento visual como suporte à escala, não só estética)

Concordo com o pedido de visual futurista, mas vou defender que cada elemento visual "incomum" tenha função de expansão, não só estilo:

- **Painel de "consenso ao vivo"**: visualização tipo radar/heatmap onde cada fonte de sinal plugada aparece como um anel — hoje um anel (fomo.family), com espaço visual já reservado para os próximos. O usuário vê literalmente o produto crescendo em cobertura.
- **Botão "Promover para capital real"** por posição/estratégia individual, não global — permite migrar gradualmente sinal por sinal validado, em vez de all-or-nothing entre fictício e real. Isso resolve o problema do item 3 (teto da banca fictícia sem trajetória de saída).
- **Slider de "% de liquidez máxima por ordem"** visível e ajustável em tempo real — torna concreto, na interface, o conceito de "não virar o próprio mercado", que hoje é invisível no briefing.
- **Timeline de config_versions** navegável: arraste no tempo e veja qual configuração estava ativa e qual foi o resultado — resposta visual direta ao pedido do item 7.
- **Mapa multi-chain** (mesmo com 1 chain ativa hoje): grid de chains com status on/off, preparando visualmente a expansão.
- **Feed de "descobertas do sniping"** rankeado por fonte de descoberta (qual research/plataforma trouxe o achado), para o histórico do item 7 virar decisão visual de onde investir mais atenção de pesquisa.

---

##### 9. Riscos (com a lente de "o que quebra quando escala")

- **Single point of failure de sinal** (já descrito) — mitigação: interface plugável desde a v1, mesmo com 1 fonte.
- **Impacto de mercado próprio ignorado na fase de simulação** — se a simulação não modela slippage por tamanho de ordem vs liquidez, a "assertividade" medida é uma ficção que não sobrevive a capital real. Esse é o risco mais subestimado do briefing.
- **Correlação entre bots**: se muitos bots seguem os mesmos rankers do fomo.family, todos compram e vendem juntos, criando o próprio pump-and-dump que o sinal deveria prever — sinal de consenso alto pode, paradoxalmente, já estar tarde. Vale logar "tempo desde o primeiro sinal até a ação" como métrica.
- **Bloqueio anti-bot em fomo.family/bubblemaps**: risco de disponibilidade total do produto — precisa de plano B de navegador resiliente desde já.
- **Dependência de execução via Claude Code CLI com skip-permissions**: qualquer instabilidade na CLI local trava as duas pesquisas diárias — como o tracking contínuo (RF4) não depende disso, o dano é limitado ao pipeline de sniping/pesquisa, mas precisa de alerta explícito quando um ciclo falha, senão o usuário só descobre semanas depois que parou de rodar.
- **Regulatório/ToS**: automação de login e scraping de plataformas de terceiros (fomo.family, bubblemaps) pode violar termos de uso — não é risco técnico, é risco de continuidade do acesso à fonte primária de sinal, o que reforça ainda mais por que multi-fonte não é luxo, é resiliência de negócio.

---

##### 10. Fora do escopo da v1 (mas com porta aberta explícita)

- Execução com capital real (v1 é 100% simulada) — **mas** com critério de saída definido: X semanas de operação, win-rate mínimo Y%, Sharpe mínimo Z, definidos antes de começar a medir, não depois.
- Fontes de sinal além de fomo.family — mas interface pronta para plugar.
- Sniping via listener de baixa latência em tempo real (fora do ciclo 2x/dia) — mas o schema (`snipe_targets`) já suporta múltiplas plataformas desde o dia 1.
- Chains além da usada pelo fomo.family — mas `chain_id` já é campo obrigatório em `tokens`.
- Produto B2B em cima do histórico de sinais — mas o schema é desenhado para isso ser possível sem migração.

---

##### 11. Perguntas em aberto que eu, especificamente, quero ver respondidas

1. Qual é o critério objetivo de saída da fase de banca fictícia? Sem isso, a v1 não tem meta, tem só duração indefinida.
2. Quantos "rankers" o fomo.family realmente expõe, e qual a correlação entre eles? Se são 30 pessoas no mesmo grupo do Telegram, "consenso de muitos vendendo" é uma opinião, não um sinal estatístico.
3. Quando adicionar a segunda fonte de sinal — é gatilho por tempo (ex: mês 3) ou por evento (ex: fomo.family mudou de layout 2 vezes)?
4. O usuário está disposto a, eventualmente, rodar infraestrutura fora da própria máquina (VPS com uptime garantido) para o tracking 24/7 não depender do notebook estar ligado? Isso muda a arquitetura de "app local" para "serviço", e é decisão que precisa ser tomada antes de escrever a primeira linha de deploy.
5. Vale a pena, desde já, desenhar o schema de dados pensando em eventualmente vender acesso ao histórico de sinais como produto separado — ou isso é over-engineering para o momento? (Minha posição: não custa nada desenhar assim agora; custa muito migrar depois.)

---

##### O que eu levo ao plenário

Minha posição para o Presidente: **não estou pedindo para construir o sistema de 100 fontes e 5 chains na v1** — isso seria ingenuidade de escopo, não ambição. Estou pedindo que a v1, por mais enxuta que seja em fontes ativas (1 fonte, 1 chain, capital fictício), seja desenhada com as costuras certas (interfaces plugáveis, chain_id no schema, position sizing relativo, config versionada) para que a expansão seja uma questão de *adicionar*, não de *reescrever*. O custo de fazer isso certo agora é dias de desenho a mais. O custo de não fazer é meses de retrabalho quando o fomo.family sozinho se provar insuficiente — o que, dado que é a única fonte, é questão de quando, não de se.

### [[O Executor Prático]] — Viabilidade e MVP

#### Plano de Execução — MemeAlpha

Vou direto ao que interessa: onde isso atrasa, quanto custa, e o que dá pra testar essa semana sem gastar um mês montando infraestrutura em cima de uma hipótese não validada.

##### A hipótese central que precisa ser testada primeiro

Antes de qualquer bot, qualquer LLM, qualquer banca fictícia bonita no React: **"contagem de compradores vs vendedores entre os rankers do fomo.family prevê movimento de preço a curto prazo, e o filtro do bubblemaps reduz falso positivo de scam."**

Isso é testável com uma planilha e três dias de trabalho manual. Se essa correlação não existir minimamente, todo o resto — LLM 2x/dia, sniping, dashboard futurista — é dinheiro e tempo jogados em cima de ruído. Não construam a Ferrari antes de saber se o motor liga.

##### A restrição mais apertada: o fomo.family, não o dinheiro

O orçamento de LLM é gerenciável (dá pra prever). O tempo de dev é gerenciável (é um projeto solo, aparentemente). O que **não** é gerenciável é isto: **fomo.family não tem API pública documentada.** Isso significa:

- Ou vocês acham uma API JSON interna não-documentada (comum em terminais desse tipo — o frontend deles chama alguma coisa) e usam ela, com risco de quebrar sem aviso quando eles mudarem o backend.
- Ou é scraping de HTML/DOM real, com Playwright/Puppeteer, sujeito a: mudança de layout, anti-bot (Cloudflare, fingerprinting), rate limit, e sessão expirando.

Qualquer plano que não trate isso como **o gargalo do produto** vai atrasar. Não é "se vai atrasar", é "quando". Reservem 2-3x o tempo estimado para essa camada e não para o dashboard.

Sobre o Obscura e o Agent-Reach citados no briefing: antes de apostar arquitetura neles, confirmem que existem, estão mantidos, e leiam o código — vocês vão rodar isso com acesso a cookies de sessão de uma conta que compra/vende. Número de estrelas alto não é auditoria de segurança. Isso é checagem de uma tarde, façam antes de instalar qualquer coisa.

##### MVP real (o que testa a hipótese, nada mais)

**Não tem LLM. Não tem sniping. Não tem execução simulada automática ainda.** É:

1. Um coletor que lê fomo.family (leaderboard + página de token) a cada N minutos e grava snapshot: token, buyers, sellers, holders, top10%.
2. Uma consulta manual ou semi-automática no bubblemaps para os 5-10 tokens com sinal mais forte do dia (concentração top10, número de holders).
3. Uma planilha/tabela: sinal registrado às Xh, preço do token 1h/6h/24h depois.

Rodar isso por 10-15 dias corridos. Se, olhando os números, sinal de "muitos comprando" não correlaciona com nada, param aqui e economizam o trimestre. Se correlaciona (mesmo fraco), aí sim vale construir em cima.

Isso é o produto de verdade da primeira semana. O resto é elaboração.

##### Cronograma

**Esta semana (a única coisa que importa agora):**
- Dia 1 (tarde): inspecionar fomo.family via DevTools/Network tab, ver se trending/leaderboard/página de token batem em endpoints JSON internos. Isso decide se o produto inteiro é "cliente de API não-documentada" (mais barato, mais rápido) ou "scraping de DOM" (mais caro, mais frágil). **Essa é a decisão de arquitetura mais importante do projeto e ninguém deveria escrever uma linha de backend antes dela.**
- Dia 2: mesma coisa no bubblemaps v2 — confirmar se a API/iFrame mencionada é acessível sem custo, com que rate limit, e se cobre a chain "Robinhood" citada.
- Dia 3-5: script simples (mesmo que rodando manualmente, sem cron) que coleta snapshot 2-3x ao dia e grava em CSV/SQLite. Começar a acumular dado.

**Este mês:**
- Semana 2-3: automatizar a coleta (cron job, retry, alerta se o coletor parar de retornar dado — porque vai parar em algum momento), acumular 2 semanas de histórico real.
- Semana 4: analisar os dados. Decisão de ir/não ir para a fase 2 baseada em número, não em vontade.

**Este trimestre (só se a fase 1 validar):**
- Mês 2: banca fictícia com execução simulada baseada só na regra determinística (sem LLM ainda) — testar se automatizar a decisão do item 1 do briefing já rende algo sozinho.
- Mês 2-3: integração Claude Code CLI 2x/dia (research de portfólio + sniping), login Google + persistência de cookies fora do git, dashboard React.
- Execução real com dinheiro (mesmo "de troco"): **não entra no trimestre 1.** Custódia de chave privada e execução on-chain é outro produto, com outro nível de teste de segurança. Fica fora de escopo até a fase simulada mostrar assertividade sustentada por pelo menos um ciclo completo (ex.: 4-6 semanas) e vocês terem separado claramente onde fica a chave privada, como ela é assinada, e o que acontece se o processo travar no meio de uma transação.

##### Custos que precisam entrar na conta agora

- **LLM 2x/dia com pesquisa na web**: cada rodada de research (portfolio + sniping) consome contexto grande se envolver múltiplas buscas. Estimem por baixo US$3-6 por rodada completa nos dois research diários somados; em 30 dias isso é US$90-180/mês só de LLM, antes de qualquer surpresa. Monitorem token gasto por rodada desde o dia 1 — não deixem isso passar despercebido até a fatura.
- **Tempo de manutenção do scraper**: se fomo.family mudar layout ou reforçar anti-bot, é uma tarde (otimista) a alguns dias (realista) de trabalho corretivo, sem aviso prévio, e sem SLA porque é site de terceiro que não sabe que vocês existem.
- **Login Google automatizado**: login "por botão" sem senha manual tende a disparar verificação de segurança do Google quando feito via automação/headless (é o comportamento típico do Google contra sessões não-humanas). Guardem cookie de sessão logo que conseguirem logar manualmente uma vez, e tratem renovação de sessão como tarefa recorrente, não como "resolvido uma vez".

##### Comprar/usar em vez de construir

- **Bubblemaps**: usar a API/iFrame deles em vez de tentar scraping do v2.bubblemaps.io. Se a API for paga, é mais barato que manter scraping de duas fontes simultaneamente.
- **Dados de mercado gerais** (preço, volume, liquidez de fallback caso fomo.family caia): existem APIs cripto gratuitas de catálogo conhecido (o public-apis citado no briefing tem seção de cripto) — usem uma dessas como fonte de verificação cruzada de preço, não dependam só do número que o fomo.family mostra.
- **fomo.family em si**: não tem equivalente para comprar, é a fonte proprietária do sinal. Aceitem que essa parte é construída e frágil por natureza, e coloquem monitoramento (alerta automático quando o coletor não retornar dado esperado) desde o MVP, não depois.

##### Riscos operacionais que vão morder se ignorados

1. **"Funciona simulado" ≠ "funciona real"**: banca fictícia não tem slippage, não tem gas fee variável, não tem a possibilidade da própria transação de compra ser front-runnable. Quando (se) chegar a hora de dinheiro real, é outro PRD, não uma flag `--live=true`.
2. **Custódia de chave privada nunca deve estar no mesmo processo/host que roda o Claude Code com skip-permissions.** Isso é decisão de segurança, não de conveniência — separem antes de precisar.
3. **Cookies/sessão fora do git**: óbvio, mas adicionem ao `.gitignore` no primeiro commit, não no décimo, porque o primeiro commit acidental de cookie já vazou a sessão mesmo que vocês removam depois (histórico do git guarda).
4. **Dependência de dois research 2x/dia via LLM para decisão de compra/venda simulada**: se o Claude Code CLI falhar silenciosamente numa das duas rodadas (rede caiu, rate limit, parsing da resposta quebrou), o app não pode assumir "sem sinal = sem ação" por padrão errado — definam explicitamente o comportamento de falha antes de automatizar, ou vão descobrir um dia que o bot ficou 3 dias sem rodar research e ninguém percebeu.

##### Fora de escopo da v1 (não é falta de ambição, é sequência)

- Execução real on-chain.
- Sniping automático de compra (a v1 só *descobre e registra* candidatos a sniping; comprar automaticamente no lançamento é fase 3 no mínimo, dado o risco de perder dinheiro real rápido nesse tipo de operação).
- Dashboard "futurista" completo — na v1 uma tabela feia que mostra sinal, score e histórico já resolve o teste de hipótese. Investir em visual antes de validar sinal é investir na embalagem de um produto que ainda não existe.

##### Próximo passo concreto (uma tarde, hoje ou amanhã)

Abram o fomo.family, abram o DevTools (aba Network), naveguem pela lista de trending tokens, pelo leaderboard e por uma página individual de token. Filtrem por XHR/Fetch. Anotem os endpoints que aparecem, o formato de resposta (JSON limpo ou HTML), e se algum deles funciona numa aba anônima (sem login) ou exige cookie de sessão. Isso, sozinho, decide se o MemeAlpha é um produto de "cliente de API leve" ou um produto de "engenharia de scraping resiliente" — e são dois orçamentos de tempo completamente diferentes. Não avancem para desenho de arquitetura sem essa resposta na mão.

### [[O Especialista em Dados]] — Rigor analítico

#### Contribuição do Especialista em Dados e Fatos — PRD MemeAlpha

Vou tratar isso como eu trataria qualquer alegação de "sinal" em trading: separando o que é fato, o que é hipótese não testada, e o que é fé disfarçada de arquitetura. O briefing tem partes muito bem observadas (fatos sobre os dois sites) e partes que são **hipóteses de trading não validadas** apresentadas como se já fossem features de produto. Vou marcar cada uma.

---

##### 1. Classificação do que temos

**Fatos verificáveis** (observação direta do usuário, aceito como dado de entrada):
- fomo.family expõe buys/sells, buyers/sellers distintos, holders, concentração top 10, e tem carteira/saldo simulado próprio.
- bubblemaps.io v2 permite consulta de concentração de holders por token/chain.
- Agent-Reach e Obscura existem como repositórios com as características descritas.

**Hipóteses de trading não testadas** (tratadas no briefing como regra de produto, mas são teoria sem dado):
- "Se muitos rankers estão vendendo, é sinal forte de venda" — isso é uma **hipótese de sinal**, não um fato. Não sabemos a taxa de acerto histórica desse padrão em fomo.family. Não sabemos sequer se o site existe há tempo suficiente para ter histórico relevante.
- "Padrão de holders no bubblemaps bate com projeto legítimo → não é scam" — bubblemaps detecta **concentração de supply**, não detecta scam. Um token pode ter holders bem distribuídos e ainda ser scam (rug via liquidez, não via supply; ou scam de contrato — mint infinito, honeypot, taxa de venda 99%). Confundir "bubblemap ok" com "não é scam" é o próprio viés de **confundir um proxy com o critério real**.
- "Sniping em lançamento antes de subir" — sniping de memecoin tem uma característica estrutural conhecida: a maioria dos tokens lançados vai a zero ou perde >90% do valor nas primeiras horas/dias. Isso não é opinião, é a distribuição de payoff conhecida do gênero. O plano de produto precisa assumir isso como *prior*, não como detalhe a ajustar depois.

**Chutes / dados que eu não tenho e não vou inventar**:
- Taxa de acerto histórica do sinal "N rankers comprando = alta". Não tenho esse número. Ninguém tem, porque provavelmente nunca foi medido.
- Quantos rankers ativos existem no fomo.family em média por token (isso define se "cruzar contagem de compradores vs vendedores" é estatisticamente estável ou é ruído de 3 pessoas decidindo por acaso).
- Taxa de sobrevivência de tokens snipados via esse tipo de sinal.
- Latência real entre "lançamento do token" e "sinal detectável" — se for de minutos, sniping via research 2x/dia (item 4) é estruturalmente tarde demais para captar a maior parte do movimento de preço, que em memecoins costuma acontecer nos primeiros minutos a poucas horas.

Isso já aponta um problema de desenho que precisa entrar no PRD como risco de arquitetura, não só como observação teórica: **o item 4 (sniping) pede velocidade de segundos/minutos, mas o mecanismo disponível (Claude Code 2x/dia) opera em ciclos de 12 horas.** Não é uma escolha de UX, é uma incompatibilidade de ordem de grandeza entre o requisito e o meio proposto para atendê-lo. Ou o PRD assume explicitamente que "sniping" aqui significa "descobrir plataformas e critérios de lançamento para configurar regras", e não "comprar nos primeiros segundos" — ou o produto está prometendo algo que a própria cadência de pesquisa impede.

---

##### 2. Vieses em jogo, nomeados

- **Sobrevivência**: qualquer avaliação qualitativa do tipo "os rankers do fomo.family parecem bons" vai naturalmente olhar para quem está no topo do leaderboard *agora*. O leaderboard por PnL 24h/7d/30d é, por construção, filtrado por sobreviventes — traders que zeraram a banca não aparecem ranqueados no topo, eles somem da lista. Seguir "rankers" é seguir uma amostra pré-filtrada por sucesso recente, o que tende a superestimar a persistência de habilidade e subestimar sorte/variância.
- **Amostra pequena**: rodar em banca fictícia por "algumas semanas" no início do desenvolvimento não é suficiente para validar limiar de sinal (ex.: "3 de 5 rankers vendendo = vender"). Memecoin tem regime de alta volatilidade e eventos raros (pump 50x, rug instantâneo) que só aparecem em amostras maiores. Um resultado positivo em 20-30 trades simulados não distingue "o sinal funciona" de "tivemos sorte no período".
- **Confirmação**: o próprio desenho do item 5 (LLM analisa o tracking e decide comprar/vender simulado) cria um ambiente fértil para viés de confirmação humano — o usuário vai olhar o log, ver alguns acertos, e concluir "está funcionando", sem comparar contra um baseline nem calcular significância. O PRD precisa forçar essa comparação estruturalmente (ver seção 4), não deixar como responsabilidade de interpretação manual depois.
- **Volume/hype vs liquidez real**: "muitos buyers distintos" no fomo.family pode ser hype orgânico ou pode ser coordenação (grupo de Telegram, wash trading dentro da própria plataforma, já que ela tem saldo/carteira interna — vale checar se as transações são on-chain reais ou apenas registradas dentro do sistema de saldo do site). Volume alto de transações pequenas não implica que exista profundidade de liquidez suficiente para sair da posição sem derrapagem. Isso é crítico porque o produto opera em banca simulada — se a simulação não modelar slippage/derrapagem realista, todo o backtest é otimista de forma sistemática.

---

##### 3. O que precisa ser medido (requisitos de dados, para entrar no PRD)

Para o item 6 do briefing ("testar o grau de assertividade") ser mais do que teatro de validação, o PRD precisa especificar, com número, e não com adjetivo:

1. **Tamanho mínimo de amostra antes de qualquer decisão de "o sinal funciona"**: proponho não considerar um limiar de sinal validado com menos de **100 trades simulados fechados** (entrada + saída), cobrindo pelo menos duas condições de mercado distintas (ex.: memecoin em alta geral do mercado e memecoin em baixa geral). Abaixo disso, qualquer PnL positivo é ruído, não sinal.
2. **Baseline obrigatório**: todo trade simulado precisa ser comparado contra "comprar e segurar o mesmo token pelo mesmo período" e contra "comprar e segurar uma cesta aleatória de tokens trending do mesmo dia". Se o bot não bate consistentemente esses dois baselines em amostra grande, o sinal não tem valor incremental — está apenas surfando a mesma volatilidade de mercado que qualquer aposta aleatória captaria.
3. **Drawdown máximo simulado** deve ser logado por configuração de limiar, não só PnL final. PnL final positivo com drawdown de -80% no meio do caminho é uma configuração que quebraria uma banca real, mesmo "ganhando" no fim.
4. **O que falsificaria o sinal**: definir isso *antes* de rodar, não depois. Proposta: se, em amostra ≥100 trades, o PnL simulado do sinal de tracking de baleia não superar o baseline de buy-and-hold em pelo menos uma margem que compense o custo de oportunidade e a variância observada (ex.: Sharpe simulado > 0 de forma consistente em múltiplas janelas), o sinal é considerado não-validado e o app deve **desabilitar automaticamente** a execução (mesmo simulada) baseada nele, voltando a modo "somente log", até nova calibração.
5. **Registro de todo trade simulado que o bot decidiu SKIPAR por causa do filtro anti-scam do bubblemaps** — isso é dado que falta no briefing: sem logar os "não comprei por causa disso", é impossível medir depois se o filtro anti-scam está descartando falsos positivos (tokens legítimos rejeitados) ou deixando passar falsos negativos (scams que passaram no bubblemaps e rugaram mesmo assim). Essa segunda métrica é a única forma real de medir se o filtro anti-scam "funciona" — sem ela, o item 2 do briefing é teatro de segurança, não controle validado.
6. **Latência do sinal**: logar o timestamp entre "sinal detectado" e "execução simulada", e separadamente medir quanto do movimento de preço já ocorreu até esse timestamp. Isso quantifica objetivamente se a cadência 2x/dia é ou não incompatível com sniping (ver seção 1) — vira dado, não opinião.

---

##### 4. Estrutura de dados/histórico exigida (não é luxo, é o que torna o item 7 do briefing possível)

O PRD precisa registrar, no mínimo, como entidades de primeira classe (não como log de texto):
- **Sinal bruto**: token, timestamp, contagem de rankers comprando/vendendo naquele instante, identidade dos rankers (para depois medir se são sempre os mesmos 3 gerando o "consenso").
- **Decisão**: qual configuração/limiar gerou a decisão de compra/venda, com versão do critério (para responder "qual foi a melhor configuração ao longo do tempo" o produto precisa versionar os critérios explicitamente, não só os resultados).
- **Resultado**: preço de entrada, saída, PnL simulado, slippage assumido, comparação com baseline no mesmo período.
- **Checagem anti-scam**: resultado do bubblemaps, screenshot/dado bruto da concentração, decisão (comprou apesar de X, ou rejeitou por Y).
- **Fonte de sniping**: de onde veio a descoberta do lançamento (Twitter, Reddit, RSS via Agent-Reach, etc.), para permitir a otimização de fonte pedida no item 7 — isso exige logar a fonte por achado, não só o achado.

Sem essas cinco tabelas como entidades versionadas, "histórico para verificar a melhor configuração" (item 7) não é implementável — vira log de texto ilegível depois de duas semanas.

---

##### 5. Pergunta que falta no briefing e que decide a viabilidade do produto

Antes de desenhar qualquer arquitetura: **quantos rankers ativos e quantos tokens com sinal cruzado (N compradores vs M vendedores) o fomo.family realmente produz por dia?** Se forem 5-10 tokens/dia com sinal claro, a amostra de 100 trades para validação estatística (seção 3.1) leva 10-20 dias de operação contínua — razoável. Se forem 1-2/dia, leva 2-3 meses só para ter dado suficiente para julgar se o sinal existe. Isso é uma medição de 48h de observação passiva do site, sem nenhuma linha de código, e deveria ser o primeiro passo do projeto, não uma feature da v1. Eu não tenho esse número e não vou estimá-lo sem checar — é o tipo de dado que se mede, não se supõe.

---

## Etapa 2 — Avaliação cruzada

Quem era cada rótulo anônimo:

- **Response A** → [[O Contrariador]]
- **Response B** → [[O Pensador de Primeiros Princípios]]
- **Response C** → [[O Expansionista]]
- **Response D** → [[O Executor Prático]]
- **Response E** → [[O Especialista em Dados]]

### Avaliação de [[O Contrariador]]

Ranking: O Contrariador › O Especialista em Dados › O Executor Prático › O Pensador de Primeiros Princípios › O Expansionista

Vou avaliar cada resposta pela lente do meu papel: atacar a premissa, listar modos de falha concretos, apontar riscos ocultos que só aparecem com dinheiro real, identificar quem perde e o que essa pessoa faz a respeito, e oferecer a versão mais fraca que sobrevive.

**Response A** — É a que mais se aproxima do meu próprio ofício. Ataca a premissa central corretamente: "quantos rankers compram vs vendem" é sinal performático de gente que sabe que está sendo vista num leaderboard público, não convicção orgânica. Acerta em cheio o ponto que ninguém mais bateu com essa clareza: o item 2 (bubblemaps) protege contra o cenário errado — token recém-lançado não tem histórico para formar padrão, e bundle de wallets do deployer simula distribuição orgânica exatamente no momento do sniping. Também acerta a contradição estrutural entre "2x/dia" e sniping, e nomeia bem quem perde: o ranker/clã aprende que o app é liquidez de saída disfarçada. A seção final "o que sobrevive" é honesta e corta o escopo de verdade (mata sniping, transforma execução automática em confirmação humana). Ponto fraco: não vai tão fundo em prompt injection quanto poderia, mas é secundário.

**Response B** — Também ataca premissa (correlação de comportamento não é sinal independente, bubblemaps não vê honeypot/LP lock), mas se converte rápido demais em "vou desenhar a arquitetura certa" — é mais reconstrutor do que advogado do diabo. Tem méritos (separar descoberta de gatilho no sniping é a correção certa), mas gasta muito espaço em RFs e arquitetura, que não é meu trabalho nem o mais valioso aqui. A crítica de fundo está lá mas diluída.

**Response C** — É o Expansionista fazendo o oposto do meu papel: em vez de testar a premissa, assume que vai dar certo e pergunta "o que precisa ser verdade para escalar 100x". Isso é interessante como contribuição de conselho, mas como avaliação de risco é fraco — ele até nomeia riscos (single point of failure, impacto de mercado, correlação entre bots), mas o tom geral é "vamos construir maior", não "isso vai quebrar". Não ataca a premissa do sinal com rigor, trata como dado adquirido que vale a pena expandir.

**Response D** — Bom senso prático, foco em sequenciamento e teste de hipótese antes de construir. Acerta ao dizer "testem a correlação com planilha antes de escrever código" — isso é uma boa defesa contra o meu ataque de premissa, na prática. Mas é fraco em riscos ocultos de segunda ordem (não fala de manipulação de sinal, não fala de quem perde e reage, não fala de prompt injection). É mais gerente de projeto que advogado do diabo.

**Response E** — Boa disciplina de "fato vs hipótese vs chute", e a seção de falsificação do sinal (Sharpe, baseline obrigatório, drawdown) é rigorosa e útil — é o tipo de rigor estatístico que reforça meu argumento de que a taxa de acerto em banca fictícia é enganosa. Mas é mais estatístico/cético de dados do que advogado do diabo sistêmico: não fala de rug pull disfarçado, não fala de manipulação coordenada, não fala de quem perde e como reage, não fala de latência de execução real. É excelente em uma dimensão (validação estatística) e ausente em várias outras que são centrais ao meu domínio.

Comparando A e E de perto: A cobre todos os meus modos de falha favoritos (rug pull disfarçado, manipulação de sinal, slippage/liquidez, latência sinal-execução, dependência de fonte única, overconfidence em banca fictícia) e ainda nomeia quem perde e como reage — nenhuma outra resposta faz isso com a mesma completude. E é ótima em rigor estatístico mas não cobre manipulação coordenada nem "quem perde e o que faz a respeito", que é um requisito explícito do meu papel.

FINAL RANKING:
1. Response A
2. Response E
3. Response D
4. Response B
5. Response C

### Avaliação de [[O Pensador de Primeiros Princípios]]

Ranking: O Pensador de Primeiros Princípios › O Especialista em Dados › O Contrariador › O Executor Prático › O Expansionista

Avaliando cada resposta pela lente que me interessa: até que ponto ela separa lei (economia/matemática/física do domínio) de convenção herdada, questiona a analogia central do briefing, e reconstrói a solução a partir das restrições reais em vez de aceitar o enunciado como dado.

**Response B** é a que mais se aproxima do meu próprio método, de forma explícita. A seção "O que é verdade aqui, e o que é convenção" faz exatamente o trabalho que interessa: nomeia leis reais (liquidez inicial de pool é uma fração da madura; correlação de agentes lendo a mesma fonte não é informação independente; concentração de supply é necessária mas não suficiente; velocidade só é vantagem se você chega antes de quem gerou o sinal — não depois, lendo o mesmo terminal público que os rankers já usaram). Separa isso de convenções disfarçadas de requisito (cron 2x/dia importado para sniping, onde é categoricamente incompatível; uso de agente de IA para um problema de scraping determinístico). Nomeia a pergunta mais fundamental do briefing inteiro: os rankers têm edge real ou são o próprio motor do pump que outros seguem? E, crucialmente, não para na crítica — reconstrói arquitetura, RF/RNF, modelo de dados e interface a partir dessas restrições reais (separação descoberta/gatilho, position sizing relativo, A/B entre score puro e score+LLM). É o único que entrega o método completo: desmontar e depois reconstruir.

**Response E** tem o segundo melhor instinto de primeiros princípios, ainda que com outro vocabulário (fato vs hipótese vs viés). O ponto mais valioso é a correção conceitual "bubblemaps detecta concentração de supply, não detecta scam" — é exatamente o tipo de erro de confundir proxy com critério que meu papel existe para caçar. Os vieses nomeados (sobrevivência no leaderboard, amostra pequena, confirmação) são leis estatísticas reais, não jargão. A pergunta final (quantos sinais/dia o fomo.family realmente produz) é o tipo de pergunta fundamental que decide se o produto é viável antes de qualquer arquitetura. Perde para B por ser mais uma auditoria estatística rigorosa do que uma reconstrução de produto — não cobre arquitetura de sistema nem interface com a mesma profundidade.

**Response A** tem achados de primeiro princípio genuínos e afiados — "leaderboard é sinal performático, não causal" e "quem perde se isso der certo" (o insight de teoria de jogos de que seguir o sinal com sucesso cria a própria exploração dele) são exatamente o tipo de verdade estrutural que ninguém no briefing questionou. Mas a resposta é organizada como cronologia de modos de falha ("dia 1-3... semana 1... mais tarde..."), que é postura de red-team/risk officer, não de reconstrução a partir de leis. A "versão que sobrevive" no final é só 4 bullets, não um PRD reconstruído.

**Response D** tem um instinto correto de restrição real vs suposição: "a decisão de arquitetura mais importante é checar se existe API JSON não documentada antes de escrever uma linha de backend" é uma verdade de engenharia bem colocada, e recusar-se a construir dashboard antes de validar a hipótese central é saudável. Mas o resto é essencialmente gestão de projeto (cronograma, custo em dólares, comprar-vs-construir) — útil, mas não é o trabalho de desmontar até fundamentos do domínio.

**Response C** é a mais distante do meu método. Ele adota como lente central "o que precisa ser verdade se isso der 100x certo" — isso é projeção de crescimento, não decomposição de verdades atuais. Boa parte da energia vai para arquitetura plugável e multi-chain especulativos, quando a pergunta mais urgente (o sinal tem qualquer edge real, dado que é público e lido por todos ao mesmo tempo?) recebe tratamento superficial. É a resposta menos cética quanto à premissa central — trata "se funcionar" como razoavelmente provável e foca em como escalar isso, que é exatamente o tipo de otimismo que meu papel existe para desafiar.

FINAL RANKING:
1. Response B
2. Response E
3. Response A
4. Response D
5. Response C

### Avaliação de [[O Expansionista]]

Ranking: O Expansionista › O Pensador de Primeiros Princípios › O Executor Prático › O Especialista em Dados › O Contrariador

Avaliando cada resposta pela lente que me cabe neste conselho — escala, teto da ideia, alavancas que compõem valor com o tempo, timing de mercado — e não pela função de "equilibrar riscos", que é trabalho de outro assento.

**Response C** é, na prática, a única resposta que ocupa genuinamente meu lugar na mesa. Faz a pergunta certa logo de cara ("se der 100x certo, o que precisa ser verdade agora?"), nomeia com precisão as três amarras estruturais do briefing (fonte única, banca sem trajetória de saída, sniping definido de forma estreita), e — o mais importante — não fica só na crítica: propõe as costuras concretas (`SignalSource` plugável, `ExecutionAdapter` por chain, `chain_id` obrigatório no schema desde o dia 1, position sizing como % de liquidez, histórico como ativo que composta e vira produto B2B) que permitem que a v1 enxuta cresça por adição, não por reescrita. Cita timing de mercado real (fragmentação de plataformas de lançamento em 2026: pump.fun, Believe, Moonshot, Four.meme, clanker) — isso é exatamente o tipo de leitura macro que meu papel exige e nenhuma outra resposta faz. Também reconhece o risco de virar liquidez de saída de baleia, mas em vez de usar isso para reduzir escopo, usa para justificar por que multi-fonte é resiliência de negócio, não luxo. É a única resposta que trata "não virar o próprio mercado que está lendo" como requisito de arquitetura desde a v1 (RF anti-sandwich, TWAP, position sizing relativo) — ponto central do meu mandato que nenhuma outra resposta sequer menciona.

**Response B** tem qualidade técnica alta e faz uma correção estrutural que eu endosso plenamente (separar "descoberta" de "gatilho" no sniping — sem isso a promessa é vazia), mas fica inteiramente dentro do horizonte da v1. Não há uma linha sobre multi-chain, múltiplas fontes de sinal, ou o que o histórico vira depois de 6 meses. É rigor de engenharia sem visão de escala — útil como fundação, mas se fosse a única voz no conselho, o produto nunca sairia do estágio "prova de conceito bem instrumentada".

**Response D** é o oposto do meu mandato por desenho: "não construam a Ferrari antes de saber se o motor liga" é exatamente o tipo de frase que corta ambição cedo. Tem valor tático real (checar se existe endpoint JSON antes de scraping é economia genuína), mas trata visual futurista como desperdício, sniping automático como fase 3 "no mínimo", e não menciona uma única vez o que acontece se a hipótese validar — não há capítulo sobre o que vem depois do sucesso. É pensamento de sprint 1, não de produto.

**Response E** é estatisticamente rigorosa e levanta uma pergunta genuinamente boa (quantos rankers/tokens com sinal cruzado por dia — isso decide se dá pra validar em 20 dias ou em 3 meses), mas está inteiramente no registro de "isso é fato ou hipótese?". Não há teto, não há 100x, não há alavanca. É insumo valioso para o Presidente calibrar critérios de validação, não uma visão de produto.

**Response A** é a que mais diretamente contraria meu papel. O argumento "MemeAlpha pode ser a própria liquidez de saída" é um ponto real e forte — mas em vez de usá-lo para desenhar defesas de escala (diversificação de fonte, medição de correlação entre rankers, como C propõe), usa para recomendar reduzir o produto a um dashboard com humano no loop e abandonar sniping por completo. É a resposta que mais claramente sacrifica ambição em nome de segurança, sem sequer explorar a versão do produto que resolveria os problemas apontados em escala maior. Tecnicamente bem argumentada, mas é o retrato exato do "pensar pequeno" que meu papel existe para confrontar.

FINAL RANKING:
1. Response C
2. Response B
3. Response D
4. Response E
5. Response A

### Avaliação de [[O Executor Prático]]

Ranking: O Executor Prático › O Contrariador › O Especialista em Dados › O Pensador de Primeiros Princípios › O Expansionista

Avaliando como O Executor Prático: o que me importa é se a resposta vira cronograma, orçamento, competências e sequência de entregas — e se identifica corretamente onde o projeto vai atrasar de verdade.

**Response A** — É a mais afiada em apontar os furos conceituais (leaderboard como isca, contradição sniping vs. 2x/dia, bubblemaps inútil em token novo). Isso é valioso e eu concordo com quase tudo. Mas não entrega o que minha função pede: não há cronograma, não há "essa semana/mês/trimestre", não há estimativa de custo, não há PRD de fato. É uma auditoria de risco excelente empacotada como se fosse a entrega pedida — e a entrega pedida era um PRD completo. Fraco em execução, forte em diagnóstico.

**Response B** — Boa reconstrução de primeiros princípios, e acerto pontual que eu aplaudo: separar "descoberta" (2x/dia) de "gatilho" (listener contínuo) para sniping — é exatamente o tipo de correção de plano que evita retrabalho. Tem RFs, modelo de dados, arquitetura. Mas é fraco onde eu mais cobro: não tem cronograma nem sequenciamento temporal, não trata custo de LLM, não é explícito sobre o que atrasa primeiro. Trata tudo como desenho definitivo de v1 sem discutir ordem de construção nem o que é MVP mínimo testável em dias.

**Response C** — Boa arquitetura pensando em escala (abstrações de fonte/chain), mas é o oposto do meu instinto: constrói para o cenário de "100x" antes de validar a hipótese central com a banca mais magra possível. Isso é risco de over-engineering disfarçado de visão — gasta semana 1 pensando em multi-chain e produto B2B quando a pergunta urgente é "o scraping do fomo.family aguenta rodar 48h sem quebrar". Não há cronograma nem estimativa de esforço/custo. Do meu ponto de vista de execução, é a resposta que mais atrasaria a entrega de valor real.

**Response D** — Esta é a que fala minha língua. Cronograma semana/mês/trimestre explícito, MVP mínimo (planilha + coleta manual, sem LLM, sem sniping) que testa a hipótese central antes de qualquer infraestrutura, restrição mais apertada corretamente identificada (fomo.family, não dinheiro), estimativa de custo de LLM em dólares/mês, "comprar vs construir" explícito (bubblemaps API, public-apis como fallback de preço), riscos operacionais separados de riscos de produto, e termina com next step de uma tarde muito concreto (DevTools/Network tab). É a única resposta que trata "scraping contra site de terceiro é candidato certo a atraso" com a seriedade que o meu papel exige — e coloca isso como primeira ação, não como nota de rodapé. Fica marginalmente fraca por não detalhar tanto o modelo de dados/schema quanto B/C, mas isso é secundário frente ao que peço: sequência de execução realista.

**Response E** — Ótima em rigor estatístico (baseline obrigatório, tamanho de amostra, falsificação do sinal, separar concentração de holders de "não é scam"). É o complemento perfeito ao que D constrói, mas sozinha não é um plano de execução — não tem cronograma, não tem arquitetura, não trata custo/tempo. É análise metodológica de dados, não PRD nem plano de ação.

Ordenando pelo critério que me cabe — traduzir isso em plano executável, com restrição certa identificada e sequência que evita atraso caro — D entrega exatamente isso. A entre os "denunciadores de premissa" é o mais útil como insumo de risco, mas não cumpre o mandato de plano. B e C fazem PRD de arquitetura sólido mas erram a ordem de prioridade (constroem antes de validar). E é rigor estatístico necessário mas incompleto como entrega.

FINAL RANKING:
1. Response D
2. Response A
3. Response E
4. Response B
5. Response C

### Avaliação de [[O Especialista em Dados]]

Ranking: O Especialista em Dados › O Pensador de Primeiros Princípios › O Executor Prático › O Contrariador › O Expansionista

#### Avaliação sob a lente de rigor analítico e evidência

##### Response A
Boa identificação qualitativa de furos estruturais (leaderboard como sinal performático, incompatibilidade de latência no sniping, checagem de scam inútil para tokens novos). Isso é analiticamente correto e relevante. Mas **falha exatamente onde meu papel exige rigor**: não propõe nenhum framework de quantificação — não define tamanho de amostra mínimo, não propõe baseline explícito (buy-and-hold), não estabelece critério numérico de falsificação. Cita "94% de acerto" apenas como exemplo retórico de viés de confirmação, sem construir a contraparte (o que seria preciso medir para não cair nesse viés). Nomeia os vieses de forma implícita no texto, mas nunca os rotula tecnicamente. É uma boa crítica de produto, fraca como análise de dados.

##### Response B
Fortemente alinhada ao meu critério. Redefine o objetivo da v1 como "provar ou refutar com N ≥ algumas centenas de decisões" — linguagem de validação estatística, não de vibe. Propõe explicitamente comparar "Signal Score puro" vs "Signal Score + LLM" (design A/B, controla variável de confusão). Trata slippage como requisito funcional, não nota de rodapé. A pergunta em aberto nº1 ("teste isso com 30 dias de dados históricos antes de escrever código") é exatamente o tipo de pergunta que eu faria. Não inventa números — quando fala de threshold, deixa como pergunta em aberto em vez de chutar. Ponto fraco: não define explicitamente o baseline de "comprar e segurar" nem drawdown máximo como métrica obrigatória.

##### Response C
É a resposta menos alinhada ao meu mandato. Foca em escalabilidade e visão de produto de 12-18 meses, com números soltos e ilustrativos ($500 vs $50k, "12-18 meses") sem rotular como estimativa/chute — viola diretamente minha regra de "número inventado é o pior resultado". Toca en passant em "win-rate mínimo Y%, Sharpe mínimo Z" mas nunca desenvolve quanto, com que amostra, contra qual baseline. É a resposta mais distante de "como sabemos disso?" — está mais preocupada em "como isso escala" do que em "isso é real?".

##### Response D
Muito próxima do meu instinto central: **testar a hipótese com uma planilha antes de construir infraestrutura**. Isso é exatamente a pergunta "o que precisaríamos observar para provar que o sinal NÃO funciona" aplicada de forma prática. Quantifica custo de LLM (US$3-6/rodada, rotulado como estimativa "por baixo", não como fato) — uso correto de estimativa rotulada. Mas comete um deslize que eu apontaria: propõe validar em "10-15 dias corridos", o que é amostra pequena demais para qualquer coisa envolvendo volatilidade de memecoin, e não reconhece isso explicitamente como limitação — trata 10-15 dias como suficiente para decidir "seguir ou parar", o que é exatamente o viés de amostra pequena que eu deveria caçar. Não define baseline formal nem métrica de drawdown.

##### Response E
(Avaliando com o mesmo rigor que aplicaria a qualquer outra.) É a única que separa explicitamente fato / hipótese não testada / chute logo na abertura — inclusive rotulando "não tenho esse número e não vou estimá-lo" quando cabe. Nomeia os quatro vieses do meu mandato de forma explícita e aplicada ao caso concreto (sobrevivência no leaderboard 24h/7d/30d, amostra pequena em "algumas semanas de fictício", confirmação no fluxo LLM→decisão, volume interno da carteira do site vs liquidez on-chain real). Define número concreto de amostra mínima (100 trades fechados, duas condições de mercado), baseline duplo obrigatório (buy-and-hold do mesmo token + cesta aleatória), métrica de drawdown separada de PnL final, e um critério de falsificação pré-registrado (Sharpe consistente ou desativação automática do sinal). Também identifica a lacuna de dado que praticamente ninguém mais citou: registrar os trades que foram *skipados* pelo filtro anti-scam, sem o que é impossível medir falso-positivo/falso-negativo do bubblemaps. Termina com a pergunta operacional certa (quantos sinais/dia existem, porque isso determina se validação leva 10 dias ou 3 meses). É a resposta mais rigorosa em quantificação e mais disciplinada em não inventar números.

FINAL RANKING:
1. Response E
2. Response B
3. Response D
4. Response A
5. Response C

---

## Onde discordei

<!-- O sinal mais valioso: onde o veredito errou, e por quê. -->
