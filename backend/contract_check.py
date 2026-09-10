"""Porta B do Scam Gate (PRD.md secao 4): verificacao de contrato, separada
da concentracao de holders (Porta A, ver backend/scam_gate.py) - honeypot,
sell tax e, na Solana, mint/freeze authority ainda ativas.

Cobertura real, nao fabricada: honeypot.is so cobre um punhado de EVM chains
(config.HONEYPOT_IS_CHAIN_IDS) e a Robinhood Chain - a mais usada hoje pelo
bot - NAO esta entre elas (chainID 4663 -> "Invalid chain", confirmado
testando na pratica). Por isso uma chain fora do mapa devolve status
NOT_AVAILABLE, nunca um veredito inventado. Ver MemeAlpha-Vault/decisoes/ADR 021.

Sem dependencia nova: so biblioteca padrao (urllib), como o resto do projeto
so tem playwright/sqlalchemy/fastapi/uvicorn instalados.
"""

import json
import urllib.error
import urllib.request

from . import config


_USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) MemeAlpha/1.0"


def _get_json(url: str) -> dict:
    # honeypot.is devolve 403 sem User-Agent de navegador (bloqueio simples de
    # bot, confirmado testando) - nao e autenticacao de verdade, so isso resolve.
    req = urllib.request.Request(url, headers={"User-Agent": _USER_AGENT})
    with urllib.request.urlopen(req, timeout=config.CONTRACT_CHECK_TIMEOUT_SECONDS) as resp:
        return json.loads(resp.read())


def _post_json(url: str, payload: dict) -> dict:
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url, data=body, headers={"Content-Type": "application/json", "User-Agent": _USER_AGENT}
    )
    with urllib.request.urlopen(req, timeout=config.CONTRACT_CHECK_TIMEOUT_SECONDS) as resp:
        return json.loads(resp.read())


def check_evm_honeypot(chain: str, contract_address: str) -> dict:
    """honeypot.is (api.honeypot.is/v2/IsHoneypot) - so cobre as chains em
    config.HONEYPOT_IS_CHAIN_IDS."""
    chain_id = config.HONEYPOT_IS_CHAIN_IDS.get(chain.lower())
    if chain_id is None:
        return {"status": "NOT_AVAILABLE", "reason": f"honeypot.is nao cobre a chain '{chain}'."}

    url = f"https://api.honeypot.is/v2/IsHoneypot?address={contract_address}&chainID={chain_id}"
    try:
        data = _get_json(url)
    except Exception as e:
        return {"status": "ERROR", "reason": f"honeypot.is falhou: {e}"}

    honeypot_result = data.get("honeypotResult") or {}
    simulation = data.get("simulationResult") or {}
    return {
        "status": "OK",
        "is_honeypot": honeypot_result.get("isHoneypot"),
        "honeypot_reason": honeypot_result.get("honeypotReason"),
        "sell_tax_pct": simulation.get("sellTax"),
        "buy_tax_pct": simulation.get("buyTax"),
        "raw": data,
    }


def check_solana_mint(contract_address: str) -> dict:
    """RPC direto (getAccountInfo, jsonParsed) - mintAuthority/freezeAuthority
    ainda ativas e um sinal real de rug risk (dono pode criar supply nova ou
    congelar carteiras a qualquer momento)."""
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "getAccountInfo",
        "params": [contract_address, {"encoding": "jsonParsed"}],
    }
    try:
        data = _post_json(config.SOLANA_RPC_URL, payload)
    except Exception as e:
        return {"status": "ERROR", "reason": f"RPC Solana falhou: {e}"}

    value = (data.get("result") or {}).get("value")
    if not value:
        return {"status": "ERROR", "reason": "conta nao encontrada na Solana (RPC devolveu vazio)."}

    info = (((value.get("data") or {}).get("parsed") or {}).get("info") or {})
    return {
        "status": "OK",
        "mint_authority_active": info.get("mintAuthority") is not None,
        "freeze_authority_active": info.get("freezeAuthority") is not None,
        "raw": data,
    }


def evaluate(chain: str, contract_address: str) -> dict:
    """Ponto de entrada usado por scam_gate.evaluate(). Devolve so o veredito
    da Porta B - {status: OK|NOT_AVAILABLE|ERROR, suspicious, reason, raw}
    - pra o chamador combinar com a Porta A."""
    chain_l = chain.lower()

    if chain_l in config.SOLANA_CHAIN_SLUGS:
        result = check_solana_mint(contract_address)
        if result["status"] != "OK":
            return {"status": result["status"], "suspicious": None, "reason": result.get("reason"), "raw": result}
        flags = []
        if result["mint_authority_active"]:
            flags.append("mint authority ainda ativa (dono pode criar mais supply a qualquer momento)")
        if result["freeze_authority_active"]:
            flags.append("freeze authority ainda ativa (dono pode congelar carteiras)")
        return {
            "status": "OK",
            "suspicious": bool(flags),
            "reason": "; ".join(flags) if flags else "mint e freeze authority revogadas.",
            "raw": result,
        }

    result = check_evm_honeypot(chain, contract_address)
    if result["status"] != "OK":
        return {"status": result["status"], "suspicious": None, "reason": result.get("reason"), "raw": result}

    flags = []
    if result["is_honeypot"]:
        flags.append(f"honeypot.is marca como honeypot: {result['honeypot_reason']}")
    sell_tax = result["sell_tax_pct"]
    if sell_tax is not None and sell_tax >= config.CONTRACT_CHECK_SELL_TAX_SUSPECT_PCT:
        flags.append(f"sell tax de {sell_tax:.0f}%")
    return {
        "status": "OK",
        "suspicious": bool(flags),
        "reason": "; ".join(flags) if flags else "sem honeypot nem sell tax excessiva detectados.",
        "raw": result,
    }
