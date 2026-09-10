import os

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from . import config
from .models import Base, FictitiousWallet

os.makedirs(config.DATA_DIR, exist_ok=True)

engine = create_engine(config.DATABASE_URL, echo=False)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def init_db() -> None:
    Base.metadata.create_all(engine)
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
