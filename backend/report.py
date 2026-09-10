"""Relatorio rapido em texto do estado do bot - substitui a UI ate a Fase 2
(PRD.md secao 15) existir. Uso: python -m backend.report
"""

from .db import get_session, init_db
from .models import FictitiousWallet, Position, Token, Trade, Wallet


def main() -> None:
    init_db()
    session = get_session()
    try:
        print("=== Bancas ficticias ===")
        for w in session.query(FictitiousWallet).all():
            print(f"  {w.category:12s} cash=${w.cash_usd:,.2f}")

        print("\n=== Carteiras classificadas ===")
        classified = session.query(Wallet).filter(Wallet.category.isnot(None)).all()
        if not classified:
            print("  (nenhuma ainda)")
        for w in classified:
            print(
                f"  @{w.handle:20s} {w.category:10s} seguidores={w.followers_count} "
                f"pnl_all=${w.pnl_allzeit_usd:,.0f} trades={w.trades_count}"
            )

        print("\n=== Posicoes abertas ===")
        open_positions = session.query(Position).filter(Position.closed_at.is_(None)).all()
        if not open_positions:
            print("  (nenhuma)")
        for p in open_positions:
            token = session.query(Token).filter_by(id=p.token_id).one()
            print(
                f"  {p.category:10s} {token.chain}/{token.contract_address[:10]}... "
                f"qty={p.quantity:.4f} entry=${p.avg_entry_price_usd:.6f}"
            )

        print("\n=== Ultimos trades ===")
        trades = session.query(Trade).order_by(Trade.ts_fill.desc()).limit(20).all()
        if not trades:
            print("  (nenhum ainda)")
        for t in trades:
            token = session.query(Token).filter_by(id=t.token_id).one()
            pnl = f"pnl=${t.pnl_usd:.2f}" if t.pnl_usd is not None else ""
            print(
                f"  {t.ts_fill:%Y-%m-%d %H:%M} {t.category:10s} {t.side:4s} "
                f"{token.chain}/{token.contract_address[:10]}... ${t.size_usd:.2f} {pnl}"
            )
    finally:
        session.close()


if __name__ == "__main__":
    main()
