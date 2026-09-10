---
tags: [decisao]
---

# ADR 018 — Fase 3: pesquisa via Claude Code (A/B) e sniping (Discovery + Trigger)

**Decisão:** implementei as duas partes da Fase 3 juntas, a pedido do usuário.

## Pesquisa de portfólio (PRD.md RF5, §6)

- `backend/claude_research.py::run_portfolio_research()` roda a cada 12h (`RESEARCH_INTERVAL_HOURS`)
  por categoria de whale-tracking. Monta a whitelist (`radar_tokens()` - todo token com posição
  aberta em qualquer categoria/portfolio A), manda pro Claude Code, e só aceita de volta itens cujo
  `contract_address` bate exatamente com a whitelist - item fora dela é descartado e logado, nunca
  vira sinal (fecha o vetor de prompt injection via resultado de busca malicioso, PRD.md RF5).
- **A/B de verdade agora**: `Position`, `Trade` e `FictitiousWallet` ganharam a coluna `portfolio`
  (`A`/`B`). Portfolio A é o comportamento que já existia (compra sempre no sinal puro). Portfolio B
  só compra/vende um token do radar se o Claude Code também recomendar aquela ação - nunca abre
  posição em token fora da whitelist. `init_db()` semeia 7 carteiras: urgente/emergentes/cruzamento
  × A/B, mais sniping (só A, sem A/B - ver abaixo).

## Sniping (PRD.md RF6, §5) — Discovery separado de Trigger

- **Discovery** (`run_snipe_discovery()`, mesmo intervalo de 12h): pede pro Claude Code caçar
  lançamentos novos na internet (Agent-Reach). Cada candidato com `confidence >= SNIPE_MIN_CONFIDENCE`
  e que passa no filtro de memecoin (nome, não só contrato - ver `token_filter.py`) vira uma linha
  em `SnipeTarget`, normalmente **sem contrato ainda** (é descoberta, não confirmação).
- **Trigger** (`check_snipe_triggers()`, roda todo ciclo, sem LLM, determinístico): para cada
  `SnipeTarget` pendente, tenta resolver o contrato via `fomo_client.search_token_by_name()` (a
  mesma busca do site usada pra resolver símbolo de swap - dobra como "esse token já lançou?").
  Resolvido, passa pelo Scam Gate normal (`token_age_hours=0.0`, trata `INSUFFICIENT_HISTORY` como
  esperado, não erro) e executa a compra simulada. Alvo sem resolver por mais de
  `SNIPE_TARGET_MAX_AGE_HOURS` (48h) expira.
- Categoria `sniping` não tem A/B - o Discovery já É a etapa de LLM (PRD.md §5 não pede A/B pra
  sniping, só pra pesquisa de portfólio).

## Claude CLI: flags diferentes do CLAUDE-CONCIL, de propósito

`backend/claude_research.run_claude_task()` usa `-p --output-format json --dangerously-skip-permissions
--no-session-persistence --max-budget-usd 2.0 --json-schema <schema> --append-system-prompt <...>`
- **Sem `--tools ""`** (o CLAUDE-CONCIL desliga de propósito) - aqui as ferramentas continuam
  ligadas, é o ponto todo (pesquisa de verdade via Agent-Reach).
- **Sem `--disable-slash-commands`** - esse flag desliga *todas as skills*, incluindo a do
  Agent-Reach que acabamos de instalar (ver ADR anterior sobre Agent-Reach). Descoberto lendo a
  ajuda do CLI com atenção, não por tentativa e erro.
- `--append-system-prompt` (não `--system-prompt`) - queremos ADICIONAR instrução de "responda só
  o JSON" ao prompt padrão do Claude Code (que já sabe usar ferramentas), não substituir o prompt
  padrão como o CLAUDE-CONCIL faz pras personas.
- `--json-schema` valida a estrutura direto no CLI, mais confiável que regex em texto livre.

**Testado de verdade:** chamada simples (pergunta trivial) funcionou de ponta a ponta - JSON
estruturado voltou certo, custou ~$0.14. Achei e corrigi um bug de encoding no caminho: no Windows
o `claude` escreve stdout na codepage do console (cp1252 aqui), não UTF-8 - decodificar direto como
UTF-8 comia os acentos. `claude_research._decode()` tenta UTF-8 primeiro, cai pra cp1252 se falhar.

**Não testei ainda com pesquisa real usando ferramentas** (Agent-Reach/web) - isso só vai acontecer
de verdade na primeira vez que o loop rodar com este código, porque `should_run()` dispara
imediatamente na ausência de qualquer `ResearchRun` anterior. Pode demorar até `CLAUDE_TIMEOUT_SECONDS`
(600s) e vai aparecer no dashboard (painel "Pesquisa via Claude Code").

## O que ainda falta desta fase

- Confidence da LLM não pondera tamanho de posição (v1: é gate binário buy/sell/hold, não ajuste
  fino) - PRD.md fala em "sinal + ajuste da LLM", este v1 é mais "sinal + confirmação da LLM".
  Registrar como possível refinamento futuro, não decisão fechada.
  - Stop-loss/take-profit da categoria sniping são CHUTE INICIAL (-60%/+200%/72h), sem base no PRD.
