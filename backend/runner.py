"""Loop principal: tracker + scam gate + checagem de posicao + simulacao
(Fase 1), pesquisa via Claude Code + snipe discovery/trigger (Fase 3 - ver
ADR 018). Dashboard em backend/api.py + backend/static/.

Uso:
    python -m backend.runner              # um ciclo e sai
    python -m backend.runner --loop 600   # roda em loop, 600s entre ciclos
"""

import argparse
import os
import time
import traceback
from datetime import datetime, timezone

from . import (
    alerts,
    claude_research,
    config,
    config_versioning,
    fomo_client,
    scam_gate,
    session_login,
    signal_engine,
    simulation,
    token_filter,
    validation,
)
from .db import get_session, init_db
from .models import Position, ScamCheck, SnipeTarget, Token, TokenSnapshot, Wallet, WalletAction, utcnow

# Config version ativa do ciclo em curso - setada uma vez no topo de
# run_cycle() e lida por try_execute_buy(). Global de proposito (mesmo
# padrao de _consecutive_empty_leaderboard abaixo): o runner e sincrono, um
# ciclo de cada vez, e passar isso como parametro em toda a cadeia de
# chamadas (try_execute_buy, execute_relampago_flip, check_snipe_triggers,
# process_portfolio_research) so adicionaria ruido sem ganho real.
_current_config_version_id: int | None = None


def kill_switch_active() -> bool:
    return os.path.exists(config.KILL_SWITCH_PATH)


def _log(msg: str) -> None:
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{ts}] {msg}", flush=True)


def fetch_and_record_snapshot(session, ctx, token: Token) -> dict:
    """Le o snapshot do token E grava o dado bruto (PRD.md RF1: 'grava
    sempre o dado bruto, mesmo quando nao ha trade' - e o dataset que
    decide se o sinal e real ou nao). Levanta a mesma excecao de
    fomo_client.get_token_snapshot - quem chama continua tratando erro de
    rede como ja fazia, so ganha o registro historico de brinde."""
    snapshot = fomo_client.get_token_snapshot(ctx, token.chain, token.contract_address)
    session.add(
        TokenSnapshot(
            token_id=token.id,
            price_usd=snapshot.get("price_usd"),
            market_cap_usd=snapshot.get("market_cap_usd"),
            liquidity_usd=snapshot.get("liquidity_usd"),
            holders=snapshot.get("holders"),
            top10_pct=snapshot.get("top10_pct"),
            buy_count=snapshot.get("buy_count"),
            sell_count=snapshot.get("sell_count"),
            distinct_buyers=snapshot.get("distinct_buyers"),
            distinct_sellers=snapshot.get("distinct_sellers"),
            raw_json=snapshot,
        )
    )
    session.commit()
    return snapshot


def get_or_create_token(session, chain: str, contract_address: str, symbol: str | None = None) -> Token:
    token = (
        session.query(Token)
        .filter_by(chain=chain, contract_address=contract_address)
        .one_or_none()
    )
    if token is None:
        token = Token(chain=chain, contract_address=contract_address, symbol=symbol)
        session.add(token)
        session.commit()
    elif symbol and not token.symbol:
        token.symbol = symbol
        session.commit()
    return token


def ingest_leaderboard_and_profiles(session, ctx) -> int:
    _log("Lendo leaderboard...")
    leaderboard = fomo_client.get_leaderboard(ctx, limit=150)
    _log(f"Leaderboard: {len(leaderboard)} carteiras.")

    now = utcnow()
    stale_handles_in_rank_order = []
    for row in leaderboard:
        wallet = session.query(Wallet).filter_by(handle=row["handle"]).one_or_none()
        if wallet is None:
            wallet = Wallet(handle=row["handle"])
            session.add(wallet)
        wallet.display_name = row["display_name"]
        wallet.pnl_allzeit_usd = row["pnl_usd"]
        wallet.leaderboard_rank = row["rank"]
        if wallet.trades_count is None:
            wallet.trades_count = row["trades_count_approx"]

        stale = (
            wallet.profile_checked_at is None
            or (now - wallet.profile_checked_at).total_seconds()
            > config.PROFILE_REFRESH_MAX_AGE_HOURS * 3600
        )
        if stale:
            stale_handles_in_rank_order.append(row["handle"])
    session.commit()

    # Carteira "Emergentes" (pouco seguidores, bom historico) nao mora no
    # topo do ranking por PnL absoluto - quem esta la ja tende a ser famosa.
    # Por isso a amostra do ciclo pega metade do topo (onde a categoria
    # Urgente vive) e metade do FUNDO do leaderboard (onde uma carteira
    # habilidosa mas ainda nao seguida tem mais chance de aparecer), em vez
    # de so avancar sequencialmente rank 1, 2, 3... - ver ADR 009.
    half = max(1, config.PROFILE_REFRESH_TOP_N // 2)
    top_half = stale_handles_in_rank_order[:half]
    bottom_half = [h for h in stale_handles_in_rank_order[-half:] if h not in top_half]
    handles_to_refresh = top_half + bottom_half

    _log(f"Atualizando perfil de {len(handles_to_refresh)} carteiras (seguidores + swaps)...")
    for handle in handles_to_refresh:
        try:
            profile = fomo_client.get_wallet_profile(ctx, handle)
        except Exception as e:
            _log(f"  falhou perfil @{handle}: {e}")
            continue

        wallet = session.query(Wallet).filter_by(handle=handle).one()
        wallet.followers_count = profile["followers_count"]
        if profile["trades_count"] is not None:
            wallet.trades_count = profile["trades_count"]
        wallet.profile_checked_at = now
        wallet.category = signal_engine.classify_wallet(
            {
                "followers_count": wallet.followers_count,
                "pnl_usd": wallet.pnl_allzeit_usd,
                "trades_count": wallet.trades_count,
            }
        )

        for swap in profile["swaps"]:
            dedupe_key = f"{handle}:{swap['dedupe_key']}"
            exists = session.query(WalletAction).filter_by(dedupe_key=dedupe_key).one_or_none()
            if exists is not None:
                continue

            token_id = None
            resolved = False
            if swap["chain"] and swap["contract_address"]:
                token = get_or_create_token(
                    session, swap["chain"], swap["contract_address"], symbol=swap["symbol_raw"]
                )
                token_id = token.id
                resolved = True

            session.add(
                WalletAction(
                    wallet_id=wallet.id,
                    token_id=token_id,
                    symbol_raw=swap["symbol_raw"],
                    action=swap["action"],
                    ts_observed=swap["ts_observed"],
                    size_usd_estimate=swap["size_usd_estimate"],
                    resolved=resolved,
                    dedupe_key=dedupe_key,
                )
            )
        session.commit()
        if wallet.category:
            _log(f"  @{handle}: classificada como '{wallet.category}' (seguidores={wallet.followers_count}).")

    return len(leaderboard)


def try_execute_buy(
    session, ctx, token: Token, category: str, reason: str, portfolio: str = "A", research_run_id: int | None = None
) -> None:
    tag = f"{category}/{portfolio}"
    if kill_switch_active():
        _log(f"  [{tag}] kill switch ativo - nenhuma compra nova ate ser desligado na GUI.")
        return

    if validation.category_gate_disabled(session, category):
        _log(f"  [{tag}] categoria desligada pelo gate de validacao (PRD.md secao 10) - so registrando, sem compra nova.")
        return

    # Filtro de memecoin primeiro - mais barato que checar posicao (DB) e
    # MUITO mais barato que buscar snapshot/Scam Gate (rede). O MemeAlpha
    # tradeia memecoin, nao ETH/stablecoin/acao tokenizada so porque uma
    # carteira trackeada tambem tem esses ativos na carteira.
    ok, motivo = token_filter.is_probable_memecoin(token.symbol)
    if not ok:
        _log(f"  [{tag}] token {token.chain}/{token.contract_address[:10]}... descartado pelo filtro de memecoin: {motivo}")
        return

    decision = simulation.check_existing_position(session, token.id, category, portfolio)
    if decision == "ignorar":
        _log(f"  [{tag}] token {token.chain}/{token.contract_address[:10]}... ja tem posicao aberta, ignorando.")
        return

    try:
        snapshot = fetch_and_record_snapshot(session, ctx, token)
    except Exception as e:
        _log(f"  falhou snapshot do token {token.contract_address[:10]}...: {e}")
        return

    price = snapshot.get("price_usd")
    if not price:
        _log(f"  sem preco pra token {token.contract_address[:10]}..., pulando.")
        return

    ok, motivo = token_filter.is_probable_memecoin(token.symbol, snapshot.get("market_cap_usd"))
    if not ok:
        _log(f"  [{tag}] token {token.chain}/{token.contract_address[:10]}... descartado pelo filtro de memecoin (pos-snapshot): {motivo}")
        return

    # sniping mira token recem-lancado de proposito - trata idade curta como
    # INSUFFICIENT_HISTORY esperado, nao erro (PRD.md secao 4)
    token_age_hours = 0.0 if category == "sniping" else None
    gate = scam_gate.evaluate(ctx, token.chain, token.contract_address, token_age_hours)

    scam_check = ScamCheck(
        token_id=token.id,
        ts=gate["ts"],
        top10_pct=gate["top10_pct"],
        cluster_flag=gate["cluster_flag"],
        verdict=gate["verdict"],
        insufficient_history=gate["insufficient_history"],
        reason=gate["reason"],
        raw_json=gate["raw_json"],
    )
    session.add(scam_check)
    session.commit()

    if gate["verdict"] == "BLOCKED":
        _log(f"  [{tag}] BLOCKED pelo Scam Gate: {gate['reason']}")
        return

    full_reason = f"{reason} | Scam Gate: {gate['verdict']} - {gate['reason']}"
    trade = simulation.execute_simulated_buy(
        session,
        token,
        category,
        price_usd=price,
        liquidity_usd=snapshot.get("liquidity_usd"),
        reason=full_reason,
        scam_check_id=scam_check.id,
        portfolio=portfolio,
        research_run_id=research_run_id,
        config_version_id=_current_config_version_id,
    )
    if trade:
        _log(f"  [{tag}] COMPRA simulada: ${trade.size_usd:.2f} @ ${trade.fill_price_usd:.6f} ({gate['verdict']})")
    else:
        _log(f"  [{tag}] compra nao executada (banca/liquidez insuficiente).")


def check_exits(session, ctx) -> None:
    open_positions = session.query(Position).filter(Position.closed_at.is_(None)).all()
    if not open_positions:
        return
    _log(f"Checando saida de {len(open_positions)} posicoes abertas...")

    stop_take = {
        "urgente": (config.URGENTE_STOP_LOSS_PCT, config.URGENTE_TAKE_PROFIT_PCT_DEFAULT, None),
        "emergentes": (config.EMERGENTE_STOP_LOSS_PCT, config.EMERGENTE_TAKE_PROFIT_PCT_DEFAULT, None),
        "cruzamento": (
            config.CRUZAMENTO_STOP_LOSS_PCT,
            config.CRUZAMENTO_TAKE_PROFIT_PCT,
            config.CRUZAMENTO_TIME_STOP_HOURS,
        ),
        # sniping: sem take-profit fixo aqui de proposito - PRD.md secao 5 nao
        # define um, e herdar cegamente o da Urgente nao faz sentido (dinamica
        # de token recem-lancado e diferente). CHUTE INICIAL generoso so pra
        # nao deixar posicao aberta pra sempre.
        "sniping": (-0.60, 2.00, 72),
        # rede de seguranca - execute_relampago_flip ja vende sozinho dentro
        # da propria janela de observacao; isto so pega o caso raro de sobrar
        # posicao aberta (ex.: crash no meio da janela).
        "relampago": (config.RELAMPAGO_STOP_LOSS_PCT, config.RELAMPAGO_TAKE_PROFIT_PCT, 1),
    }

    now = utcnow()
    for position in open_positions:
        token = session.query(Token).filter_by(id=position.token_id).one()
        try:
            snapshot = fetch_and_record_snapshot(session, ctx, token)
        except Exception as e:
            _log(f"  falhou snapshot pra checar saida de {token.contract_address[:10]}...: {e}")
            continue

        price = snapshot.get("price_usd")
        if not price:
            continue

        change_pct = (price - position.avg_entry_price_usd) / position.avg_entry_price_usd
        stop, take, time_stop_hours = stop_take[position.category]

        reason = None
        if change_pct <= stop:
            reason = f"stop-loss ({change_pct:.1%} <= {stop:.0%})"
        elif change_pct >= take:
            reason = f"take-profit ({change_pct:.1%} >= {take:.0%})"
        elif time_stop_hours and (now - position.opened_at).total_seconds() > time_stop_hours * 3600:
            reason = f"time-stop ({time_stop_hours}h)"

        if reason:
            trade = simulation.execute_simulated_sell(
                session,
                token,
                position.category,
                price_usd=price,
                liquidity_usd=snapshot.get("liquidity_usd"),
                reason=f"Saida por {reason}",
                portfolio=position.portfolio,
            )
            if trade:
                _log(f"  [{position.category}/{position.portfolio}] VENDA simulada ({reason}): pnl=${trade.pnl_usd:.2f}")


def process_portfolio_research(session, ctx):
    """RF5 (PRD.md secao 6): 2x/dia, analisa os tokens com posicao aberta
    (Portfolio A) e decide se a carteira B (sinal + LLM) compra/vende/segura.
    Nunca cria posicao em token fora da whitelist, mesmo que o Claude Code
    sugira - fecha o vetor de prompt injection via resultado de busca.
    Retorna o ResearchRun se rodou (sucesso ou erro), None se pulou o ciclo
    (should_run/sem radar)."""
    if not claude_research.should_run(session, "portfolio"):
        return None

    radar = claude_research.radar_tokens(session)
    if not radar:
        _log("Pesquisa de portfolio: nada em posicao aberta ainda, pulando esta rodada.")
        return None

    _log(f"Rodando pesquisa de portfolio via Claude Code ({len(radar)} tokens no radar)...")
    run = claude_research.run_portfolio_research(session)
    if run.status != "ok":
        _log(f"  pesquisa de portfolio falhou: {run.error_detail}")
        return run

    radar_by_address = {t.contract_address: t for t in radar}
    for item in run.structured_output or []:
        if not isinstance(item, dict):
            continue
        addr = item.get("contract_address")
        token = radar_by_address.get(addr)
        if token is None:
            _log(f"  [portfolio-B] ignorando item fora da whitelist: {addr}")
            continue

        pos_a = (
            session.query(Position)
            .filter_by(token_id=token.id, portfolio="A")
            .filter(Position.closed_at.is_(None))
            .first()
        )
        if pos_a is None:
            continue
        category = pos_a.category

        action = item.get("action")
        confidence = item.get("confidence") or 0.0
        justificativa = (item.get("justificativa") or "")[:300]

        if action == "buy":
            try_execute_buy(
                session, ctx, token, category,
                f"Research LLM (conf={confidence:.2f}): {justificativa}",
                portfolio="B", research_run_id=run.id,
            )
        elif action == "sell":
            pos_b = simulation.get_open_position(session, token.id, category, "B")
            if pos_b is None:
                continue
            try:
                snapshot = fetch_and_record_snapshot(session, ctx, token)
            except Exception as e:
                _log(f"  falhou snapshot pra venda sugerida pela LLM: {e}")
                continue
            price = snapshot.get("price_usd")
            if not price:
                continue
            trade = simulation.execute_simulated_sell(
                session, token, category, price, snapshot.get("liquidity_usd"),
                f"Research LLM sell (conf={confidence:.2f}): {justificativa}", portfolio="B",
            )
            if trade:
                _log(f"  [{category}/B] VENDA simulada (research): pnl=${trade.pnl_usd:.2f}")
        # action == "hold": nao faz nada, de proposito

    return run


def process_snipe_discovery(session):
    """RF6 (PRD.md secao 5): 2x/dia, caca lancamentos novos. So descobre e
    registra snipe_targets - quem dispara a compra e check_snipe_triggers.
    Retorna o ResearchRun se rodou, None se pulou (should_run)."""
    if not claude_research.should_run(session, "snipe_discovery"):
        return None
    _log("Rodando caca de sniping via Claude Code...")
    run = claude_research.run_snipe_discovery(session)
    if run.status != "ok":
        _log(f"  snipe discovery falhou: {run.error_detail}")
        return run
    n = len(run.structured_output or [])
    _log(f"  snipe discovery: {n} candidatos brutos, ver quantos viraram snipe_targets no dashboard.")
    return run


def check_snipe_triggers(session, ctx) -> None:
    """Trigger continuo e deterministico (PRD.md secao 5) - sem LLM. Tenta
    resolver o contrato de alvos ainda sem endereco (via busca no site) e
    dispara a compra simulada assim que resolvido."""
    if kill_switch_active():
        return

    pending = (
        session.query(SnipeTarget)
        .filter(SnipeTarget.fired_at.is_(None))
        .filter(SnipeTarget.outcome.is_(None))
        .all()
    )
    if not pending:
        return
    _log(f"Checando {len(pending)} alvos de sniping/relampago...")

    now = utcnow()
    for target in pending:
        age_hours = (now - target.created_at).total_seconds() / 3600
        if age_hours > config.SNIPE_TARGET_MAX_AGE_HOURS:
            target.outcome = "expired"
            session.commit()
            _log(f"  [sniping] '{target.token_name}' expirou sem resolver contrato ({age_hours:.0f}h).")
            continue

        if not target.contract_address:
            resolved = fomo_client.search_token_by_name(ctx, target.token_name)
            if resolved is None:
                continue
            target.chain, target.contract_address = resolved
            target.resolved_at = now
            session.commit()
            _log(f"  [sniping] '{target.token_name}' resolvido: {target.chain}/{target.contract_address[:10]}...")

        token = get_or_create_token(session, target.chain, target.contract_address, symbol=target.token_name)
        source = target.discovery_source or target.platform or ""
        if target.strategy == "relampago":
            execute_relampago_flip(session, ctx, token, f"Snipe Relampago: {source}")
        else:
            try_execute_buy(session, ctx, token, "sniping", f"Snipe: {source}")
        target.fired_at = now
        target.outcome = "fired"
        session.commit()


def execute_relampago_flip(session, ctx, token: Token, reason: str) -> None:
    """Segundo sniper (ADR 020): compra e tenta vender quase no mesmo
    instante, pra pegar so o pump inicial de um lancamento. Ao contrario do
    resto do runner, a janela de observacao roda AQUI DENTRO (bloqueando o
    ciclo por ate RELAMPAGO_MAX_HOLD_SECONDS) - esperar o proximo ciclo do
    loop (~10 min) seria devagar demais pro proposito. Se mais de um alvo
    relampago disparar no mesmo ciclo, um espera o outro - aceito por ora."""
    try_execute_buy(session, ctx, token, "relampago", reason)
    position = simulation.get_open_position(session, token.id, "relampago", "A")
    if position is None:
        return  # nao comprou (bloqueado pelo Scam Gate, filtrado, banca insuficiente...)

    _log(f"  [relampago] comprado, observando por ate {config.RELAMPAGO_MAX_HOLD_SECONDS}s pra vender...")
    deadline = time.monotonic() + config.RELAMPAGO_MAX_HOLD_SECONDS
    while time.monotonic() < deadline:
        time.sleep(config.RELAMPAGO_POLL_SECONDS)
        try:
            snapshot = fetch_and_record_snapshot(session, ctx, token)
        except Exception as e:
            _log(f"  [relampago] falhou snapshot durante a observacao: {e}")
            continue
        price = snapshot.get("price_usd")
        if not price:
            continue
        change_pct = (price - position.avg_entry_price_usd) / position.avg_entry_price_usd
        if change_pct >= config.RELAMPAGO_TAKE_PROFIT_PCT or change_pct <= config.RELAMPAGO_STOP_LOSS_PCT:
            break

    try:
        snapshot = fetch_and_record_snapshot(session, ctx, token)
        price = snapshot.get("price_usd")
    except Exception:
        price = None

    if not price:
        _log("  [relampago] sem preco final pra vender - fica pro check_exits normal como rede de seguranca.")
        return

    trade = simulation.execute_simulated_sell(
        session, token, "relampago", price, snapshot.get("liquidity_usd"),
        "Flip relampago - fim da janela de observacao", portfolio="A",
    )
    if trade:
        _log(f"  [relampago] VENDA (flip): pnl=${trade.pnl_usd:.2f}")


_consecutive_empty_leaderboard = 0  # estado do processo, nao persiste entre reinicios - ver ADR 022


def _ensure_fomo_session(session) -> bool:
    """Sessao viva? Se nao, abre a janela de login pro usuario e espera (ver
    backend/session_login.py). So vira alerta quando o login nao acontece -
    sessao vencida deixou de ser motivo pra parar o bot ate alguem reparar
    na mao."""
    if session_login.session_is_alive():
        alerts.resolve_alert(session, "session_dead")
        return True

    _log("Sessao do fomo.family vencida - abrindo a janela de login.")
    ok, detail = session_login.login_interactively(log=lambda m: _log(f"  [login] {m}"))
    if ok:
        alerts.resolve_alert(session, "session_dead")
        return True

    msg = f"Sessao do fomo.family vencida e o login nao foi concluido. {detail}"
    _log(f"ERRO: {msg}")
    alerts.raise_alert(session, "session_dead", msg)
    return False


def run_cycle() -> None:
    global _consecutive_empty_leaderboard, _current_config_version_id
    init_db()
    session = get_session()
    try:
        _current_config_version_id = config_versioning.get_or_create_active_version(session).id
        for cat in validation.CATEGORIES:
            validation.check_and_apply_gate(session, cat)

        if not _ensure_fomo_session(session):
            return

        with fomo_client.browser_context() as ctx:
            leaderboard_count = ingest_leaderboard_and_profiles(session, ctx)
            if leaderboard_count == 0:
                _consecutive_empty_leaderboard += 1
            else:
                _consecutive_empty_leaderboard = 0
            if _consecutive_empty_leaderboard >= 3:
                alerts.raise_alert(
                    session, "empty_data",
                    f"Leaderboard voltou vazio {_consecutive_empty_leaderboard} ciclos seguidos - o site pode ter mudado ou a sessao esta com problema.",
                )
            elif _consecutive_empty_leaderboard == 0:
                alerts.resolve_alert(session, "empty_data")

            check_exits(session, ctx)

            cruzamento = signal_engine.compute_cruzamento_candidates(session)
            _log(f"Candidatos Cruzamento: {len(cruzamento)}")
            for c in cruzamento:
                if c["side"] != "buy":
                    continue  # venda por cruzamento fecha posicao existente, ja coberta em check_exits via stop/take/time; v1 nao vende a mercado so por sinal contrario
                token = session.query(Token).filter_by(id=c["token_id"]).one()
                try_execute_buy(session, ctx, token, "cruzamento", c["reason"])

            wallet_candidates = signal_engine.compute_wallet_category_candidates(session)
            _log(f"Candidatos Urgente/Emergentes: {len(wallet_candidates)}")
            for c in wallet_candidates:
                action = session.query(WalletAction).filter_by(id=c["wallet_action_id"]).one()
                if action.processed:
                    continue
                token = session.query(Token).filter_by(id=c["token_id"]).one()
                try_execute_buy(session, ctx, token, c["category"], c["reason"])
                action.processed = True
                session.commit()

            check_snipe_triggers(session, ctx)

            portfolio_run = process_portfolio_research(session, ctx)
            snipe_run = process_snipe_discovery(session)
            # None = ciclo pulado (nao era hora / sem radar), nao mexe no alerta
            # existente; so ok/erro decide o estado do alerta de falha do LLM.
            failed_runs = [r for r in (portfolio_run, snipe_run) if r is not None and r.status == "erro"]
            if failed_runs:
                detalhe = "; ".join(f"{r.run_type}: {r.error_detail}" for r in failed_runs)
                alerts.raise_alert(session, "llm_failed", f"Pesquisa via Claude Code falhou - {detalhe}")
            elif any(r is not None and r.status == "ok" for r in (portfolio_run, snipe_run)):
                alerts.resolve_alert(session, "llm_failed")

        _log("Ciclo concluido.")
    finally:
        session.close()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--loop", type=int, default=0, help="segundos entre ciclos; 0 = roda um ciclo e sai")
    args = parser.parse_args()

    if args.loop <= 0:
        run_cycle()
        return

    while True:
        try:
            run_cycle()
        except Exception:
            _log("ERRO no ciclo:")
            traceback.print_exc()
        _log(f"Dormindo {args.loop}s ate o proximo ciclo...")
        time.sleep(args.loop)


if __name__ == "__main__":
    main()
