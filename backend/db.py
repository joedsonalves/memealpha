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
        for category in ("urgente", "emergentes", "cruzamento"):
            existing = session.query(FictitiousWallet).filter_by(category=category).one_or_none()
            if existing is None:
                session.add(
                    FictitiousWallet(category=category, cash_usd=config.FICTITIOUS_STARTING_CASH_USD)
                )
        session.commit()


def get_session() -> Session:
    return SessionLocal()
