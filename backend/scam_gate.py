"""Scam Gate (PRD.md secao 4): duas portas, tres estados, sempre por contrato.

Porta A (Bubblemaps): concentracao de holders. Sem API publica documentada,
mas o mapa roda sobre uma API JSON de verdade (api.bubblemaps.io) - em vez de
replicar a autenticacao, interceptamos a resposta que a propria pagina recebe
(ver MemeAlpha-Vault/decisoes/ADR 011).

Porta B (verificacao de contrato - honeypot/sell tax/mint authority, ver
backend/contract_check.py): implementada, mas com cobertura real e nao
fabricada - honeypot.is nao cobre a Robinhood Chain (a mais usada hoje pelo
bot), entao pra essa chain a Porta B devolve NOT_AVAILABLE e o veredito
continua sem poder subir a CLEAN, exatamente como quando a porta nao existia.
So chega a CLEAN de verdade quando as DUAS portas rodam com dado real. Ver
MemeAlpha-Vault/decisoes/ADR 021.
"""

import time

from playwright.sync_api import BrowserContext

from . import config, contract_check
from .models import utcnow


def check_bubblemaps(ctx: BrowserContext, chain: str, contract_address: str) -> dict:
    """Retorna {top10_pct, cluster_flag, raw} ou {erro} se nao deu pra ler."""
    page = ctx.new_page()
    captured = {}

    def on_response(response):
        url = response.url
        if "token-top-holders" in url and response.status == 200:
            try:
                captured["top_holders"] = response.json()
            except Exception:
                pass
        if "relationships/subgraph" in url and response.status == 200:
            try:
                captured["subgraph"] = response.json()
            except Exception:
                pass

    page.on("response", on_response)
    try:
        # NUNCA "networkidle" aqui: o mapa abre um canal de streaming do
        # Firestore (firestore.googleapis.com/.../Listen/channel) que fica
        # pendurado de proposito - a pagina nunca fica "idle" de verdade, e
        # todo goto com wait_until="networkidle" estourava os 30s de timeout
        # e devolvia {"erro": ...}. Isso derrubou a Porta A inteira: TODAS as
        # checagens ate agora vieram SUSPECT sem dado nenhum, nunca BLOCKED,
        # mesmo com tokens de concentracao altissima (achado real: um token
        # com 93,5% nos top 10 holders passou como SUSPECT em vez de
        # BLOCKED). "domcontentloaded" + polling pelas respostas capturadas
        # e o fix.
        page.goto(
            f"{config.BUBBLEMAPS_BASE_URL}/map?address={contract_address}&chain={chain}",
            wait_until="domcontentloaded",
            timeout=30000,
        )
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline and "top_holders" not in captured:
            page.wait_for_timeout(300)
    except Exception as e:
        return {"erro": str(e)}
    finally:
        page.close()

    if "top_holders" not in captured:
        return {"erro": "sem resposta de token-top-holders"}

    top_holders = captured["top_holders"]
    top10_pct = _sum_top_n_pct(top_holders, n=10)
    cluster_flag = _has_connected_cluster(captured.get("subgraph"))

    return {
        "top10_pct": top10_pct,
        "cluster_flag": cluster_flag,
        "raw": captured,
    }


def _sum_top_n_pct(top_holders_payload, n: int) -> float | None:
    """Formato real, confirmado testando contra o token NET (ver
    MemeAlpha-Vault/decisoes/ADR 015): lista de holders, cada um com
    holder_data.share (fracao 0-1, holder #1 do NET tinha 0.909 = 91% -
    concentracao real e alta, nao um artefato do parser). Mantem os formatos
    antigos como fallback caso a API mude - devolve None em vez de inventar
    numero se nada bater (regra do Especialista em Dados do Conselho)."""
    if isinstance(top_holders_payload, dict):
        holders = top_holders_payload.get("holders") or top_holders_payload.get("data")
    elif isinstance(top_holders_payload, list):
        holders = top_holders_payload
    else:
        holders = None

    if not isinstance(holders, list):
        return None

    pct_values = []
    for h in holders[:n]:
        if not isinstance(h, dict):
            continue
        holder_data = h.get("holder_data") if isinstance(h.get("holder_data"), dict) else {}
        for key in ("share", "percentage", "percent", "pct"):
            if key in holder_data:
                try:
                    pct_values.append(float(holder_data[key]))
                except (TypeError, ValueError):
                    pass
                break
            if key in h:
                try:
                    pct_values.append(float(h[key]))
                except (TypeError, ValueError):
                    pass
                break

    if not pct_values:
        return None
    total = sum(pct_values)
    # normaliza caso a API devolva fracao (0-1) em vez de percentual (0-100)
    return total * 100 if total <= 1.0 else total


def _has_connected_cluster(subgraph_payload) -> bool | None:
    if subgraph_payload is None:
        return None
    if isinstance(subgraph_payload, dict):
        links = subgraph_payload.get("links") or subgraph_payload.get("edges")
        if isinstance(links, list):
            return len(links) > 0
    return None


def evaluate(ctx: BrowserContext, chain: str, contract_address: str, token_age_hours: float | None) -> dict:
    """Roda a Porta A e devolve o veredito combinado. Retorna dict pronto pra
    virar uma linha de ScamCheck."""
    ts = utcnow()

    if token_age_hours is not None and token_age_hours < config.SCAM_GATE_MIN_TOKEN_AGE_HOURS:
        return {
            "ts": ts,
            "top10_pct": None,
            "cluster_flag": None,
            "verdict": "SUSPECT",
            "insufficient_history": True,
            "reason": f"Token com {token_age_hours:.1f}h de vida (< {config.SCAM_GATE_MIN_TOKEN_AGE_HOURS}h) - sem historico suficiente para ler holders.",
            "raw_json": None,
        }

    bubblemaps = check_bubblemaps(ctx, chain, contract_address)

    if "erro" in bubblemaps:
        return {
            "ts": ts,
            "top10_pct": None,
            "cluster_flag": None,
            "verdict": "SUSPECT",
            "insufficient_history": False,
            "reason": f"Porta A (Bubblemaps) falhou: {bubblemaps['erro']}",
            "raw_json": None,
        }

    top10_pct = bubblemaps["top10_pct"]
    cluster_flag = bubblemaps["cluster_flag"]

    reasons = []
    porta_a_verdict = "CLEAN"

    if top10_pct is None:
        porta_a_verdict = "SUSPECT"
        reasons.append("Nao foi possivel calcular concentracao dos top 10 holders a partir da resposta do Bubblemaps.")
    elif top10_pct >= config.SCAM_GATE_TOP10_BLOCKED_PCT:
        porta_a_verdict = "BLOCKED"
        reasons.append(f"Top 10 holders concentram {top10_pct:.1f}% do supply (limite de bloqueio: {config.SCAM_GATE_TOP10_BLOCKED_PCT}%).")
    elif top10_pct >= config.SCAM_GATE_TOP10_SUSPECT_PCT:
        porta_a_verdict = "SUSPECT"
        reasons.append(f"Top 10 holders concentram {top10_pct:.1f}% do supply (limite de suspeita: {config.SCAM_GATE_TOP10_SUSPECT_PCT}%).")
    else:
        reasons.append(f"Top 10 holders concentram {top10_pct:.1f}% do supply - abaixo do limite de suspeita.")

    if cluster_flag:
        reasons.append("Bubblemaps reporta carteiras conectadas entre os holders (possivel bundle).")
        if porta_a_verdict != "BLOCKED":
            porta_a_verdict = "SUSPECT"

    porta_b = contract_check.evaluate(chain, contract_address)
    if porta_b["status"] == "OK":
        reasons.append(f"Porta B (contrato): {porta_b['reason']}")
        porta_b_verdict = "BLOCKED" if porta_b["suspicious"] else "CLEAN"
    else:  # NOT_AVAILABLE ou ERROR - nunca deixa o veredito subir a CLEAN sem dado real
        motivo = "indisponivel para esta chain" if porta_b["status"] == "NOT_AVAILABLE" else "falhou nesta checagem"
        reasons.append(f"Porta B (contrato) {motivo}: {porta_b['reason']} Veredito nao pode subir a CLEAN sem ela.")
        porta_b_verdict = "SUSPECT"

    # BLOCKED se qualquer porta bloquear; CLEAN so se as DUAS vierem limpas
    # com dado real; SUSPECT em qualquer outro caso.
    if porta_a_verdict == "BLOCKED" or porta_b_verdict == "BLOCKED":
        verdict = "BLOCKED"
    elif porta_a_verdict == "CLEAN" and porta_b_verdict == "CLEAN":
        verdict = "CLEAN"
    else:
        verdict = "SUSPECT"

    return {
        "ts": ts,
        "top10_pct": top10_pct,
        "cluster_flag": cluster_flag,
        "verdict": verdict,
        "insufficient_history": False,
        "reason": " ".join(reasons),
        "raw_json": {"top10_pct": top10_pct, "cluster_flag": cluster_flag, "porta_b": porta_b},
    }
