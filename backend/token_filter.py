"""Filtro de memecoin. O MemeAlpha existe pra tradear memecoin, nao pra
seguir baleias comprando ETH, stablecoin, acao tokenizada ou mercado de
previsao so porque esses ativos tambem aparecem nas carteiras trackeadas no
fomo.family (rede permissionless - qualquer ativo pode estar la, ver
MemeAlpha-Vault/regras/Nunca identificar token por ticker).

Heuristica, nao ciencia exata: combina uma lista de exclusao (ativos
"majors"/estabelecidos que aparecem com frequencia) com um teto de market
cap (nenhum memecoin de verdade chega no patamar de bilhoes que um ETH/BTC
bridgeado atinge). Falso negativo (excluir um memecoin legitimo por engano)
e aceitavel aqui - falso positivo (tradear ETH achando que e memecoin) e o
erro que motivou este arquivo.
"""

import re

from . import config

# Simbolos que representam ativos estabelecidos/bridgeados, stablecoins, ou
# que sao a unidade de conta/gas do proprio app - nunca memecoin, mesmo que
# o ticker apareca identico a um memecoin em outra chain (que ai sim seria
# outro contrato, tratado por endereco - isso aqui e so o primeiro filtro
# grosso pelo simbolo mais comum de cada um).
EXCLUDED_SYMBOLS = {
    "ETH", "WETH", "BTC", "WBTC", "SOL", "WSOL", "BNB", "MATIC", "AVAX",
    "USDT", "USDC", "DAI", "USD", "USDS", "FDUSD",
}

# xStocks / acoes tokenizadas (ex.: AAPLX, MSFTX, PLTRX, TSLAX) - ticker de
# acao real com sufixo X. Falso positivo possivel (memecoin que termine em X
# por coincidencia) e aceito.
_STOCK_TOKEN_RE = re.compile(r"^[A-Z]{2,6}X$")

# Mercados de previsao / plataformas, nao memecoin.
EXCLUDED_SYMBOL_SUBSTRINGS = ("POLYMARKET", "KALSHI")

# Nenhum memecoin de verdade opera nessa escala (ETH bridgeado passa de
# $200B; a maior memecoin observada nesta sessao, PONS, tinha ~$650M).
MAX_MEMECOIN_MARKET_CAP_USD = getattr(config, "MAX_MEMECOIN_MARKET_CAP_USD", 2_000_000_000)


def is_probable_memecoin(symbol: str | None, market_cap_usd: float | None = None) -> tuple[bool, str]:
    """Retorna (passa_no_filtro, motivo). Roda ANTES do Scam Gate - e mais
    barato e corta de vez ativos que nem deveriam estar em consideracao."""
    if not symbol:
        return False, "sem simbolo resolvido - nao da pra aplicar o filtro com seguranca"

    sym = symbol.strip().upper()

    if sym in EXCLUDED_SYMBOLS:
        return False, f"'{sym}' esta na lista de ativos estabelecidos/stablecoin, nao memecoin"

    if _STOCK_TOKEN_RE.match(sym):
        return False, f"'{sym}' parece ser acao tokenizada (padrao xStocks), nao memecoin"

    if any(s in sym for s in EXCLUDED_SYMBOL_SUBSTRINGS):
        return False, f"'{sym}' parece ser token de mercado de previsao, nao memecoin"

    if market_cap_usd is not None and market_cap_usd > MAX_MEMECOIN_MARKET_CAP_USD:
        return False, f"market cap ${market_cap_usd:,.0f} acima do teto de memecoin (${MAX_MEMECOIN_MARKET_CAP_USD:,.0f})"

    return True, "ok"
