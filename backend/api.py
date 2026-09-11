"""API + dashboard do MemeAlpha. So le o banco (o runner e quem escreve) e
controla o kill switch por arquivo - ver backend/runner.py.

Uso: python -m backend.api
Abre http://localhost:8420
"""

import os
import threading

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func

from . import config, secrets_crypto, session_login, validation
from .db import get_session, init_db
from .models import (
    Alert,
    Baseline,
    ConfigVersion,
    FictitiousWallet,
    Position,
    ResearchRun,
    ScamCheck,
    SnipeTarget,
    Token,
    Trade,
    Wallet,
    WalletAction,
)

app = FastAPI(title="MemeAlpha")

STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")


@app.on_event("startup")
def _startup():
    init_db()


def _token_label(token: Token) -> dict:
    return {
        "chain": token.chain,
        "contract_address": token.contract_address,
        "symbol": token.symbol,
    }


@app.get("/api/state")
def get_state():
    session = get_session()
    try:
        bancas = {
            f"{w.category}:{w.portfolio}": w.cash_usd for w in session.query(FictitiousWallet).all()
        }
        open_positions = session.query(Position).filter(Position.closed_at.is_(None)).count()
        total_trades = session.query(Trade).count()
        classified_wallets = session.query(Wallet).filter(Wallet.category.isnot(None)).count()
        urgente_count = session.query(Wallet).filter_by(category="urgente").count()
        emergentes_count = session.query(Wallet).filter_by(category="emergentes").count()
        total_actions = session.query(WalletAction).count()
        resolved_actions = session.query(WalletAction).filter_by(resolved=True).count()
        scam_checks_total = session.query(ScamCheck).count()
        scam_blocked = session.query(ScamCheck).filter_by(verdict="BLOCKED").count()
        scam_suspect = session.query(ScamCheck).filter_by(verdict="SUSPECT").count()
        scam_clean = session.query(ScamCheck).filter_by(verdict="CLEAN").count()
        research_runs_total = session.query(ResearchRun).count()
        claude_cost_total_usd = session.query(func.sum(ResearchRun.cost_usd)).scalar() or 0.0
        snipe_targets_total = session.query(SnipeTarget).count()
        snipe_targets_fired = session.query(SnipeTarget).filter_by(outcome="fired").count()
        alerts_open = session.query(Alert).filter(Alert.resolved_at.is_(None)).count()

        return {
            "bancas": bancas,
            "open_positions": open_positions,
            "total_trades": total_trades,
            "classified_wallets": classified_wallets,
            "urgente_count": urgente_count,
            "emergentes_count": emergentes_count,
            "cruzamento_count": 0,
            "wallet_actions_total": total_actions,
            "wallet_actions_resolved": resolved_actions,
            "scam_checks_total": scam_checks_total,
            "scam_blocked": scam_blocked,
            "scam_suspect": scam_suspect,
            "scam_clean": scam_clean,
            "research_runs_total": research_runs_total,
            "claude_cost_total_usd": claude_cost_total_usd,
            "snipe_targets_total": snipe_targets_total,
            "snipe_targets_fired": snipe_targets_fired,
            "alerts_open": alerts_open,
            "kill_switch": os.path.exists(config.KILL_SWITCH_PATH),
        }
    finally:
        session.close()


@app.get("/api/trades")
def get_trades(limit: int = 50):
    """Cada trade ja carrega a baseline (se fechado) e a config_version - o
    "expandir para ver tudo" da timeline auditavel (PRD.md secao 9) sem
    precisar de outro endpoint por trade: o resto do detalhe (categoria,
    carteira/sinal, veredito do Scam Gate, justificativa da LLM) ja mora em
    `reason`, montado no momento da execucao (ver backend/runner.py)."""
    session = get_session()
    try:
        trades = session.query(Trade).order_by(Trade.ts_fill.desc()).limit(limit).all()
        out = []
        for t in trades:
            token = session.query(Token).filter_by(id=t.token_id).one()
            baseline = session.query(Baseline).filter_by(trade_id=t.id).one_or_none()
            config_version = (
                session.query(ConfigVersion).filter_by(id=t.config_version_id).one_or_none()
                if t.config_version_id
                else None
            )
            out.append(
                {
                    "id": t.id,
                    "ts_fill": t.ts_fill.isoformat(),
                    "category": t.category,
                    "portfolio": t.portfolio,
                    "side": t.side,
                    "size_usd": t.size_usd,
                    "fill_price_usd": t.fill_price_usd,
                    "pnl_usd": t.pnl_usd,
                    "reason": t.reason,
                    "token": _token_label(token),
                    "config_version": config_version.name if config_version else None,
                    "baseline": (
                        {
                            "buyhold_pnl_pct": baseline.buyhold_pnl_pct,
                            "random_basket_pnl_pct": baseline.random_basket_pnl_pct,
                            "random_basket_n": baseline.random_basket_n,
                            "window_hours": baseline.window_hours,
                        }
                        if baseline
                        else None
                    ),
                }
            )
        return out
    finally:
        session.close()


@app.get("/api/positions")
def get_positions():
    session = get_session()
    try:
        positions = session.query(Position).filter(Position.closed_at.is_(None)).all()
        out = []
        for p in positions:
            token = session.query(Token).filter_by(id=p.token_id).one()
            out.append(
                {
                    "category": p.category,
                    "portfolio": p.portfolio,
                    "quantity": p.quantity,
                    "avg_entry_price_usd": p.avg_entry_price_usd,
                    "opened_at": p.opened_at.isoformat(),
                    "token": _token_label(token),
                }
            )
        return out
    finally:
        session.close()


@app.get("/api/wallets")
def get_wallets(limit: int = 200):
    session = get_session()
    try:
        wallets = (
            session.query(Wallet)
            .filter(Wallet.category.isnot(None))
            .order_by(Wallet.pnl_allzeit_usd.desc())
            .limit(limit)
            .all()
        )
        return [
            {
                "handle": w.handle,
                "display_name": w.display_name,
                "category": w.category,
                "followers_count": w.followers_count,
                "pnl_allzeit_usd": w.pnl_allzeit_usd,
                "trades_count": w.trades_count,
            }
            for w in wallets
        ]
    finally:
        session.close()


@app.get("/api/scam_checks")
def get_scam_checks(limit: int = 50):
    session = get_session()
    try:
        checks = session.query(ScamCheck).order_by(ScamCheck.ts.desc()).limit(limit).all()
        out = []
        for c in checks:
            token = session.query(Token).filter_by(id=c.token_id).one()
            out.append(
                {
                    "ts": c.ts.isoformat(),
                    "verdict": c.verdict,
                    "top10_pct": c.top10_pct,
                    "reason": c.reason,
                    "token": _token_label(token),
                }
            )
        return out
    finally:
        session.close()


@app.get("/api/research_runs")
def get_research_runs(limit: int = 20):
    session = get_session()
    try:
        runs = session.query(ResearchRun).order_by(ResearchRun.ts.desc()).limit(limit).all()
        return [
            {
                "id": r.id,
                "ts": r.ts.isoformat(),
                "run_type": r.run_type,
                "status": r.status,
                "error_detail": r.error_detail,
                "duration_seconds": r.duration_seconds,
                "cost_usd": r.cost_usd,
                "n_items": len(r.structured_output) if isinstance(r.structured_output, list) else None,
            }
            for r in runs
        ]
    finally:
        session.close()


@app.get("/api/snipe_targets")
def get_snipe_targets(limit: int = 50):
    session = get_session()
    try:
        targets = session.query(SnipeTarget).order_by(SnipeTarget.created_at.desc()).limit(limit).all()
        return [
            {
                "id": t.id,
                "token_name": t.token_name,
                "strategy": t.strategy,
                "platform": t.platform,
                "discovery_source": t.discovery_source,
                "confidence": t.confidence,
                "chain": t.chain,
                "contract_address": t.contract_address,
                "created_at": t.created_at.isoformat(),
                "resolved_at": t.resolved_at.isoformat() if t.resolved_at else None,
                "fired_at": t.fired_at.isoformat() if t.fired_at else None,
                "outcome": t.outcome,
            }
            for t in targets
        ]
    finally:
        session.close()


@app.get("/api/config")
def get_config():
    """Targets/limiares atuais por categoria - so leitura por enquanto (o
    usuario pediu pra ver antes de editar; ajustar isso via UI e trabalho
    futuro, ver PRD.md secao 14 e MemeAlpha-Vault/medicoes/)."""
    return {
        "urgente": {
            "take_profit_pct": config.URGENTE_TAKE_PROFIT_PCT_DEFAULT,
            "stop_loss_pct": config.URGENTE_STOP_LOSS_PCT,
            "max_position_pct_of_bankroll": config.URGENTE_MAX_POSITION_PCT_OF_BANKROLL,
            "min_followers": config.URGENTE_MIN_FOLLOWERS,
        },
        "emergentes": {
            "take_profit_pct": config.EMERGENTE_TAKE_PROFIT_PCT_DEFAULT,
            "stop_loss_pct": config.EMERGENTE_STOP_LOSS_PCT,
            "max_position_pct_of_bankroll": config.EMERGENTE_MAX_POSITION_PCT_OF_BANKROLL,
            "max_followers": config.EMERGENTE_MAX_FOLLOWERS,
        },
        "cruzamento": {
            "take_profit_pct": config.CRUZAMENTO_TAKE_PROFIT_PCT,
            "stop_loss_pct": config.CRUZAMENTO_STOP_LOSS_PCT,
            "time_stop_hours": config.CRUZAMENTO_TIME_STOP_HOURS,
            "max_position_pct_of_bankroll": config.CRUZAMENTO_MAX_POSITION_PCT_OF_BANKROLL,
            "min_wallets": config.CRUZAMENTO_MIN_WALLETS,
            "score_buy_threshold": config.CRUZAMENTO_SCORE_BUY_THRESHOLD,
            "score_sell_threshold": config.CRUZAMENTO_SCORE_SELL_THRESHOLD,
        },
        "min_pnl_comprovado_usd": config.CATEGORIA_MIN_PNL_USD,
        "min_trades_comprovado": config.CATEGORIA_MIN_TRADES,
    }


@app.get("/api/alerts")
def get_alerts():
    """So os alertas em aberto - PRD.md RF7. O dashboard usa isto pro banner;
    historico de alertas ja resolvidos fica so no banco, sem endpoint proprio
    ainda (nao houve necessidade ate agora)."""
    session = get_session()
    try:
        open_alerts = (
            session.query(Alert)
            .filter(Alert.resolved_at.is_(None))
            .order_by(Alert.created_at.desc())
            .all()
        )
        return [
            {
                "id": a.id,
                "kind": a.kind,
                "message": a.message,
                "created_at": a.created_at.isoformat(),
            }
            for a in open_alerts
        ]
    finally:
        session.close()


@app.get("/api/validation")
def get_validation():
    """Painel de honestidade estatistica (PRD.md secao 9 e 10) - por
    categoria: N trades, win-rate, Sharpe, drawdown, se bate os dois
    baselines, e se o gate de falsificacao automatica ja desligou a
    categoria. `gate_met=false` e o estado normal no inicio - so vira
    validavel com >= VALIDATION_GATE_MIN_TRADES trades fechados."""
    session = get_session()
    try:
        return [
            {**validation.compute_category_metrics(session, cat), "disabled": validation.category_gate_disabled(session, cat)}
            for cat in validation.CATEGORIES
        ]
    finally:
        session.close()


@app.get("/api/config_versions")
def get_config_versions(limit: int = 20):
    session = get_session()
    try:
        versions = session.query(ConfigVersion).order_by(ConfigVersion.id.desc()).limit(limit).all()
        return [
            {
                "id": v.id,
                "name": v.name,
                "active_from": v.active_from.isoformat(),
                "notes": v.notes,
            }
            for v in versions
        ]
    finally:
        session.close()


@app.get("/api/portfolio_comparison")
def get_portfolio_comparison():
    """Item 8 do raio-X do ADR 021: compara Portfolio A (sinal puro) vs B
    (sinal + Claude Code) por categoria - responde "a LLM ajudou ou
    atrapalhou?" em vez de deixar os dois numeros soltos em bancas separadas."""
    session = get_session()
    try:
        out = []
        for cat in ["urgente", "emergentes", "cruzamento"]:
            row = {"category": cat}
            for portfolio in ("A", "B"):
                sells = (
                    session.query(Trade)
                    .filter_by(category=cat, portfolio=portfolio, side="sell")
                    .all()
                )
                n = len(sells)
                net_pnl = sum(t.pnl_usd or 0.0 for t in sells)
                wins = sum(1 for t in sells if (t.pnl_usd or 0.0) > 0)
                row[portfolio] = {
                    "n_trades": n,
                    "net_pnl_usd": net_pnl,
                    "win_rate": (wins / n) if n else None,
                }
            out.append(row)
        return out
    finally:
        session.close()


@app.get("/api/session")
def session_status():
    """Estado barato da sessao do fomo.family - so o que da pra responder
    sem abrir navegador (o dashboard chama isto a cada poucos segundos).
    Se a sessao esta VIVA ou nao, quem descobre e o runner: ele abre o site
    todo ciclo e levanta o alerta `session_dead`."""
    return {
        "has_saved_session": secrets_crypto.load_storage_state() is not None,
        "login_window_open": session_login.login_window_is_open(),
    }


@app.post("/api/session/login")
def session_login_start():
    """Abre a janela de login do fomo.family. Roda numa thread propria
    porque o fluxo espera o usuario logar (minutos) - a resposta volta na
    hora e o dashboard acompanha por /api/session."""
    if session_login.login_window_is_open():
        return {"started": False, "detail": "Ja tem uma janela de login aberta."}
    threading.Thread(target=session_login.login_interactively, daemon=True).start()
    return {"started": True, "detail": "Janela de login abrindo - conclua o login nela."}


@app.post("/api/kill-switch/on")
def kill_switch_on():
    os.makedirs(config.DATA_DIR, exist_ok=True)
    with open(config.KILL_SWITCH_PATH, "w") as f:
        f.write("on")
    return {"kill_switch": True}


@app.post("/api/kill-switch/off")
def kill_switch_off():
    if os.path.exists(config.KILL_SWITCH_PATH):
        os.remove(config.KILL_SWITCH_PATH)
    return {"kill_switch": False}


app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=config.API_PORT)
