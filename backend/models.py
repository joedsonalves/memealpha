"""Modelos ORM. Subconjunto pragmatico do schema desenhado no PRD.md secao 7
(SQLite para comecar a rodar hoje, nao Postgres - ver
MemeAlpha-Vault/decisoes/ADR 012). Normalizar mais tarde se o volume pedir.
"""

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utcnow() -> datetime:
    # SQLite/SQLAlchemy guarda DateTime como naive - se misturarmos aware e
    # naive, comparacoes (ex.: decay do Signal Score, time-stop) quebram com
    # TypeError assim que o valor volta do banco. Padroniza tudo em naive UTC.
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


class Token(Base):
    """Identidade sempre por (chain, contract_address) - nunca por ticker.
    Ver MemeAlpha-Vault/regras/Nunca identificar token por ticker.
    """

    __tablename__ = "tokens"
    __table_args__ = (UniqueConstraint("chain", "contract_address", name="uq_token_chain_address"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    chain: Mapped[str] = mapped_column(String(32), index=True)
    contract_address: Mapped[str] = mapped_column(String(128), index=True)
    symbol: Mapped[str | None] = mapped_column(String(64), nullable=True)
    name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    snapshots: Mapped[list["TokenSnapshot"]] = relationship(back_populates="token")


class Wallet(Base):
    __tablename__ = "wallets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    handle: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    display_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    clan: Mapped[str | None] = mapped_column(String(128), nullable=True)
    followers_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    pnl_allzeit_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    trades_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # "urgente" | "emergentes" | None (nao classificada / nao qualifica ainda)
    category: Mapped[str | None] = mapped_column(String(32), nullable=True)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    profile_checked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class TokenSnapshot(Base):
    __tablename__ = "token_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    token_id: Mapped[int] = mapped_column(ForeignKey("tokens.id"), index=True)
    ts: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    price_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    market_cap_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    liquidity_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    holders: Mapped[int | None] = mapped_column(Integer, nullable=True)
    top10_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    buy_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sell_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    distinct_buyers: Mapped[int | None] = mapped_column(Integer, nullable=True)
    distinct_sellers: Mapped[int | None] = mapped_column(Integer, nullable=True)
    raw_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    token: Mapped["Token"] = relationship(back_populates="snapshots")


class WalletAction(Base):
    __tablename__ = "wallet_actions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    wallet_id: Mapped[int] = mapped_column(ForeignKey("wallets.id"), index=True)
    token_id: Mapped[int | None] = mapped_column(ForeignKey("tokens.id"), nullable=True, index=True)
    symbol_raw: Mapped[str | None] = mapped_column(String(64), nullable=True)
    action: Mapped[str] = mapped_column(String(8))  # "buy" | "sell"
    ts_observed: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    size_usd_estimate: Mapped[float | None] = mapped_column(Float, nullable=True)
    resolved: Mapped[bool] = mapped_column(Boolean, default=False)
    # ja virou tentativa de sinal (buy/sell simulado ou descartado)? evita
    # reavaliar a mesma acao em todo ciclo do runner para sempre.
    processed: Mapped[bool] = mapped_column(Boolean, default=False)
    # evita reprocessar a mesma linha de swap em ciclos seguintes
    dedupe_key: Mapped[str] = mapped_column(String(256), unique=True, index=True)


class ScamCheck(Base):
    __tablename__ = "scam_checks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    token_id: Mapped[int] = mapped_column(ForeignKey("tokens.id"), index=True)
    ts: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    top10_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    cluster_flag: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    verdict: Mapped[str] = mapped_column(String(32))  # CLEAN | SUSPECT | BLOCKED
    insufficient_history: Mapped[bool] = mapped_column(Boolean, default=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    raw_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)


class Position(Base):
    """Posicao simulada aberta/fechada por categoria. A checagem de posicao
    existente (PRD.md secao 3) consulta esta tabela antes de qualquer entrada.
    """

    __tablename__ = "positions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    token_id: Mapped[int] = mapped_column(ForeignKey("tokens.id"), index=True)
    category: Mapped[str] = mapped_column(String(32), index=True)  # urgente|emergentes|cruzamento
    quantity: Mapped[float] = mapped_column(Float, default=0.0)
    avg_entry_price_usd: Mapped[float] = mapped_column(Float, default=0.0)
    opened_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    __table_args__ = (UniqueConstraint("token_id", "category", name="uq_open_position_per_category"),)


class Trade(Base):
    """Decisao + execucao simulada combinadas (v1 pragmatico - PRD.md
    distingue decisions/executions separadamente; aqui fica um so registro,
    o suficiente para responder 'qual foi a melhor configuracao'."""

    __tablename__ = "trades"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    token_id: Mapped[int] = mapped_column(ForeignKey("tokens.id"), index=True)
    category: Mapped[str] = mapped_column(String(32), index=True)
    side: Mapped[str] = mapped_column(String(8))  # buy | sell
    ts_signal: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    ts_fill: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    size_usd: Mapped[float] = mapped_column(Float)
    modeled_slippage_pct: Mapped[float] = mapped_column(Float)
    fill_price_usd: Mapped[float] = mapped_column(Float)
    pnl_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    scam_check_id: Mapped[int | None] = mapped_column(ForeignKey("scam_checks.id"), nullable=True)


class FictitiousWallet(Base):
    """Uma linha por categoria - cada categoria roda sua propria banca
    ficticia isolada (PRD.md secao 2: comparar taxa de acerto por categoria)."""

    __tablename__ = "fictitious_wallets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    category: Mapped[str] = mapped_column(String(32), unique=True)
    cash_usd: Mapped[float] = mapped_column(Float)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
