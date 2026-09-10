# PRD — MemeAlpha

> Versão inicial, minha (Claude). Serve de base de trabalho — não foi enviada ao Conselho
> (CLAUDE-CONCIL) para não contaminar o PRD independente que ele vai produzir quando acionado.
> Ver `MemeAlpha-Vault/regras/Conselho so roda sob pedido.md`.

## 1. Problema e objetivo

Memecoins se movem por convicção social antes de fundamentos: quando várias carteiras de
referência ("baleias") compram o mesmo token ao mesmo tempo, isso é sinal — mas também é
exatamente o padrão que um golpe coordenado tenta imitar. Hoje esse cruzamento (quem está
comprando, quem está vendendo, o token é legítimo) é feito manualmente, olhando fomo.family e
bubblemaps.io em abas separadas, e as caças por lançamentos novos dependem de estar de olho em
redes sociais o dia inteiro.

**Objetivo do MemeAlpha:** automatizar esse cruzamento e a caça de sniping, com Claude Code
entrando nas duas únicas etapas que genuinamente precisam de raciocínio (pesquisa de contexto e
descoberta de lançamentos), e todo o resto — tracking contínuo, checagem anti-scam, execução —
rodando sozinho, 24/7, sem depender de uma sessão de chat aberta.

**Fase atual: banca fictícia.** Enquanto o app está em desenvolvimento, todo trade é simulado.
O critério de sucesso não é lucro — é ter histórico e métricas suficientes para saber se vale a
pena, um dia, autorizar dinheiro real (ver `MemeAlpha-Vault/regras/Banca ficticia ate autorizacao explicita.md`).

## 2. As três fontes de sinal

### 2.1 Tracking cruzado de baleias (fomo.family) — contínuo, sem LLM

Um processo de backend com navegador headless próprio (cookies persistidos, login já autenticado
ou renovado via Gmail de teste) lê continuamente:
- **Leaderboard** — traders de referência, ranking por PnL (24h/7d/30d/all).
- **Página de cada token** — buys/sells, buyers/sellers, market cap, volume, liquidez, holders,
  concentração top 10.

Para cada token que aparece nas posições/atividade recente dos traders trackeados, o bot conta
quantos desses traders estão comprando vs. vendendo naquele momento. Muitos comprando = sinal
forte de compra; muitos vendendo = sinal forte de venda. **O limiar exato (quantos, que
proporção, em que janela) é aberto** — ver
`MemeAlpha-Vault/medicoes/Limiar de sinal forte no cruzamento de baleias.md`: só se define
rodando a banca fictícia e comparando configurações, não por achismo hoje.

Esse tracking roda o tempo todo, sem intervenção de LLM por padrão — mas o resultado dele também
alimenta a pesquisa 2x/dia (§2.3), onde a LLM pode analisá-lo com contexto adicional.

### 2.2 Checagem anti-scam (bubblemaps.io) — obrigatória antes de qualquer entrada

Nenhum sinal (contínuo ou de sniping) vira posição simulada sem passar por essa etapa — ver
`MemeAlpha-Vault/regras/Sem checagem anti-scam sem compra.md`. O bot consulta o bubblemaps pelo
endereço do contrato e usa a concentração de holders / clusters de carteiras conectadas como
filtro: acima de um limiar de concentração suspeita, o sinal é descartado (ou rebaixado) antes de
chegar à execução simulada.

### 2.3 Pesquisa via Claude Code — 2x por dia, duas tarefas distintas

O backend abre `claude --dangerously-skip-permissions` como subprocesso (mesmo padrão do
SISYPHOS/ROLLOUTLOUD — ver
`MemeAlpha-Vault/decisoes/ADR 003 - Claude Code elevado 2x por dia via subprocess.md`), duas vezes
ao dia, para:

1. **Research de portfólio** — dado o estado atual do tracking (§2.1): o que as baleias trackeadas
   estão fazendo, contexto de mercado/notícias sobre os tokens já em radar, usando o Agent-Reach
   para varrer Twitter/Reddit/etc. Resultado: contexto qualitativo anexado ao sinal quantitativo,
   e possivelmente ajuste de convicção.
2. **Caça de sniping** — pesquisa aberta na internet (Twitter em especial) por lançamentos novos de
   memecoin com alto potencial: data de lançamento, plataforma, requisitos de participação
   (allowlist, KYC, valor mínimo, etc.). Resultado: candidatos de sniping configurados no app com
   os parâmetros descobertos, prontos para o sinal de compra sniper disparar quando a janela
   abrir.

Essas duas tarefas são o único ponto do sistema que "necessariamente" precisa de LLM com acesso à
internet aberta — o resto é dados estruturados de duas fontes conhecidas.

## 3. Execução (banca fictícia)

- Todo sinal aprovado (passou pelo cruzamento de baleias e pela checagem anti-scam) gera uma
  ordem simulada: compra ou venda, ao preço observado no momento, debitando/creditando o saldo
  fictício.
- Toda ordem, seu contexto (sinal bruto, resultado da checagem anti-scam, pesquisa da LLM se
  houver) e o resultado (PnL realizado/não realizado) ficam no histórico — ver §5.
- Sniping segue a mesma regra: candidato descoberto na caça (§2.3.2) + checagem anti-scam antes de
  disparar a ordem simulada na janela de lançamento.

## 4. Interface

Visual futurista, comportamento incomum — não uma tela de corretora tradicional. Minhas sugestões
concretas (o usuário delegou o "pensar" nos botões):

- **Terminal de sinais em tempo real** — feed tipo "console hacker" com as detecções de cruzamento
  de baleias chegando ao vivo, cada uma com um pulso visual proporcional à força do sinal.
- **Medidor de convicção por token** — um "gauge" combinando cruzamento de baleias + resultado do
  bubblemaps num único indicador visual (não dois números soltos), com estado "aprovado pra banca
  fictícia" vs. "descartado por scam".
- **Radar de sniping** — painel com contagem regressiva até a próxima varredura (2x/dia) e até a
  janela de lançamento de cada candidato descoberto.
- **Botão de pânico / kill-switch** — pausa toda execução simulada instantaneamente; sempre
  visível, nunca escondido em menu.
- **Réplica/timeline** — permite "voltar no tempo" e re-assistir uma sequência de sinais e a
  decisão tomada, para auditar por que o bot entrou ou não em um trade.
- **Toggle de banca** — indicador permanente e impossível de ignorar de que o dinheiro é fictício
  (evita qualquer confusão futura entre modo simulado e real).
- Estética: tema escuro, neon, tipografia monoespaçada no feed de sinais — diferente o suficiente
  de dashboards cripto genéricos (tipo DEX Screener/GeckoTerminal).

## 5. Dados, logs e métricas

Storage local (SQLite), fora do git:
- **Trades simulados**: timestamp, token, lado, tamanho, preço, sinal de origem, resultado da
  checagem anti-scam, PnL.
- **Histórico de pesquisa (§2.3.1)**: o que foi perguntado, o que voltou, ajuste de convicção
  aplicado (se houver).
- **Histórico de sniping (§2.3.2)**: candidatos descobertos, fonte de descoberta, se o sniping foi
  disparado, resultado.

Esse histórico é a base para responder as perguntas em
`MemeAlpha-Vault/medicoes/` (limiar de sinal forte, melhores fontes de sniping) — não são
respondidas por suposição, são respondidas rodando o sistema e olhando os dados.

## 6. Arquitetura técnica (resumo)

Ver `MemeAlpha-Vault/Arquitetura.md` e os ADRs em `MemeAlpha-Vault/decisoes/` para o raciocínio
completo.

- **Backend**: Python (FastAPI). Playwright (ou Obscura, se fingerprint/Cloudflare bloquearem o
  Playwright puro — ver `MemeAlpha-Vault/armadilhas/Fingerprint e Cloudflare podem bloquear o headless.md`)
  para o navegador headless do tracking/checagem. Scheduler próprio para as duas rodadas diárias de
  Claude Code. SQLite para o storage.
- **Frontend**: TypeScript + React.
- **Ferramentas de apoio ao desenvolvimento** (fora do runtime): Agent-Reach (pesquisa
  social/web para o Claude Code), public-apis (referência de fontes de dados), CLAUDE-CONCIL
  (conselho, sob pedido).

## 7. Fora de escopo (v1)

- Execução real de compra/venda ou conexão de carteira com fundos reais.
- Múltiplos usuários / multi-tenant.
- Suporte a exchanges centralizadas (CEX) — o foco é on-chain via fomo.family.

## 8. Riscos

- **Bloqueio por fingerprint/anti-bot** nas duas fontes de dados — mitigação candidata: Obscura.
- **Cookies expirando** — precisa de fluxo de renovação (login com o Gmail de teste) sem
  intervenção manual constante.
- **Falso sinal por manipulação coordenada** — é exatamente o que a checagem anti-scam existe para
  reduzir, mas não elimina o risco (ver `MemeAlpha-Vault/regras/Sem checagem anti-scam sem compra.md`).
- **Custo/tempo de cada rodada de Claude Code** — dispara pesquisa real (Agent-Reach, web), então
  cada rodada tem custo de tempo (minutos) e de créditos de ferramentas de terceiros usadas pelo
  Agent-Reach; 2x/dia por design para manter isso controlado.

## 9. Perguntas em aberto

Ver `MemeAlpha-Vault/medicoes/` — nenhuma travada por achismo, todas dependem de rodar o sistema:
limiar de sinal forte, melhores fontes de sniping por taxa de acerto.
