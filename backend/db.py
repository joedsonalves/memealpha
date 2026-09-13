import os

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from . import config
from .models import Base, FictitiousWallet

os.makedirs(config.DATA_DIR, exist_ok=True)

engine = create_engine(config.DATABASE_URL, echo=False)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


# Colunas adicionadas depois que o banco de alguem ja existia. create_all()
# so cria TABELA nova, nunca coluna nova - sem isto um banco antigo quebra
# com "no such column" na primeira query. Idempotente: roda todo boot.
_ADDED_COLUMNS = {
    "wallets": {"leaderboard_rank": "INTEGER"},
}


def _migrate_columns() -> None:
    with engine.begin() as conn:
        for table, columns in _ADDED_COLUMNS.items():
            existing = {row[1] for row in conn.exec_driver_sql(f"PRAGMA table_info({table})")}
            if not existing:
                continue  # tabela ainda nao existe - create_all cuida dela
            for name, ddl_type in columns.items():
                if name not in existing:
                    conn.exec_driver_sql(f"ALTER TABLE {table} ADD COLUMN {name} {ddl_type}")


def init_db() -> None:
    Base.metadata.create_all(engine)
    _migrate_columns()
    with SessionLocal() as session:
        # A/B por categoria de whale-tracking (PRD.md secao 6); sniping so
        # tem portfolio A - nao existe "sniping + LLM" separado, o Discovery
        # ja E a etapa de LLM (PRD.md secao 5).
        combos = [
            ("urgente", "A"), ("urgente", "B"),
            ("emergentes", "A"), ("emergentes", "B"),
            ("cruzamento", "A"), ("cruzamento", "B"),
            ("sniping", "A"),
            ("relampago", "A"),  # segundo sniper - compra e flip quase imediato, ver ADR 020
        ]
        for category, portfolio in combos:
            existing = (
                session.query(FictitiousWallet)
                .filter_by(category=category, portfolio=portfolio)
                .one_or_none()
            )
            if existing is None:
                session.add(
                    FictitiousWallet(
                        category=category,
                        portfolio=portfolio,
                        cash_usd=config.FICTITIOUS_STARTING_CASH_USD,
                    )
                )
        session.commit()


def get_session() -> Session:
    return SessionLocal()
