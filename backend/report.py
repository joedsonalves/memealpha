"""Relatorio rapido em texto do estado do bot, pra ler sem abrir o dashboard.
Uso: python -m backend.report
"""

from . import settings, signal_engine, simulation
from .db import get_session, init_db
from .models import Position, Token, Trade, Wallet


def main() -> None:
    init_db()
    session = get_session()
    try:
        banca = simulation.get_fictitious_wallet(session)
        abertas = session.query(Position).filter(Position.closed_at.is_(None)).all()
        custo_aberto = sum(p.quantity * p.avg_entry_price_usd for p in abertas)
        fechados = session.query(Trade).filter_by(side="sell").all()
        pnl = sum(t.pnl_usd or 0.0 for t in fechados)

        print("=== Banca ===")
        print(f"  caixa livre      ${banca.cash_usd:,.2f}")
        print(f"  em posicao       ${custo_aberto:,.2f}  ({len(abertas)} posicoes)")
        print(f"  pnl realizado    ${pnl:,.2f}  ({len(fechados)} trades fechados)")

        top_n = settings.get(session, "top_n_baleias")
        print(f"\n=== Regra atual ===")
        print(
            f"  compra: {settings.get(session, 'min_baleias')} baleias do top {top_n} "
            f"em {settings.get(session, 'janela_sinal_horas'):g}h"
        )
        print(
            f"  venda:  {settings.get(session, 'vender_apos_n_vendas')} baleia(s) do sinal vendendo, "
            f"ou +{settings.get(session, 'take_profit_pct') * 100:g}%"
        )
        print(
            f"  stake:  {settings.get(session, 'stake_pct_banca') * 100:g}% do caixa utilizavel, "
            f"teto ${settings.get(session, 'stake_teto_usd'):,.0f}"
        )
        reserva = settings.get(session, "banca_inicial_usd") * settings.get(session, "reserva_caixa_pct")
        destrava = "sinal convicto destrava" if settings.get(session, "reserva_liberada_na_conviccao") else "piso duro"
        print(f"  reserva: ${reserva:,.2f} intocavel ({destrava}) - caixa utilizavel hoje: ${simulation.caixa_utilizavel(session, banca.cash_usd):,.2f}")
        print(
            f"  convicto: {settings.get(session, 'conviccao_min_baleias')}+ baleias entram com "
            f"{settings.get(session, 'stake_multiplicador_conviccao'):g}x"
        )

        print("\n=== Posicoes abertas ===")
        if not abertas:
            print("  (nenhuma)")
        for p in abertas:
            token = session.query(Token).filter_by(id=p.token_id).one()
            sairam = signal_engine.baleias_que_sairam(session, p)
            handles = [
                w.handle for w in session.query(Wallet).filter(Wallet.id.in_(p.signal_wallet_ids or [])).all()
            ]
            saida = f"  JA SAIRAM: {', '.join(sairam)}" if sairam else ""
            print(
                f"  {(token.symbol or token.contract_address[:10]):14s} "
                f"custo=${p.quantity * p.avg_entry_price_usd:8,.2f} "
                f"baleias={','.join(handles) or '--'}{saida}"
            )

        print("\n=== Ultimos trades ===")
        trades = session.query(Trade).order_by(Trade.ts_fill.desc()).limit(20).all()
        if not trades:
            print("  (nenhum ainda)")
        for t in trades:
            token = session.query(Token).filter_by(id=t.token_id).one()
            resultado = f"pnl=${t.pnl_usd:,.2f}" if t.pnl_usd is not None else ""
            print(
                f"  {t.ts_fill:%d/%m %H:%M} {t.side:4s} {(token.symbol or token.contract_address[:10]):14s} "
                f"${t.size_usd:8,.2f} {resultado}"
            )
    finally:
        session.close()


if __name__ == "__main__":
    main()
