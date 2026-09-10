"""Baseline duplo por trade fechado (PRD.md secao 8 e 10, item 6 do raio-X do
ADR 021): sem isso nao da pra responder "o bot bate o obvio?" com rigor, so
com a sensacao de "parece que sim".

- **buy-and-hold do mesmo token, mesma janela**: retorno puro do preco entre
  a abertura e o fechamento da posicao, sem a fricacao de slippage/fee nem a
  regra de saida do bot (stop/take/time-stop). Compara execucao+estrategia
  contra so ter segurado.
- **cesta aleatoria**: media do retorno de outros tokens trackeados na mesma
  janela, usando os `TokenSnapshot` que o bot ja coleta (ver ADR 021 item 1)
  como proxy de "memecoin generica do dia" - sem API de mercado paga.

Sem dado suficiente (janela sem snapshot de outro token por perto), devolve
None em vez de inventar numero - mesma regra do Scam Gate (ADR 015).
"""

import random
from datetime import datetime

from sqlalchemy.orm import Session

from . import config
from .models import Baseline, Trade, TokenSnapshot

MAX_SNAPSHOT_STALENESS_HOURS = 24


def _nearest_price(session: Session, token_id: int, ts: datetime) -> float | None:
    before = (
        session.query(TokenSnapshot)
        .filter(TokenSnapshot.token_id == token_id, TokenSnapshot.ts <= ts, TokenSnapshot.price_usd.isnot(None))
        .order_by(TokenSnapshot.ts.desc())
        .first()
    )
    after = (
        session.query(TokenSnapshot)
        .filter(TokenSnapshot.token_id == token_id, TokenSnapshot.ts >= ts, TokenSnapshot.price_usd.isnot(None))
        .order_by(TokenSnapshot.ts.asc())
        .first()
    )
    candidates = [s for s in (before, after) if s is not None]
    if not candidates:
        return None
    closest = min(candidates, key=lambda s: abs((s.ts - ts).total_seconds()))
    if abs((closest.ts - ts).total_seconds()) > MAX_SNAPSHOT_STALENESS_HOURS * 3600:
        return None
    return closest.price_usd


def _compute_random_basket(
    session: Session, exclude_token_id: int, entry_ts: datetime, exit_ts: datetime, n: int
) -> tuple[float | None, int]:
    candidate_ids = [
        row[0]
        for row in session.query(TokenSnapshot.token_id)
        .filter(TokenSnapshot.token_id != exclude_token_id)
        .distinct()
        .all()
    ]
    random.shuffle(candidate_ids)

    pct_changes = []
    for token_id in candidate_ids:
        if len(pct_changes) >= n:
            break
        entry_price = _nearest_price(session, token_id, entry_ts)
        exit_price = _nearest_price(session, token_id, exit_ts)
        if not entry_price or not exit_price:
            continue
        pct_changes.append((exit_price - entry_price) / entry_price * 100)

    if not pct_changes:
        return None, 0
    return sum(pct_changes) / len(pct_changes), len(pct_changes)


def compute_and_record_baseline(
    session: Session,
    trade: Trade,
    token_id: int,
    entry_ts: datetime,
    exit_ts: datetime,
) -> Baseline:
    """Le o preco RAW do proprio token (via TokenSnapshot, o mesmo dado que
    fetch_and_record_snapshot ja grava em toda leitura - ver ADR 021 item 1)
    nos dois extremos da janela - NUNCA o preco de fill simulado do trade.
    Usar o fill simulado faria o buy-and-hold coincidir matematicamente com o
    proprio retorno do bot (mesma base de calculo, slippage e fee incluidos
    dos dois lados), zerando o sinal comparativo que a baseline existe pra
    dar - bug real, pego e corrigido antes de operar com isto de verdade."""
    window_hours = max((exit_ts - entry_ts).total_seconds() / 3600, 0.0)

    raw_entry_price = _nearest_price(session, token_id, entry_ts)
    raw_exit_price = _nearest_price(session, token_id, exit_ts)
    buyhold_pct = (
        (raw_exit_price - raw_entry_price) / raw_entry_price * 100
        if raw_entry_price and raw_exit_price
        else None
    )

    random_basket_pct, n = _compute_random_basket(
        session, token_id, entry_ts, exit_ts, config.BASELINE_RANDOM_BASKET_SIZE
    )

    baseline = Baseline(
        trade_id=trade.id,
        window_hours=window_hours,
        buyhold_pnl_pct=buyhold_pct,
        random_basket_pnl_pct=random_basket_pct,
        random_basket_n=n,
    )
    session.add(baseline)
    session.commit()
    return baseline
