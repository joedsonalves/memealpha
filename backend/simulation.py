"""Motor de simulacao (PRD.md secao 3 e 7): checagem de posicao existente,
slippage modelado, execucao simulada contra a banca ficticia por categoria
e portfolio (A = sinal puro, B = sinal + ajuste da LLM - ver ADR 018).
"""

from sqlalchemy.orm import Session

from . import baselines, config
from .models import FictitiousWallet, Position, Token, Trade, utcnow

CATEGORY_MAX_POSITION_PCT = {
    "urgente": config.URGENTE_MAX_POSITION_PCT_OF_BANKROLL,
    "emergentes": config.EMERGENTE_MAX_POSITION_PCT_OF_BANKROLL,
    "cruzamento": config.CRUZAMENTO_MAX_POSITION_PCT_OF_BANKROLL,
    "sniping": config.SNIPE_MAX_POSITION_PCT_OF_BANKROLL,
    "relampago": config.RELAMPAGO_MAX_POSITION_PCT_OF_BANKROLL,
}


def get_open_position(session: Session, token_id: int, category: str, portfolio: str = "A") -> Position | None:
    return (
        session.query(Position)
        .filter_by(token_id=token_id, category=category, portfolio=portfolio)
        .filter(Position.closed_at.is_(None))
        .one_or_none()
    )


def check_existing_position(session: Session, token_id: int, category: str, portfolio: str = "A") -> str:
    """PRD.md secao 3: roda ANTES do Scam Gate, por ser mais barata.
    Devolve 'entrar_do_zero' | 'ignorar' - v1 nao implementa reforcar/reduzir
    ainda (fica configuravel depois, PRD.md secao 3)."""
    existing = get_open_position(session, token_id, category, portfolio)
    return "ignorar" if existing is not None else "entrar_do_zero"


def compute_slippage_pct(size_usd: float, liquidity_usd: float | None) -> float:
    """PRD.md secao 7: impacto ~= tamanho_ordem / (2 * liquidez_pool)."""
    if not liquidity_usd or liquidity_usd <= 0:
        return 0.05  # sem dado de liquidez - assume impacto conservador alto
    return min(size_usd / (2 * liquidity_usd), 0.5)  # nunca modela >50% de impacto


def compute_position_size_usd(category: str, bankroll_usd: float, liquidity_usd: float | None) -> float:
    max_by_bankroll = bankroll_usd * CATEGORY_MAX_POSITION_PCT[category]
    if liquidity_usd:
        max_by_liquidity = liquidity_usd * config.MAX_POSITION_PCT_OF_POOL_LIQUIDITY
        return max(0.0, min(max_by_bankroll, max_by_liquidity))
    return max(0.0, max_by_bankroll)


def get_fictitious_wallet(session: Session, category: str, portfolio: str = "A") -> FictitiousWallet:
    return session.query(FictitiousWallet).filter_by(category=category, portfolio=portfolio).one()


def execute_simulated_buy(
    session: Session,
    token: Token,
    category: str,
    price_usd: float,
    liquidity_usd: float | None,
    reason: str,
    scam_check_id: int | None,
    portfolio: str = "A",
    research_run_id: int | None = None,
    config_version_id: int | None = None,
) -> Trade | None:
    wallet = get_fictitious_wallet(session, category, portfolio)
    size_usd = compute_position_size_usd(category, wallet.cash_usd, liquidity_usd)
    if size_usd < 1.0:
        return None  # banca insuficiente ou liquidez baixa demais pra operar

    slippage_pct = compute_slippage_pct(size_usd, liquidity_usd)
    fill_price = price_usd * (1 + slippage_pct) * (1 + config.SIMULATED_FEE_PCT)
    quantity = size_usd / fill_price

    now = utcnow()
    trade = Trade(
        token_id=token.id,
        category=category,
        portfolio=portfolio,
        side="buy",
        ts_signal=now,
        ts_fill=now,
        size_usd=size_usd,
        modeled_slippage_pct=slippage_pct,
        fill_price_usd=fill_price,
        pnl_usd=None,
        is_simulated=True,
        reason=reason,
        scam_check_id=scam_check_id,
        research_run_id=research_run_id,
        config_version_id=config_version_id,
    )
    session.add(trade)

    position = get_open_position(session, token.id, category, portfolio)
    if position is None:
        position = Position(
            token_id=token.id,
            category=category,
            portfolio=portfolio,
            quantity=quantity,
            avg_entry_price_usd=fill_price,
            opened_at=now,
        )
        session.add(position)
    else:
        total_cost = position.quantity * position.avg_entry_price_usd + quantity * fill_price
        position.quantity += quantity
        position.avg_entry_price_usd = total_cost / position.quantity

    wallet.cash_usd -= size_usd
    wallet.updated_at = now

    session.commit()
    return trade


def execute_simulated_sell(
    session: Session,
    token: Token,
    category: str,
    price_usd: float,
    liquidity_usd: float | None,
    reason: str,
    portfolio: str = "A",
) -> Trade | None:
    position = get_open_position(session, token.id, category, portfolio)
    if position is None or position.quantity <= 0:
        return None

    wallet = get_fictitious_wallet(session, category, portfolio)
    size_usd = position.quantity * price_usd
    slippage_pct = compute_slippage_pct(size_usd, liquidity_usd)
    fill_price = price_usd * (1 - slippage_pct) * (1 - config.SIMULATED_FEE_PCT)

    pnl_usd = (fill_price - position.avg_entry_price_usd) * position.quantity

    now = utcnow()
    entry_ts = position.opened_at
    quantity = position.quantity

    trade = Trade(
        token_id=token.id,
        category=category,
        portfolio=portfolio,
        side="sell",
        ts_signal=now,
        ts_fill=now,
        size_usd=quantity * fill_price,
        modeled_slippage_pct=slippage_pct,
        fill_price_usd=fill_price,
        pnl_usd=pnl_usd,
        is_simulated=True,
        reason=reason,
        scam_check_id=None,
    )
    session.add(trade)

    wallet.cash_usd += quantity * fill_price
    wallet.updated_at = now

    position.quantity = 0
    position.closed_at = now

    session.commit()

    # baseline compara contra a MESMA janela que a posicao ficou aberta - so
    # da pra calcular depois que trade.id existe (precisa do commit acima).
    baselines.compute_and_record_baseline(session, trade, token.id, entry_ts, now)

    return trade
