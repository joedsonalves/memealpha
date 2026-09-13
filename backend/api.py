"""API + dashboard do MemeAlpha. So le o banco (o runner e quem escreve) e
controla o kill switch por arquivo - ver backend/runner.py.

Uso: python -m backend.api
Abre http://localhost:8420
"""

import os
import threading

from fastapi import Body, FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func

from . import (
    claude_research,
    config,
    secrets_crypto,
    session_login,
    settings,
    signal_engine,
    simulation,
    validation,
)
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
        wallet = simulation.get_fictitious_wallet(session)
        open_positions = session.query(Position).filter(Position.closed_at.is_(None)).all()
        custo_aberto = sum(p.quantity * p.avg_entry_price_usd for p in open_positions)
        pnl_realizado = session.query(func.sum(Trade.pnl_usd)).filter(Trade.side == "sell").scalar() or 0.0
        top_n = settings.get(session, "top_n_baleias")

        return {
            "caixa_usd": wallet.cash_usd,
            "custo_posicoes_abertas_usd": custo_aberto,
            "pnl_realizado_usd": pnl_realizado,
            "banca_inicial_usd": settings.get(session, "banca_inicial_usd"),
            "posicoes_abertas": len(open_positions),
            "max_posicoes_abertas": settings.get(session, "max_posicoes_abertas"),
            "total_trades": session.query(Trade).count(),
            "trades_fechados": session.query(Trade).filter_by(side="sell").count(),
            "baleias_no_top": (
                session.query(Wallet)
                .filter(Wallet.leaderboard_rank.isnot(None), Wallet.leaderboard_rank <= top_n)
                .count()
            ),
            "top_n_baleias": top_n,
            "carteiras_trackeadas": session.query(Wallet).count(),
            "wallet_actions_total": session.query(WalletAction).count(),
            "wallet_actions_resolved": session.query(WalletAction).filter_by(resolved=True).count(),
            "scam_blocked": session.query(ScamCheck).filter_by(verdict="BLOCKED").count(),
            "scam_suspect": session.query(ScamCheck).filter_by(verdict="SUSPECT").count(),
            "scam_clean": session.query(ScamCheck).filter_by(verdict="CLEAN").count(),
            "research_runs_total": session.query(ResearchRun).count(),
            "claude_cost_total_usd": session.query(func.sum(ResearchRun.cost_usd)).scalar() or 0.0,
            "snipe_targets_total": session.query(SnipeTarget).count(),
            "alerts_open": session.query(Alert).filter(Alert.resolved_at.is_(None)).count(),
            "kill_switch": os.path.exists(config.KILL_SWITCH_PATH),
            "estrategia_desligada": validation.category_gate_disabled(session, simulation.CATEGORIA),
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
            handles = [
                w.handle
                for w in session.query(Wallet).filter(Wallet.id.in_(p.signal_wallet_ids or [])).all()
            ]
            out.append(
                {
                    "quantity": p.quantity,
                    "avg_entry_price_usd": p.avg_entry_price_usd,
                    "custo_usd": p.quantity * p.avg_entry_price_usd,
                    "opened_at": p.opened_at.isoformat(),
                    "token": _token_label(token),
                    "baleias": handles,
                    "baleias_que_sairam": signal_engine.baleias_que_sairam(session, p),
                }
            )
        return out
    finally:
        session.close()


@app.get("/api/wallets")
def get_wallets(limit: int = 50):
    """As baleias que contam pro sinal hoje: as do top N do leaderboard."""
    session = get_session()
    try:
        top_n = settings.get(session, "top_n_baleias")
        wallets = (
            session.query(Wallet)
            .filter(Wallet.leaderboard_rank.isnot(None), Wallet.leaderboard_rank <= top_n)
            .order_by(Wallet.leaderboard_rank)
            .limit(limit)
            .all()
        )
        return [
            {
                "rank": w.leaderboard_rank,
                "handle": w.handle,
                "display_name": w.display_name,
                "followers_count": w.followers_count,
                "pnl_allzeit_usd": w.pnl_allzeit_usd,
                "trades_count": w.trades_count,
                "profile_checked_at": w.profile_checked_at.isoformat() if w.profile_checked_at else None,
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


@app.get("/api/research_runs/{run_id}")
def get_research_run(run_id: int):
    """A resposta inteira da pesquisa - e isto que o dashboard abre na tela
    quando voce clica numa rodada (prompt enviado, JSON estruturado e o texto
    cru que o Claude Code devolveu)."""
    session = get_session()
    try:
        run = session.query(ResearchRun).filter_by(id=run_id).one_or_none()
        if run is None:
            return {"erro": "rodada nao encontrada"}
        return {
            "id": run.id,
            "ts": run.ts.isoformat(),
            "run_type": run.run_type,
            "status": run.status,
            "error_detail": run.error_detail,
            "duration_seconds": run.duration_seconds,
            "cost_usd": run.cost_usd,
            "prompt_sent": run.prompt_sent,
            "structured_output": run.structured_output,
            "raw_response": run.raw_response,
        }
    finally:
        session.close()


# Uma pesquisa manual de cada vez: a chamada demora minutos e o botao do
# dashboard nao deve conseguir disparar cinco processos do Claude Code em
# paralelo por impaciencia.
_pesquisa_em_curso: str | None = None


def _rodar_pesquisa(run_type: str) -> None:
    global _pesquisa_em_curso
    session = get_session()
    try:
        claude_research.EXECUTORES[run_type](session)
    except Exception as exc:  # nunca derruba a thread em silencio
        print(f"[api] pesquisa manual '{run_type}' falhou: {exc}", flush=True)
    finally:
        session.close()
        _pesquisa_em_curso = None


@app.post("/api/research/run")
def post_research_run(run_type: str = "portfolio"):
    """Dispara uma pesquisa AGORA, independente de estar ligada no automatico
    - manual e manual. Volta na hora; o dashboard acompanha pela lista."""
    global _pesquisa_em_curso
    if run_type not in claude_research.EXECUTORES:
        return {"iniciada": False, "detalhe": f"tipo desconhecido: {run_type}"}
    if _pesquisa_em_curso:
        return {"iniciada": False, "detalhe": f"ja tem uma pesquisa rodando ({_pesquisa_em_curso})."}
    if claude_research.find_cli() is None:
        return {"iniciada": False, "detalhe": "CLI do Claude Code nao encontrado no PATH."}

    _pesquisa_em_curso = run_type
    threading.Thread(target=_rodar_pesquisa, args=(run_type,), daemon=True).start()
    return {"iniciada": True, "detalhe": f"pesquisa '{run_type}' rodando - leva alguns minutos."}


@app.get("/api/research/status")
def get_research_status():
    return {"em_curso": _pesquisa_em_curso, "cli_disponivel": claude_research.find_cli() is not None}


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


def _avisos_de_config(session) -> list[str]:
    """Combinacoes que o codigo aceita mas que provavelmente nao sao o que a
    pessoa quis. Aviso, nunca bloqueio - pode ser intencional, e travar a
    configuracao do usuario na marra e pior do que deixar ele ver o efeito.
    """
    avisos = []
    minimo = settings.get(session, "min_baleias")
    convicto = settings.get(session, "conviccao_min_baleias")
    if convicto <= minimo:
        avisos.append(
            f"'baleias para ampliar' ({convicto}) não é maior que 'baleias para comprar' "
            f"({minimo}) — assim TODO sinal entra com o multiplicador."
        )
    if settings.get(session, "reserva_caixa_pct") >= 1.0:
        avisos.append("reserva de 100% ou mais da banca — nenhum sinal normal vai conseguir comprar.")
    if settings.get(session, "take_profit_pct") == 0 and settings.get(session, "vender_apos_n_vendas") == 0:
        avisos.append("sem take-profit e sem venda por baleia: nada fecha posição além do stop/time-stop.")
    return avisos


@app.get("/api/settings")
def get_settings():
    """Definicoes + valores atuais. O dashboard monta o formulario a partir
    disto - nao ha lista de campos duplicada no HTML."""
    session = get_session()
    try:
        return settings.para_formulario(session)
    finally:
        session.close()


@app.post("/api/settings")
def post_settings(valores: dict[str, str] = Body(...)):
    """Grava so as chaves enviadas. Valor invalido nao derruba o resto: volta
    no campo `erros` e os outros sao gravados normalmente."""
    session = get_session()
    try:
        gravados, erros = {}, {}
        for key, valor in valores.items():
            if key not in settings.POR_CHAVE:
                erros[key] = "chave desconhecida"
                continue
            try:
                gravados[key] = settings.set(session, key, valor)
            except (TypeError, ValueError):
                erros[key] = f"valor invalido: {valor!r}"
        return {"gravados": gravados, "erros": erros, "avisos": _avisos_de_config(session)}
    finally:
        session.close()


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
