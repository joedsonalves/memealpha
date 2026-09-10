"""Classificacao de carteiras e Signal Score (PRD.md secao 2).

Simplificacao v1 documentada: o peso de independencia (indep_i) do Signal
Score da categoria Cruzamento esta fixo em 1.0 para toda carteira - a
clusterizacao por cla/correlacao (PRD.md secao 2.3) ainda nao foi
implementada. Isso significa que 'independence_sum >= 3.0' hoje equivale a
'pelo menos 3 carteiras', redundante com o minimo de 4 carteiras - fica
para refinar depois que houver dado de cla por carteira.
"""

import math
from datetime import datetime, timedelta

from .models import Wallet, WalletAction, utcnow

from sqlalchemy.orm import Session

from . import config
from .models import Wallet, WalletAction


def classify_wallet(wallet_data: dict) -> str | None:
    """wallet_data: {followers_count, pnl_usd (do leaderboard), trades_count}.
    Ver MemeAlpha-Vault/decisoes/ADR 008 e ADR 009 - criterio principal e
    lucro comprovado, nao seguidores; seguidores so decide qual das duas
    categorias (Urgente vs Emergentes) se aplica."""
    followers = wallet_data.get("followers_count")
    pnl = wallet_data.get("pnl_usd")
    trades = wallet_data.get("trades_count")

    if pnl is None or pnl < config.CATEGORIA_MIN_PNL_USD:
        return None
    if trades is not None and trades < config.CATEGORIA_MIN_TRADES:
        return None
    if followers is None:
        return None

    if followers >= config.URGENTE_MIN_FOLLOWERS:
        return "urgente"
    if followers <= config.EMERGENTE_MAX_FOLLOWERS:
        return "emergentes"
    return None  # zona cinzenta entre os dois limiares - nao classifica ainda


def decay_weight(ts_observed: datetime, now: datetime | None = None) -> float:
    now = now or utcnow()
    dt_minutes = max(0.0, (now - ts_observed).total_seconds() / 60.0)
    tau = config.CRUZAMENTO_DECAY_TAU_MINUTES
    return math.exp(-dt_minutes / tau)


def compute_cruzamento_candidates(session: Session, window_minutes: int = 120) -> list[dict]:
    """Agrupa WalletAction resolvidas (com token_id) por token, dentro da
    janela, e calcula o Signal Score (PRD.md secao 2.3). indep_i = 1.0 fixo
    (ver docstring do modulo)."""
    now = utcnow()
    since = now - timedelta(minutes=window_minutes)

    actions = (
        session.query(WalletAction)
        .filter(WalletAction.resolved.is_(True))
        .filter(WalletAction.token_id.isnot(None))
        .filter(WalletAction.ts_observed >= since)
        .all()
    )

    by_token: dict[int, list[WalletAction]] = {}
    for a in actions:
        by_token.setdefault(a.token_id, []).append(a)

    candidates = []
    for token_id, token_actions in by_token.items():
        wallet_ids = {a.wallet_id for a in token_actions}
        if len(wallet_ids) < config.CRUZAMENTO_MIN_WALLETS:
            continue

        numerator = 0.0
        denominator = 0.0
        for a in token_actions:
            direction = 1.0 if a.action == "buy" else -1.0
            w = decay_weight(a.ts_observed, now)
            numerator += direction * w * 1.0  # indep_i = 1.0
            denominator += w * 1.0

        if denominator == 0:
            continue
        score = numerator / denominator
        independence_sum = float(len(wallet_ids))  # indep_i=1.0 -> soma = contagem

        if independence_sum < config.CRUZAMENTO_MIN_INDEPENDENCE_SUM:
            continue

        if score >= config.CRUZAMENTO_SCORE_BUY_THRESHOLD:
            side = "buy"
        elif score <= config.CRUZAMENTO_SCORE_SELL_THRESHOLD:
            side = "sell"
        else:
            continue

        candidates.append(
            {
                "token_id": token_id,
                "side": side,
                "score": score,
                "wallet_count": len(wallet_ids),
                "independence_sum": independence_sum,
                "reason": (
                    f"Cruzamento: {len(wallet_ids)} carteiras, score={score:.2f} "
                    f"(limiar {'compra' if side == 'buy' else 'venda'}: "
                    f"{config.CRUZAMENTO_SCORE_BUY_THRESHOLD if side == 'buy' else config.CRUZAMENTO_SCORE_SELL_THRESHOLD})."
                ),
            }
        )

    return candidates


def compute_wallet_category_candidates(session: Session) -> list[dict]:
    """Para carteiras ja classificadas como urgente/emergentes, olha as
    acoes de compra resolvidas ainda nao processadas e gera candidatos de
    sinal - PRD.md secoes 2.1 e 2.2."""
    wallets = session.query(Wallet).filter(Wallet.category.isnot(None)).all()
    wallet_by_id = {w.id: w for w in wallets}
    if not wallet_by_id:
        return []

    actions = (
        session.query(WalletAction)
        .filter(WalletAction.wallet_id.in_(wallet_by_id.keys()))
        .filter(WalletAction.resolved.is_(True))
        .filter(WalletAction.token_id.isnot(None))
        .filter(WalletAction.action == "buy")
        .all()
    )

    candidates = []
    for a in actions:
        wallet = wallet_by_id[a.wallet_id]
        candidates.append(
            {
                "token_id": a.token_id,
                "side": "buy",
                "category": wallet.category,
                "wallet_handle": wallet.handle,
                "wallet_action_id": a.id,
                "reason": (
                    f"{wallet.category.capitalize()}: @{wallet.handle} "
                    f"(seguidores={wallet.followers_count}, pnl_all={wallet.pnl_allzeit_usd}) comprou."
                ),
            }
        )
    return candidates
