"""Cliente do fomo.family. Sem API publica (ver
MemeAlpha-Vault/decisoes/ADR 011) - le o DOM renderizado via Playwright,
usando innerText (respeita quebras de layout) em vez de textContent bruto.

headless=True e bloqueado pelo site mesmo com sessao valida; a solucao que
funciona e headful com a janela fora da tela - ver ADR 010.
"""

import re
import time
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

from .models import utcnow

from playwright.sync_api import BrowserContext, Page, sync_playwright

from . import config, secrets_crypto


@contextmanager
def browser_context():
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=config.BROWSER_HEADLESS,
            channel="chrome",
            args=[
                f"--window-position={config.BROWSER_OFFSCREEN_POSITION[0]},"
                f"{config.BROWSER_OFFSCREEN_POSITION[1]}",
                f"--window-size={config.BROWSER_VIEWPORT['width']},{config.BROWSER_VIEWPORT['height']}",
            ],
        )
        state = secrets_crypto.load_storage_state()
        ctx = browser.new_context(
            storage_state=state,  # dict em memoria, nunca um caminho de arquivo em texto puro (ADR 021)
            viewport=config.BROWSER_VIEWPORT,
            # O site e localizado e segue o idioma do navegador - num Chrome
            # pt-BR ele vem em portugues ("Ranking", "Alertas", "Depositar")
            # e TODO parser deste arquivo, que casa texto em ingles, para de
            # achar qualquer coisa. Pinar en-US aqui e o que mantem o DOM
            # estavel - ver MemeAlpha-Vault/armadilhas/O site vem no idioma
            # do navegador.md
            locale="en-US",
            extra_http_headers={"Accept-Language": "en-US,en;q=0.9"},
        )
        try:
            yield ctx
        finally:
            ctx.close()
            browser.close()


# Nav de quem esta logado, nos dois idiomas que a gente ja viu o site servir.
# Os contextos do bot pinam en-US (browser_context acima), mas a janela de
# login e o Chrome do usuario, no idioma dele - e essa mesma funcao e quem
# detecta o fim do login la (backend/session_login.py).
_LOGGED_IN_MARKERS = [("Alerts", "Leaderboard"), ("Alertas", "Ranking")]
_LOGGED_OUT_MARKERS = ("Couldn", "Login", "Entrar")


def is_logged_in(page: Page) -> bool:
    body = page.inner_text("body")
    if any(marker in body for marker in _LOGGED_OUT_MARKERS):
        return False
    return any(all(marker in body for marker in group) for group in _LOGGED_IN_MARKERS)


_MONEY_RE = re.compile(r"[-+]?\$?([\d,]+\.?\d*)")


def _parse_money(text: str | None) -> float | None:
    if not text:
        return None
    m = _MONEY_RE.search(text.replace(",", ""))
    if not m:
        return None
    try:
        value = float(m.group(1))
    except ValueError:
        return None
    return -value if text.strip().startswith("-") else value


def _parse_compact_number(text: str | None) -> float | None:
    """'131,534' -> 131534.0 ; '2.6K' -> 2600.0 ; '70+' -> 70.0"""
    if not text:
        return None
    text = text.strip().rstrip("+").replace(",", "")
    m = re.match(r"([\d.]+)\s*([KMB]?)", text)
    if not m:
        return None
    num = float(m.group(1))
    mult = {"K": 1_000, "M": 1_000_000, "B": 1_000_000_000}.get(m.group(2), 1)
    return num * mult


def _parse_relative_time(text: str) -> datetime | None:
    m = re.match(r"(\d+)\s*([smhd])$", text.strip())
    if not m:
        return None
    n, unit = int(m.group(1)), m.group(2)
    delta = {"s": timedelta(seconds=n), "m": timedelta(minutes=n), "h": timedelta(hours=n), "d": timedelta(days=n)}[unit]
    return utcnow() - delta


_RANK_LINE_RE = re.compile(r"^(\d+)\.$")


def parse_leaderboard_row(lines: list[str]) -> dict:
    """Extrai rank/nome/PnL/trades das linhas de UMA linha do leaderboard.

    Separado de get_leaderboard pra dar pra testar sem navegador - este
    parser ja errou feio uma vez e o erro passou meses despercebido.

    O layout NAO e fixo: as linhas fora do podio comecam com a posicao
    ("12."), as do podio nao (o site poe medalha no lugar). Fatiar por
    indice (`lines[2:-1]`) por isso pegava o @handle junto, e como o regex
    de dinheiro aceita o primeiro numero que encontrar, o PnL de quem tem
    digito no handle virava lixo: @trencHog8 -> $8, @cryptochi3f_ -> $3,
    @0xAvast -> $0 (PnL real: $863k, $1.3M, $2.1M). Efeito: as carteiras
    MAIORES ficavam abaixo de CATEGORIA_MIN_PNL_USD e nunca eram
    classificadas - o bot ignorava justamente quem ele existe pra seguir.

    Por isso aqui nada e por posicao: o rank e a linha que casa "N.", o
    nome e a primeira linha que nao e rank nem @handle, o PnL e a primeira
    linha com "$", e trades e a ultima (se nao for a do "$").
    """
    lines = [l.strip() for l in lines if l and l.strip()]

    rank = None
    if lines and (m := _RANK_LINE_RE.match(lines[0])):
        rank = int(m.group(1))
        lines = lines[1:]

    display_name = next((l for l in lines if not l.startswith("@")), None)

    pnl_usd = None
    for i, line in enumerate(lines):
        if "$" not in line:
            continue
        value = _parse_money(line)
        if value is not None:
            # o sinal vem em linha propria ("+" / "-"), separado do valor
            if line.startswith("-") or (i > 0 and lines[i - 1] == "-"):
                value = -abs(value)
            pnl_usd = value
        break

    last = lines[-1] if lines else ""
    trades_count_approx = None if "$" in last else _parse_compact_number(last)

    return {
        "rank": rank,
        "display_name": display_name,
        "pnl_usd": pnl_usd,
        "trades_count_approx": trades_count_approx,
    }


def get_leaderboard(ctx: BrowserContext, limit: int = 150) -> list[dict]:
    """Le o painel de leaderboard (por padrao, filtro ALL de tempo). Retorna
    lista de {handle, rank, display_name, pnl_usd, trades_count_approx}.
    """
    page = ctx.new_page()
    try:
        page.goto(f"{config.FOMO_BASE_URL}/", wait_until="networkidle", timeout=30000)
        page.wait_for_timeout(1500)
        # a home carrega com o painel de leaderboard vazio ate clicar no item
        # de nav - so entao a lista virtualizada de 150 linhas monta no DOM.
        page.get_by_role("button", name="Leaderboard", exact=True).first.click(timeout=5000)
        page.wait_for_timeout(1500)
        try:
            page.get_by_text("ALL", exact=True).first.click(timeout=3000)
            page.wait_for_timeout(1000)
        except Exception:
            pass  # se o filtro ja estiver em ALL, ou o seletor mudar, segue com o que tem

        # mesma razao do _links_de_token: uma ida ao navegador em vez de duas
        # por linha do ranking (com 100 linhas, isso dominava o tempo).
        linhas_crus = page.evaluate(
            """() => Array.from(document.querySelectorAll('a[href^="/profile/"]')).map(a => ({
                href: a.getAttribute('href') || '',
                linhas: (a.innerText || '').trim().split('\\n'),
            }))"""
        )

        out = []
        for row in linhas_crus[:limit]:
            handle = (row.get("href") or "").replace("/profile/", "").strip("/")
            if not handle:
                continue
            lines = row.get("linhas") or []
            if len([l for l in lines if l.strip()]) < 3:
                continue
            parsed = parse_leaderboard_row(lines)
            # rank do DOM e melhor que a posicao na lista (linhas podem vir
            # fora de ordem ou repetidas na lista virtualizada); so cai pra
            # ordem de leitura quando o site nao mostra o numero (podio).
            if parsed["rank"] is None:
                parsed["rank"] = len(out) + 1
            out.append({"handle": handle, **parsed})
        return out
    finally:
        page.close()


# Cache de simbolo -> contrato resolvido via busca, valido durante o processo
# (nao persiste entre execucoes do runner). Evita buscar de novo um simbolo
# ja visto noutra carteira no mesmo ciclo - varios wallets costumam ter
# comprado o mesmo token em alta.
# Cache de simbolo -> contrato. ACERTO fica pra sempre (contrato nao muda);
# FALHA expira, e essa distincao e o ponto: cachear "nao achei" pra sempre
# transformava um mau momento da busca num apagao permanente. Aconteceu: o
# runner subiu, a busca falhou por alguns minutos, e TODO simbolo ficou
# marcado como irresolvivel - a taxa de resolucao caiu de 30% pra 0% e o bot
# passou 18 ciclos sem gerar sinal nenhum, vendo as baleias comprarem sem
# conseguir dizer o que elas compraram.
_FALHA_EXPIRA_SEGUNDOS = 900  # 15 min ate tentar de novo
_symbol_search_cache: dict[str, tuple[str, str]] = {}
_symbol_search_falhas: dict[str, float] = {}


# Ler os links de token um a um custa um round-trip de CDP POR ATRIBUTO, e a
# pagina tem dezenas deles. Com varios simbolos novos pra resolver, era isso
# que fazia a leitura de UM perfil levar minutos - e, com 30 perfis por ciclo,
# o sinal chegava velho. Um evaluate traz tudo de uma vez.
_LINKS_DE_TOKEN_JS = """() => Array.from(document.querySelectorAll('a[href^="/tokens/"]')).map(a => ({
    href: a.getAttribute('href') || '',
    texto: (a.innerText || '').trim().split('\\n')[0].trim(),
}))"""


def _links_de_token(page: Page) -> list[tuple[str, str, str]]:
    """[(chain, address, primeira_linha_do_texto)] de todos os links /tokens/
    da pagina, numa unica ida ao navegador."""
    saida = []
    for item in page.evaluate(_LINKS_DE_TOKEN_JS):
        partes = (item.get("href") or "").strip("/").split("/")
        if len(partes) != 3:
            continue
        saida.append((partes[1], partes[2], (item.get("texto") or "").strip()))
    return saida


def _search_token_on_page(page: Page, symbol: str) -> tuple[str, str] | None:
    """Usa a busca global do site (input 'Search for tokens or traders...')
    pra resolver um simbolo que nao apareceu nos links da propria pagina.
    Setar .value direto e disparar 'click'/'type' simples nao funciona aqui -
    o React so reage ao setter nativo + evento 'input' (testado manualmente
    antes de escrever isto).

    Risco aceito: colisao de ticker (Robinhood Chain e permissionless - ver
    MemeAlpha-Vault/regras/Nunca identificar token por ticker) pode fazer a
    busca devolver mais de um contrato pro mesmo simbolo. Se isso acontecer,
    NAO resolve - ficar sem o sinal e mais seguro que arriscar o token
    errado.
    """
    key = symbol.upper()
    if key in _symbol_search_cache:
        return _symbol_search_cache[key]
    falhou_em = _symbol_search_falhas.get(key)
    if falhou_em is not None and time.monotonic() - falhou_em < _FALHA_EXPIRA_SEGUNDOS:
        return None  # falhou ha pouco; tenta de novo depois, nao pra sempre

    result = None
    try:
        input_el = page.locator('input[placeholder="Search for tokens or traders..."]').first
        set_value_js = """(el, value) => {
            const setter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set;
            setter.call(el, value);
            el.dispatchEvent(new Event('input', {bubbles: true}));
        }"""
        input_el.evaluate(set_value_js, symbol)

        # poll em vez de dormir um tempo fixo - a maioria das buscas responde
        # bem antes do teto, e isso e o que mais pesa no tempo de ciclo com
        # muitos simbolos novos (ver ADR 014). Nao limpa o campo depois - o
        # proximo simbolo buscado ja sobrescreve o valor.
        deadline = time.monotonic() + 1.2
        matches = set()
        while True:
            matches = {
                (chain, address)
                for chain, address, texto in _links_de_token(page)
                if texto.upper() == key
            }
            if matches or time.monotonic() >= deadline:
                break
            page.wait_for_timeout(150)

        if len(matches) == 1:
            result = matches.pop()
    except Exception:
        result = None

    if result is None:
        _symbol_search_falhas[key] = time.monotonic()
    else:
        _symbol_search_cache[key] = result
        _symbol_search_falhas.pop(key, None)
    return result


def search_token_by_name(ctx: BrowserContext, name: str) -> tuple[str, str] | None:
    """Wrapper publico de _search_token_on_page pra quando nao ha uma pagina
    do fomo.family ja aberta - usado pelo Snipe Trigger (backend/runner.py)
    pra tentar resolver um SnipeTarget descoberto sem contrato conhecido."""
    page = ctx.new_page()
    try:
        page.goto(f"{config.FOMO_BASE_URL}/", wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(1000)
        return _search_token_on_page(page, name)
    except Exception:
        return None
    finally:
        page.close()


def get_wallet_profile(ctx: BrowserContext, handle: str) -> dict:
    """Navega ate o perfil e extrai seguidores, contagem de trades e o
    historico recente de swaps (best-effort - contrato so resolvido quando o
    token tambem aparecer na lista de posicoes com link /tokens/<chain>/<addr>,
    ver MemeAlpha-Vault/regras/Nunca identificar token por ticker).
    """
    page = ctx.new_page()
    try:
        page.goto(f"{config.FOMO_BASE_URL}/profile/{handle}", wait_until="networkidle", timeout=30000)
        page.wait_for_timeout(2000)
        body = page.inner_text("body")

        followers = None
        m = re.search(r"([\d,]+)\s*\n?Followers", body)
        if m:
            followers = int(m.group(1).replace(",", ""))

        trades_count = None
        m = re.search(r"([\d.,]+[KMB]?)\s*trades", body)
        if m:
            trades_count = _parse_compact_number(m.group(1))

        # symbol -> contract, a partir dos links /tokens/<chain>/<address> que
        # aparecem na secao de posicoes/trending desta pagina.
        symbol_to_token = {}
        for chain, address, texto in _links_de_token(page):
            if texto and texto not in symbol_to_token:
                symbol_to_token[texto] = (chain, address)

        swaps = _parse_swaps_section(body)
        for swap in swaps:
            resolved = symbol_to_token.get(swap["symbol_raw"])
            if resolved is None:
                resolved = _search_token_on_page(page, swap["symbol_raw"])
            if resolved:
                swap["chain"], swap["contract_address"] = resolved
            else:
                swap["chain"], swap["contract_address"] = None, None

        return {
            "handle": handle,
            "followers_count": followers,
            "trades_count": trades_count,
            "swaps": swaps,
        }
    finally:
        page.close()


# O layout mostra Token/Action/Amount por linha; MC e "tempo atras" existem
# no site (vistos manualmente via accessibility tree) mas nao aparecem no
# innerText do Playwright no viewport usado aqui - provavelmente colunas
# escondidas em telas mais estreitas. Sem timestamp de verdade, ts_observed
# vira "agora" a cada leitura, e a dedupe_key NAO inclui posicao (posicao
# muda a cada trade novo, o que geraria linhas duplicadas a cada ciclo).
# Efeito colateral aceito: duas ordens IDENTICAS (mesmo symbol/acao/valor) da
# mesma carteira colapsam em uma so linha - sub-contar e mais seguro aqui do
# que reagir tarde a trade repetido como se fosse novidade.
_SWAP_ROW_RE = re.compile(r"([A-Za-z0-9_.]+)\n(Buy|Sell)\n\$?([\d,.]+)")


def _parse_swaps_section(body: str) -> list[dict]:
    start = body.find("All swaps")
    if start == -1:
        return []
    end = body.find("\nSend\n", start)
    section = body[start: end if end != -1 else start + 4000]
    out = []
    for match in _SWAP_ROW_RE.finditer(section):
        symbol_raw, action, amount = match.groups()
        out.append(
            {
                "symbol_raw": symbol_raw,
                "action": action.lower(),
                "size_usd_estimate": _parse_money(amount),
                "ts_observed": utcnow(),
                "dedupe_key": f"{symbol_raw}:{action}:{amount}",
            }
        )
    return out


_LABELED_NUMBER_PATTERNS = {
    "price_usd": r"Price\n\$?([\d,.]+)",
    "market_cap_usd": r"Market cap\n\$?([\d,.]+[KMB]?)",
    "liquidity_usd": r"Liquidity\n\$?([\d,.]+[KMB]?)",
    "holders": r"Holders\n([\d,.]+[KMB]?)",
    "top10_pct": r"Top 10 holding\n([\d,.]+)%",
}


def get_token_snapshot(ctx: BrowserContext, chain: str, contract_address: str) -> dict:
    page = ctx.new_page()
    try:
        page.goto(
            f"{config.FOMO_BASE_URL}/tokens/{chain}/{contract_address}",
            wait_until="networkidle",
            timeout=30000,
        )
        page.wait_for_timeout(2000)
        body = page.inner_text("body")

        result: dict = {"chain": chain, "contract_address": contract_address, "raw_text_len": len(body)}
        for field, pattern in _LABELED_NUMBER_PATTERNS.items():
            m = re.search(pattern, body)
            if not m:
                result[field] = None
                continue
            value = _parse_compact_number(m.group(1)) if field != "price_usd" else _parse_money(m.group(1))
            result[field] = value

        m = re.search(r"(\d+)\s*buys", body)
        result["buy_count"] = int(m.group(1)) if m else None
        m = re.search(r"(\d+)\s*sells", body)
        result["sell_count"] = int(m.group(1)) if m else None
        m = re.search(r"(\d+)\s*buyers", body)
        result["distinct_buyers"] = int(m.group(1)) if m else None
        m = re.search(r"(\d+)\s*sellers", body)
        result["distinct_sellers"] = int(m.group(1)) if m else None

        m = re.search(r"Created\n([^\n]+)", body)
        result["created_text"] = m.group(1) if m else None

        return result
    finally:
        page.close()


# --- Swaps pela API do proprio site ----------------------------------------
# A pagina de perfil chama `/v2/users/{id}/swaps`, que devolve o que a raspagem
# de tela NUNCA teve:
#
#   createdAt        -> o HORARIO REAL do trade (nao "quando eu li o perfil")
#   in/outTokenAddress + networkId -> o contrato, sem busca por ticker
#   humanUsdAmountIn/Out           -> o valor exato, sem parsear texto
#   id               -> dedupe perfeito, sem colapsar trades identicos
#
# Isso resolve de uma vez tres limitacoes documentadas: o timestamp falso, a
# resolucao de simbolo que acertava ~30%, e a deduplicacao que fundia duas
# ordens iguais numa so.

# Ethereum saiu daqui junto com a lista de lancamentos: swap de baleia em rede
# nao mapeada e ignorado, que e o jeito de nao abrir posicao onde o gas
# inviabiliza o trade. Token de ethereum ja no banco continua sendo lido e
# precificado normalmente - o que muda e que nao nasce sinal novo.
REDE_POR_NETWORK_ID = {
    4663: "robinhood",
    1399811149: "solana",
    56: "bnb",
    137: "polygon",
    8453: "base",
}

# Moedas de cotacao: o LADO OPOSTO a elas e o token que interessa. Endereco
# desconhecido dos dois lados = swap token-para-token, que o bot ignora em vez
# de chutar qual e a ponta relevante.
COTACOES = {
    "epjfwdd5aufqssqem2qn1xzybapc8g4weggkzwytdt1v",  # USDC (solana)
    "es9vmfrzacermjfrf4h2fyd4kconky11mcce8benwnyb",  # USDT (solana)
    "so11111111111111111111111111111111111111112",  # SOL
    "0x5fc5360d0400a0fd4f2af552add042d716f1d168",  # USDG (robinhood)
    "0xc02aaa39b223fe8d0a0e5c4f27ead9083c756cc2",  # WETH
    "0x55d398326f99059ff775485246999027b3197955",  # USDT (bsc)
    "0x833589fcd6edb6e08f4c7c32d4f71b54bda02913",  # USDC (base)
}


def _swap_para_acao(swap: dict) -> dict | None:
    """Um swap da API vira {chain, contract_address, action, size_usd, ts, id}.

    None quando nenhum dos lados e moeda de cotacao conhecida - preferimos
    perder o swap a inventar de que lado esta a memecoin.
    """
    entrada = (swap.get("inTokenAddress") or "").lower()
    saida = (swap.get("outTokenAddress") or "").lower()

    if saida in COTACOES and entrada not in COTACOES:
        # deu token, recebeu cotacao = VENDA
        acao, endereco, rede = "sell", entrada, swap.get("inNetworkId")
        valor = swap.get("humanUsdAmountOut")
    elif entrada in COTACOES and saida not in COTACOES:
        acao, endereco, rede = "buy", saida, swap.get("outNetworkId")
        valor = swap.get("humanUsdAmountIn")
    else:
        return None

    chain = REDE_POR_NETWORK_ID.get(rede)
    if not chain or not endereco:
        return None

    criado = swap.get("createdAt")
    try:
        ts = datetime.fromisoformat(str(criado).replace("Z", "+00:00")).astimezone(timezone.utc).replace(tzinfo=None)
    except (TypeError, ValueError):
        return None

    return {
        "chain": chain,
        "contract_address": endereco,
        "action": acao,
        "size_usd_estimate": valor,
        "ts_observed": ts,
        "swap_id": swap.get("id"),
    }


def get_wallet_swaps_api(ctx: BrowserContext, handle: str) -> list[dict] | None:
    """Swaps da carteira pela API do site. None se a resposta nao vier -
    quem chama cai na raspagem de tela como plano B."""
    capturado: dict = {}

    def ao_responder(resposta):
        if "/swaps" in resposta.url and "dados" not in capturado:
            try:
                capturado["dados"] = resposta.json()
            except Exception:
                pass

    page = ctx.new_page()
    try:
        page.on("response", ao_responder)
        page.goto(f"{config.FOMO_BASE_URL}/profile/{handle}", wait_until="networkidle", timeout=30000)
        page.wait_for_timeout(2500)
        corpo = page.inner_text("body")
    except Exception:
        return None
    finally:
        page.close()

    bruto = ((capturado.get("dados") or {}).get("responseObject") or {}).get("swaps")
    if not isinstance(bruto, list):
        return None

    acoes = [a for a in (_swap_para_acao(s) for s in bruto) if a is not None]

    seguidores = None
    m = re.search(r"([\d,]+)\s*\n?Followers", corpo)
    if m:
        seguidores = int(m.group(1).replace(",", ""))
    trades = None
    m = re.search(r"([\d.,]+[KMB]?)\s*trades", corpo)
    if m:
        trades = _parse_compact_number(m.group(1))

    return [{"followers_count": seguidores, "trades_count": trades, "swaps": acoes}][0]
