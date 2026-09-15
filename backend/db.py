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
    "positions": {
        "signal_wallet_ids": "JSON",
        "peak_price_usd": "FLOAT",
        "gas_acumulado_usd": "FLOAT DEFAULT 0",
    },
    "trades": {"gas_usd": "FLOAT"},
    "launch_observations": {
        "fonte": "VARCHAR(16)",
        "metricas_maduras": "JSON",
        "metricas_maduras_em": "DATETIME",
        "pico_mult": "FLOAT",
        "horas_ate_pico": "FLOAT",
        "sinais_iniciais": "JSON",
        "sinais_iniciais_em": "DATETIME",
    },
    "tokens": {
        "launched_at": "DATETIME",
        "launch_factory": "VARCHAR(64)",
        "launch_factory_name": "VARCHAR(128)",
        "projeto_listado": "BOOLEAN",
        "listado_rank": "INTEGER",
        "listado_cexs": "INTEGER",
        "listado_checado_em": "DATETIME",
    },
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
        # Uma banca so (ADR 025). As 8 bancas por categoria x portfolio
        # sairam: dividir 15 trades fechados por 8 nao respondia nada.
        from . import settings, simulation

        existente = (
            session.query(FictitiousWallet)
            .filter_by(category=simulation.CATEGORIA, portfolio=simulation.PORTFOLIO)
            .one_or_none()
        )
        if existente is None:
            session.add(
                FictitiousWallet(
                    category=simulation.CATEGORIA,
                    portfolio=simulation.PORTFOLIO,
                    cash_usd=settings.get(session, "banca_inicial_usd"),
                )
            )
        session.commit()


def get_session() -> Session:
    return SessionLocal()
