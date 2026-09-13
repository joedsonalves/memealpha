"""Metricas e gate de validacao por categoria (PRD.md secao 10, item 6 do
raio-X do ADR 021): responde objetivamente "isso funciona?" em vez de
"parece que funciona" - Sharpe, win-rate, drawdown, baseline duplo (ver
backend/baselines.py), e a falsificacao automatica que desliga a categoria
sozinha se ela nao bater os dois baselines com >= VALIDATION_GATE_MIN_TRADES
fechados. Uma vez desligada, so decisao humana religa (o gate nunca reverte
sozinho - "voltou a bater" merece checagem, nao reativacao automatica).

Limitacao aceita, documentada em vez de escondida: a latencia mediana
sinal->fill tambem pedida no PRD.md secao 10 nao esta implementada - hoje
`Trade.ts_signal` e sempre igual a `Trade.ts_fill` (o runner nao propaga o
timestamp real do `WalletAction` que originou o sinal ate a execucao).
"""

import statistics

from sqlalchemy.orm import Session

from . import alerts, settings, simulation
from .models import Baseline, CategoryGate, Trade, utcnow

# Uma estrategia so desde o ADR 025 - a lista existe pro codigo que itera
# categorias continuar funcionando sem virar caso especial.
CATEGORIES = [simulation.CATEGORIA]


def _fmt(v: float | None) -> str:
    return f"{v:.2f}" if v is not None else "None"


def _closed_sell_trades(session: Session, category: str) -> list[Trade]:
    return (
        session.query(Trade)
        .filter_by(category=category, side="sell")
        .order_by(Trade.ts_fill.asc())
        .all()
    )


def compute_category_metrics(session: Session, category: str) -> dict:
    """Agrega os dois portfolios (A+B) juntos - o gate e sobre se o SINAL da
    categoria tem edge, nao sobre qual portfolio venceu (isso e o item 8,
    ver backend/api.py::get_portfolio_comparison)."""
    trades = _closed_sell_trades(session, category)
    n = len(trades)
    if n == 0:
        return {
            "category": category,
            "n_trades": 0,
            "win_rate": None,
            "net_pnl_usd": 0.0,
            "sharpe": None,
            "max_drawdown_pct": None,
            "avg_pnl_pct": None,
            "avg_buyhold_pct": None,
            "avg_random_basket_pct": None,
            "beats_baselines": False,
            "gate_met": False,
        }

    pnl_pct_list = []
    pnl_usd_list = []
    wins = 0
    for t in trades:
        pnl = t.pnl_usd or 0.0
        pnl_usd_list.append(pnl)
        if pnl > 0:
            wins += 1
        entry_cost = t.size_usd - pnl  # ver docstring de simulation.execute_simulated_sell
        if entry_cost > 0:
            pnl_pct_list.append(pnl / entry_cost * 100)

    win_rate = wins / n
    net_pnl_usd = sum(pnl_usd_list)
    avg_pnl_pct = statistics.fmean(pnl_pct_list) if pnl_pct_list else None

    sharpe = None
    if len(pnl_pct_list) >= 2:
        stdev = statistics.pstdev(pnl_pct_list)
        if stdev > 0:
            sharpe = statistics.fmean(pnl_pct_list) / stdev

    # Drawdown sobre uma curva de equity aproximada, partindo da banca
    # inicial configurada. Como o sizing limita cada entrada a uma fracao da
    # banca, isto SUBESTIMA o drawdown percentual real. Aproximacao
    # documentada, nao escondida - refinar quando o volume de trades pedir.
    equity = settings.get(session, "banca_inicial_usd")
    peak = equity
    max_dd_pct = 0.0
    for pnl in pnl_usd_list:
        equity += pnl
        peak = max(peak, equity)
        if peak > 0:
            max_dd_pct = max(max_dd_pct, (peak - equity) / peak * 100)

    trade_baselines = (
        session.query(Baseline)
        .join(Trade, Baseline.trade_id == Trade.id)
        .filter(Trade.category == category, Trade.side == "sell")
        .all()
    )
    buyhold_vals = [b.buyhold_pnl_pct for b in trade_baselines if b.buyhold_pnl_pct is not None]
    basket_vals = [b.random_basket_pnl_pct for b in trade_baselines if b.random_basket_pnl_pct is not None]
    avg_buyhold_pct = statistics.fmean(buyhold_vals) if buyhold_vals else None
    avg_random_basket_pct = statistics.fmean(basket_vals) if basket_vals else None

    beats_baselines = (
        avg_pnl_pct is not None
        and avg_buyhold_pct is not None
        and avg_random_basket_pct is not None
        and avg_pnl_pct > avg_buyhold_pct
        and avg_pnl_pct > avg_random_basket_pct
    )

    return {
        "category": category,
        "n_trades": n,
        "win_rate": win_rate,
        "net_pnl_usd": net_pnl_usd,
        "sharpe": sharpe,
        "max_drawdown_pct": max_dd_pct,
        "avg_pnl_pct": avg_pnl_pct,
        "avg_buyhold_pct": avg_buyhold_pct,
        "avg_random_basket_pct": avg_random_basket_pct,
        "beats_baselines": beats_baselines,
        "gate_met": n >= settings.get(session, "gate_min_trades"),
    }


def category_gate_disabled(session: Session, category: str) -> bool:
    gate = session.query(CategoryGate).filter_by(category=category).one_or_none()
    return bool(gate and gate.disabled)


def check_and_apply_gate(session: Session, category: str) -> None:
    """PRD.md secao 10: 'falsificacao automatica'. So LIGA o desligamento -
    nunca reabilita sozinho, mesmo que as metricas melhorem depois; reverter
    e decisao humana. Chamado uma vez por categoria a cada ciclo do runner."""
    if not settings.get(session, "gate_validacao_ativo"):
        return  # gate desligado na configuracao - decisao consciente do usuario

    metrics = compute_category_metrics(session, category)
    if not metrics["gate_met"]:
        return  # menos que VALIDATION_GATE_MIN_TRADES fechados - gate ainda nao pode falar nada

    existing = session.query(CategoryGate).filter_by(category=category).one_or_none()
    if existing and existing.disabled:
        return

    sharpe_ok = metrics["sharpe"] is not None and metrics["sharpe"] > 0
    if sharpe_ok and metrics["beats_baselines"]:
        return  # passou no gate - continua operando

    reason = (
        f"N={metrics['n_trades']} trades, Sharpe={_fmt(metrics['sharpe'])}, "
        f"retorno medio={_fmt(metrics['avg_pnl_pct'])}% vs buy-hold={_fmt(metrics['avg_buyhold_pct'])}% "
        f"vs cesta aleatoria={_fmt(metrics['avg_random_basket_pct'])}% - nao bateu o gate do PRD.md secao 10."
    )
    if existing is None:
        session.add(CategoryGate(category=category, disabled=True, disabled_at=utcnow(), reason=reason))
    else:
        existing.disabled = True
        existing.disabled_at = utcnow()
        existing.reason = reason
    session.commit()
    alerts.raise_alert(
        session,
        "category_disabled",
        f"Categoria '{category}' desligada pelo gate de validacao (PRD.md secao 10): {reason}",
    )
