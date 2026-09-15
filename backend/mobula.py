"""Cliente da API da Mobula - historico de preco (OHLCV) por token.

E a fonte que o proprio fomo.family usa por baixo do grafico (descoberto
olhando o trafego da pagina de token). A chave e do usuario, criada em
admin.mobula.io e guardada CIFRADA em ~/.memealpha/secrets/ - nunca em
arquivo do repositorio.

Dois detalhes que custaram tentativa:

1. A API fica atras de Cloudflare e responde **403 error code 1010** para
   cliente sem cara de navegador. Um User-Agent de Chrome resolve - nao e
   burlar protecao, e identificar-se como cliente HTTP normal para nao cair
   na heuristica de "sem UA = bot ruim".
2. O endpoint que a pagina do fomo.family chama (`mobula-api.fomo.family`)
   e um proxy que usa a credencial DELES. Usar aquele endpoint seria gastar
   cota de terceiro; aqui vai direto em `api.mobula.io` com a chave propria.

A Mobula cobre a Robinhood Chain (`evm:4663`), que e onde esta a maior parte
do movimento de baleia do bot.
"""

import json
import time
import urllib.error
import urllib.parse
import urllib.request

from . import secrets_crypto

BASE = "https://api.mobula.io"
CHAIN_IDS = {
    "robinhood": "evm:4663",
    "polygon": "evm:137",
    "bnb": "evm:56",
    "base": "evm:8453",
    "solana": "solana",
    # ethereum saiu das redes operadas, mas continua aqui: token de eth ja
    # coletado precisa seguir sendo precificado para a medicao nao ficar cega.
    "ethereum": "evm:1",
}
_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/141.0.0.0 Safari/537.36"
)


_PERIODO_MS = {
    "1m": 60_000, "5m": 300_000, "15m": 900_000, "30m": 1_800_000,
    "1h": 3_600_000, "4h": 14_400_000, "1d": 86_400_000,
}


class SemChave(RuntimeError):
    pass


class LimiteDeTaxa(RuntimeError):
    """A Mobula recusou por limite de taxa e as tentativas acabaram.

    Existe para separar **"nao tem"** de **"nao consegui ler"** - a regra do
    projeto que ja foi quebrada cinco vezes por fontes que devolvem resposta
    plausivel em vez de erro. Antes, retry esgotado virava `None`, que os
    chamadores leem como "token sem historico": um estudo rodado com o limite
    estourado concluia que 138 de 200 lancamentos estavam mortos quando na
    verdade a resposta nunca chegou. Quem chama decide o que fazer - o runner
    tenta de novo no proximo ciclo, um estudo precisa PARAR e refazer devagar.
    """


# Quantas vezes o limite de taxa mordeu desde que o processo subiu. O runner
# olha isto pra avisar quando a cota esta sendo estourada de verdade.
batidas_de_limite = 0

# Freio que o proprio cliente aperta quando leva 429, e solta devagar quando
# para de levar. Existe porque nao adianta so REPORTAR o limite: um estudo em
# lote pede centenas de tokens seguidos e, sem freio, gasta as 4 tentativas de
# cada um batendo na parede - 52 segundos por token para no fim nao ler nada.
# Aperta rapido (dobra) e solta devagar (meio segundo por acerto), que e o
# jeito de achar o ritmo sustentavel sem precisar saber qual e a cota.
_PAUSA_EXTRA_MAXIMA = 20.0
_pausa_extra = 0.0


def ritmo_atual() -> float:
    """Quanto o cliente esta se segurando, em segundos por chamada."""
    return _pausa_extra


def chave() -> str | None:
    return secrets_crypto.load_secret("mobula_api_key")


def _get(path: str, params: dict, pausa: float = 0.35) -> dict | None:
    """None quando a API respondeu e nao tinha o dado.

    **Levanta `LimiteDeTaxa`** quando as tentativas acabaram em 429/503 - esse
    caso NAO e ausencia de dado, e ausencia de resposta, e confundir os dois
    faz estudo mentir com cara de resultado."""
    api_key = chave()
    if not api_key:
        raise SemChave("chave da Mobula nao configurada (~/.memealpha/secrets/mobula_api_key.enc)")

    url = f"{BASE}{path}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": api_key,
            "User-Agent": _UA,
            "Accept": "application/json",
            "Accept-Language": "en-US,en;q=0.9",
        },
    )

    # O plano gratuito limita por minuto e devolve 429. Engolir isso e
    # reportar "sem dado" faria um estudo dizer que token nao tem historico
    # quando so faltou esperar - ja aconteceu aqui, com 19 de 35 tokens.
    global batidas_de_limite, _pausa_extra
    limitado = False
    for tentativa in range(4):
        time.sleep(pausa + _pausa_extra)
        try:
            with urllib.request.urlopen(req, timeout=30) as resposta:
                dados = json.loads(resposta.read().decode("utf-8"))
                _pausa_extra = max(0.0, _pausa_extra - 0.5)
                return dados
        except urllib.error.HTTPError as erro:
            if erro.code in (429, 503):
                limitado = True
                _pausa_extra = min(_PAUSA_EXTRA_MAXIMA, _pausa_extra * 2 + 1)
                time.sleep(5 * (tentativa + 1))
                continue
            return None
        except Exception:
            time.sleep(2 * (tentativa + 1))
    if limitado:
        batidas_de_limite += 1
        raise LimiteDeTaxa(f"limite de taxa da Mobula em {path} (4 tentativas)")
    return None


def detalhes(chain: str, address: str) -> dict | None:
    dados = _get("/api/2/token/details", {"chainId": CHAIN_IDS.get(chain, chain), "address": address})
    return (dados or {}).get("data")


def ohlcv(
    chain: str,
    address: str,
    period: str = "1h",
    desde_ms: int | None = None,
    ate_ms: int | None = None,
    quantidade: int = 300,
) -> list[dict]:
    """Candles [{time, open, high, low, close, volume}], mais antigo primeiro.

    `period` aceita o que a Mobula aceita ('1m', '5m', '15m', '1h', '1d'...).
    Lista vazia = sem dado (token sem par, fora de cobertura, ou janela vazia).
    """
    params = {
        "address": address,
        "chainId": CHAIN_IDS.get(chain, chain),
        "period": period,
        "usd": "true",
        "amount": quantidade,
    }
    if desde_ms is not None:
        params["from"] = desde_ms
        # `from` SOZINHO e ignorado pela API - ela devolve os candles mais
        # recentes como se nada tivesse sido pedido, o que faz um estudo "desde
        # o lancamento" medir silenciosamente a janela errada. So com `to`
        # junto a janela e respeitada. Fecha automaticamente se quem chamou
        # nao passou.
        if ate_ms is None:
            ate_ms = desde_ms + quantidade * _PERIODO_MS.get(period, 3_600_000)
    if ate_ms is not None:
        params["to"] = ate_ms

    dados = _get("/api/2/token/ohlcv-history", params)
    itens = (dados or {}).get("data") if isinstance(dados, dict) else None
    if not isinstance(itens, list):
        return []

    # a API devolve chaves curtas (t/o/h/l/c/v); normaliza aqui pra nenhum
    # chamador depender do apelido que a Mobula escolheu.
    candles = []
    for bruto in itens:
        if not isinstance(bruto, dict):
            continue
        tempo = bruto.get("t", bruto.get("time"))
        if tempo is None:
            continue
        candles.append(
            {
                "time": int(tempo),
                "open": bruto.get("o", bruto.get("open")),
                "high": bruto.get("h", bruto.get("high")),
                "low": bruto.get("l", bruto.get("low")),
                "close": bruto.get("c", bruto.get("close")),
                "volume": bruto.get("v", bruto.get("volume")),
            }
        )
    candles.sort(key=lambda c: c["time"])
    return candles


# Campos do /token/details que interessam ao bot. A Mobula ja entrega pronto
# muita coisa que estavamos raspando de outro lugar: data de nascimento,
# launchpad de origem com nome, ATH calculado, concentracao de holders e
# contagem de tipos de trader (sniper, insider, bundler, smart, pro).
def resumo_do_token(chain: str, address: str) -> dict | None:
    """Recorte util do /token/details, com os nomes que o resto do codigo usa.

    None quando a Mobula nao conhece o token (ou nao respondeu) - e diferente
    de "token sem historico", entao quem chama nao deve concluir nada alem de
    "nao sei" a partir disto.
    """
    d = detalhes(chain, address)
    if not d:
        return None
    fonte = d.get("sourceMetadata") or {}
    return {
        "symbol": d.get("symbol"),
        "name": d.get("name"),
        "preco_usd": d.get("priceUSD"),
        "market_cap_usd": d.get("marketCapUSD"),
        "liquidez_usd": d.get("liquidityUSD"),
        "holders": d.get("holdersCount"),
        "top10_pct": d.get("top10HoldingsPercentage"),
        "security_score": d.get("securityScore"),
        "rank": d.get("rank"),
        "cexs": len(d.get("cexs") or []),
        # nascimento e origem
        "criado_em": d.get("createdAt"),
        "bonded_em": d.get("bondedAt"),
        "launchpad": fonte.get("name") or d.get("source"),
        "launchpad_fabrica": d.get("sourceFactory"),
        "launchpad_url": d.get("launchpadUrl"),
        "deployer": d.get("deployer"),
        "deployer_tokens": d.get("deployerTokensCount"),
        # extremos ja calculados pela Mobula
        "ath_usd": d.get("athUSD"),
        "ath_em": d.get("athDate"),
        "atl_usd": d.get("atlUSD"),
        "atl_em": d.get("atlDate"),
        # rotulos de participante
        "snipers": d.get("snipersCount"),
        "snipers_pct": d.get("snipersHoldingsPercentage"),
        "insiders": d.get("insidersCount"),
        "bundlers": d.get("bundlersCount"),
        "smart_traders": d.get("smartTradersCount"),
        "pro_traders": d.get("proTradersCount"),
    }
