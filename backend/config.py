"""Configuracao do MemeAlpha. Numeros marcados como CHUTE INICIAL sao definidos
como ponto de partida operavel, nao como resultado medido - ver
MemeAlpha-Vault/medicoes/. Ajustar depois de rodar e olhar o historico, nunca
por achismo continuado.
"""

import os

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Segredos e sessao do navegador ficam fora da arvore do projeto - ver
# MemeAlpha-Vault/decisoes/ADR 010.
MEMEALPHA_HOME = os.path.expanduser("~/.memealpha")
STORAGE_STATE_PATH = os.path.join(MEMEALPHA_HOME, "secrets", "fomo_storage_state.json")

# Dados (banca ficticia, historico, logs) - fora do git, ver .gitignore.
DATA_DIR = os.path.join(ROOT_DIR, "data")
DB_PATH = os.path.join(DATA_DIR, "memealpha.db")
DATABASE_URL = f"sqlite:///{DB_PATH}"

# Kill switch: presenca do arquivo pausa toda execucao simulada nova (o
# runner continua coletando dado, so para de abrir posicao). A GUI liga/
# desliga isso via API - ver backend/api.py.
KILL_SWITCH_PATH = os.path.join(DATA_DIR, "kill_switch.flag")

# Porta onde o dashboard/API sobe.
API_PORT = 8420

FOMO_BASE_URL = "https://fomo.family"
BUBBLEMAPS_BASE_URL = "https://v2.bubblemaps.io"

# headless=True e bloqueado pelo fomo.family mesmo com sessao valida - ver
# MemeAlpha-Vault/armadilhas/Fingerprint e Cloudflare podem bloquear o headless.md
BROWSER_HEADLESS = False
BROWSER_OFFSCREEN_POSITION = (-2400, -2400)
BROWSER_VIEWPORT = {"width": 1400, "height": 900}

# --- Classificacao de carteiras (CHUTE INICIAL) ---
URGENTE_MIN_FOLLOWERS = 5000
EMERGENTE_MAX_FOLLOWERS = 500
CATEGORIA_MIN_TRADES = 20  # evita classificar por 1-2 trades de sorte
CATEGORIA_MIN_PNL_USD = 1000  # PnL all-time minimo pra contar como "comprovado"

# quantas carteiras do leaderboard visitar por ciclo (perfil = followers + swaps).
# visitar as 150 a cada ciclo e caro; comeca pequeno e escala depois de validar
# que o pipeline roda estavel - ver PRD.md Fase 1.
PROFILE_REFRESH_TOP_N = 20
PROFILE_REFRESH_MAX_AGE_HOURS = 6

# --- Categoria Cruzamento: Signal Score ---
CRUZAMENTO_MIN_LIQUIDITY_USD = 25_000
CRUZAMENTO_MIN_WALLETS = 4
CRUZAMENTO_MIN_INDEPENDENCE_SUM = 3.0
CRUZAMENTO_SCORE_BUY_THRESHOLD = 0.60
CRUZAMENTO_SCORE_SELL_THRESHOLD = -0.50
CRUZAMENTO_DECAY_TAU_MINUTES = 30
CRUZAMENTO_STOP_LOSS_PCT = -0.35
CRUZAMENTO_TAKE_PROFIT_PCT = 0.80
CRUZAMENTO_TIME_STOP_HOURS = 48
CRUZAMENTO_MAX_POSITION_PCT_OF_BANKROLL = 0.05

# --- Categoria Urgente ---
URGENTE_TAKE_PROFIT_PCT_DEFAULT = 1.00  # ~100%, sugestao ajustavel na interface
URGENTE_MAX_POSITION_PCT_OF_BANKROLL = 0.02
# PRD nao definia stop-loss pra essa categoria; adicionado aqui pra nao deixar
# posicao aberta sangrando pra sempre sem saida - CHUTE INICIAL, nao decisao
# do PRD. Ver MemeAlpha-Vault/medicoes/.
URGENTE_STOP_LOSS_PCT = -0.50

# --- Categoria Emergentes ---
EMERGENTE_TAKE_PROFIT_PCT_DEFAULT = 1.00  # mesmo ponto de partida da Urgente ate medir diferente
EMERGENTE_MAX_POSITION_PCT_OF_BANKROLL = 0.02
EMERGENTE_STOP_LOSS_PCT = -0.50  # mesmo CHUTE INICIAL da Urgente

# --- Simulacao / slippage (PRD.md secao 7) ---
MAX_POSITION_PCT_OF_POOL_LIQUIDITY = 0.01
SIMULATED_FEE_PCT = 0.005

# --- Banca ficticia ---
# Pergunta em aberto no PRD (secao 14, item 5). Ponto de partida.
FICTITIOUS_STARTING_CASH_USD = 10_000

# --- Filtro de memecoin (backend/token_filter.py) ---
# Nenhum memecoin de verdade chega nessa escala - acima disso e ativo
# estabelecido/bridgeado (ETH, BTC, etc.), nao memecoin. CHUTE INICIAL.
MAX_MEMECOIN_MARKET_CAP_USD = 2_000_000_000

# --- Claude Code (PRD.md secao 6): pesquisa de portfolio + snipe discovery,
# 2x/dia cada. CLI aberto com --dangerously-skip-permissions (autorizado
# pelo usuario, mesmo padrao do SISYPHOS/ROLLOUTLOUD) e com ferramentas
# LIGADAS (ao contrario do CLAUDE-CONCIL, que desliga de proposito) - aqui
# a pesquisa de verdade na internet via Agent-Reach e o ponto todo.
CLAUDE_MODEL = "sonnet"
# PRD.md descreve 2x/dia (12h); usuario pediu pra comecar em 1x/dia (24h) -
# ajustavel depois que o custo/tempo real por rodada for medido. Ver ADR 018.
RESEARCH_INTERVAL_HOURS = 24
CLAUDE_TIMEOUT_SECONDS = 600  # pesquisa com ferramentas demora mais que geracao pura de texto
CLAUDE_MAX_BUDGET_USD = 2.0  # teto de gasto por chamada, --max-budget-usd

# --- Categoria Sniping (PRD.md secao 5) ---
SNIPE_MAX_POSITION_PCT_OF_BANKROLL = 0.01  # teto 1% - INSUFFICIENT_HISTORY quase sempre
SNIPE_MIN_CONFIDENCE = 0.5  # abaixo disso o Discovery nao vira snipe_target
SNIPE_TARGET_MAX_AGE_HOURS = 48  # sem resolver contrato depois disso, expira

# --- Categoria Relampago (segundo sniper, ver ADR 020) ---
# Token ainda NAO lancado na descoberta - compra assim que resolver e vende
# quase no mesmo instante, pra pegar so o pump inicial. CHUTE INICIAL, ainda
# mais especulativo que o sniping normal - por isso teto de posicao igual
# ou menor, e a saida roda dentro da propria funcao de compra (nao espera o
# proximo ciclo do loop, que seria devagar demais pro proposito).
RELAMPAGO_MAX_POSITION_PCT_OF_BANKROLL = 0.01
RELAMPAGO_MAX_HOLD_SECONDS = 300  # 5 min - depois disso vende de qualquer jeito
RELAMPAGO_POLL_SECONDS = 15  # confere preco a cada 15s durante a janela
RELAMPAGO_TAKE_PROFIT_PCT = 0.20  # vende ao primeiro +20% - e pra pegar o pump, nao segurar
RELAMPAGO_STOP_LOSS_PCT = -0.15

# --- Scam Gate ---
SCAM_GATE_MIN_TOKEN_AGE_HOURS = 6  # abaixo disso: INSUFFICIENT_HISTORY
SCAM_GATE_TOP10_SUSPECT_PCT = 40.0  # acima disso: SUSPECT
SCAM_GATE_TOP10_BLOCKED_PCT = 70.0  # acima disso: BLOCKED

# Bloquear SUSPECT deixaria o pipeline inteiro sem operar (nunca executaria
# trade nenhum) - como aqui e banca FICTICIA (risco real zero), a politica v1
# e: so BLOCKED impede o trade simulado; SUSPECT opera, mas fica marcado no
# motivo do trade para analise. Isso MUDA quando dinheiro real entrar em cena
# (PRD.md secao 9): ai sim exige CLEAN de verdade.
SCAM_GATE_BLOCK_ONLY_ON_SIMULATION = True

# --- Porta B do Scam Gate (verificacao de contrato, ver backend/contract_check.py) ---
# honeypot.is so cobre um punhado de EVM chains - a Robinhood Chain (a mais
# usada hoje pelo bot) NAO esta entre elas, confirmado testando na pratica
# (chainID 4663 -> "Invalid chain"). Chain fora deste mapa reporta
# NOT_AVAILABLE, nunca um veredito inventado - ver ADR 021.
HONEYPOT_IS_CHAIN_IDS = {
    "ethereum": 1,
    "eth": 1,
    "bsc": 56,
    "bnb": 56,
    "base": 8453,
    "arbitrum": 42161,
    "polygon": 137,
    "avalanche": 43114,
    "fantom": 250,
}
SOLANA_CHAIN_SLUGS = {"solana", "sol"}
SOLANA_RPC_URL = "https://api.mainnet-beta.solana.com"
CONTRACT_CHECK_TIMEOUT_SECONDS = 10
# sell tax igual ou acima disso conta como red flag da Porta B, mesmo sem
# honeypot.is marcar isHoneypot=true (token ainda "vendavel" mas drenando a
# posicao na saida). CHUTE INICIAL - ver MemeAlpha-Vault/medicoes/.
CONTRACT_CHECK_SELL_TAX_SUSPECT_PCT = 50.0

# --- Baselines e gate de validacao (PRD.md secao 10) ---
# tokens de comparacao sorteados por trade fechado pra formar a "cesta
# aleatoria" - CHUTE INICIAL, limitado pelo que a gente ja tem TokenSnapshot
# no periodo (nem sempre da pra formar a cesta cheia).
BASELINE_RANDOM_BASKET_SIZE = 5
# minimo de trades fechados por categoria antes do gate poder desligar algo -
# PRD.md secao 10, escrito no codigo de proposito, nao no humor do momento.
VALIDATION_GATE_MIN_TRADES = 100

# --- Login no fomo.family (backend/session_login.py) ---
# Perfil do Chrome de verdade onde a sessao logada mora. O storage_state
# cifrado sai daqui - ver ADR 010 (quem digita a senha continua sendo o
# usuario, numa janela de Chrome normal; o bot so abre e recolhe).
BROWSER_PROFILE_DIR = os.path.join(MEMEALPHA_HOME, "browser-profile")
# porta de debug usada pra acompanhar a janela de login e detectar sozinho
# quando o login terminou. Se estiver ocupada, o fluxo cai no plano B
# ("faca o login e feche a janela") em vez de falhar.
LOGIN_CDP_PORT = 9333
LOGIN_WINDOW_TIMEOUT_SECONDS = 600  # 10 min pra concluir o login antes de desistir da espera
LOGIN_WINDOW_POSITION = (120, 60)  # esta janela e PRA ser vista, ao contrario da do runner
LOGIN_WINDOW_SIZE = (1200, 900)
LOGIN_LOCK_PATH = os.path.join(MEMEALPHA_HOME, "login_window.lock")
