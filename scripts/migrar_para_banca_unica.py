"""Migracao unica: das 8 bancas por categoria x portfolio para a banca unica
da estrategia das baleias (ADR 025).

O que faz, nesta ordem:

1. Fecha a preco atual toda posicao aberta da dinamica antiga, usando a
   contabilidade ANTIGA (cada venda credita a banca da propria
   categoria/portfolio). Isso existe pra Run 1 fechar com resultado de
   verdade, em vez de 48 posicoes em aberto para sempre.
2. Arquiva o banco inteiro com as posicoes ja fechadas.
3. Zera o estado de trading (trades, posicoes, baselines, bancas, gates) e
   cria a banca unica.

O que NAO apaga, de proposito: tokens, snapshots de preco, carteiras, acoes
de baleia, checagens do Scam Gate, pesquisas, alvos de sniping. Esse e o
dado coletado - e o que permite testar a regra nova contra o passado.

Uso:
    python -m scripts.migrar_para_banca_unica          # simulacao, nao grava
    python -m scripts.migrar_para_banca_unica --sim    # executa de verdade
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend import baselines, config, fomo_client, settings, simulation  # noqa: E402
from backend.db import get_session, init_db  # noqa: E402
from backend.models import (  # noqa: E402
    Baseline,
    CategoryGate,
    FictitiousWallet,
    Position,
    Token,
    Trade,
    utcnow,
)
from scripts.arquivar_run import arquivar  # noqa: E402

NOME_DO_ARQUIVO = "2026-09-13 - fase1 categorias A-B (fechada)"


def fechar_posicoes_antigas(session, ctx, executar: bool) -> tuple[int, float]:
    abertas = session.query(Position).filter(Position.closed_at.is_(None)).all()
    print(f"Posicoes abertas a fechar: {len(abertas)}")
    fechadas, pnl_total = 0, 0.0

    for position in abertas:
        token = session.query(Token).filter_by(id=position.token_id).one()
        rotulo = f"{token.symbol or token.contract_address[:10]} [{position.category}/{position.portfolio}]"
        try:
            snapshot = fomo_client.get_token_snapshot(ctx, token.chain, token.contract_address)
        except Exception as exc:
            print(f"  {rotulo}: falhou o snapshot ({exc}) - fica aberta")
            continue

        preco = snapshot.get("price_usd")
        if not preco:
            print(f"  {rotulo}: sem preco no site - fica aberta")
            continue

        tamanho_usd = position.quantity * preco
        slippage = simulation.compute_slippage_pct(tamanho_usd, snapshot.get("liquidity_usd"))
        preco_execucao = preco * (1 - slippage) * (1 - config.SIMULATED_FEE_PCT)
        pnl = (preco_execucao - position.avg_entry_price_usd) * position.quantity
        pnl_total += pnl
        fechadas += 1
        print(f"  {rotulo}: pnl ${pnl:,.2f}")

        if not executar:
            continue

        agora = utcnow()
        trade = Trade(
            token_id=token.id,
            category=position.category,   # contabilidade ANTIGA de proposito:
            portfolio=position.portfolio,  # esta venda pertence a Run 1
            side="sell",
            ts_signal=agora,
            ts_fill=agora,
            size_usd=position.quantity * preco_execucao,
            modeled_slippage_pct=slippage,
            fill_price_usd=preco_execucao,
            pnl_usd=pnl,
            is_simulated=True,
            reason="Fechamento da Run 1 - virada para banca unica (ADR 025)",
        )
        session.add(trade)

        banca = (
            session.query(FictitiousWallet)
            .filter_by(category=position.category, portfolio=position.portfolio)
            .one_or_none()
        )
        if banca is not None:
            banca.cash_usd += position.quantity * preco_execucao
            banca.updated_at = agora

        entrada_em = position.opened_at
        position.quantity = 0
        position.closed_at = agora
        session.commit()
        baselines.compute_and_record_baseline(session, trade, token.id, entrada_em, agora)

    return fechadas, pnl_total


def zerar_estado_de_trading(session) -> None:
    """Apaga SO o que e resultado da dinamica antiga. Dado coletado fica."""
    for modelo in (Baseline, Trade, Position, CategoryGate, FictitiousWallet):
        apagadas = session.query(modelo).delete()
        print(f"  {modelo.__tablename__}: {apagadas} linhas apagadas")
    session.commit()

    session.add(
        FictitiousWallet(
            category=simulation.CATEGORIA,
            portfolio=simulation.PORTFOLIO,
            cash_usd=settings.get(session, "banca_inicial_usd"),
        )
    )
    session.commit()
    print(f"  banca unica criada com ${settings.get(session, 'banca_inicial_usd'):,.2f}")


def main() -> None:
    executar = "--sim" in sys.argv
    if not executar:
        print("MODO SIMULACAO - nada sera gravado. Rode com --sim para valer.\n")

    init_db()
    session = get_session()
    try:
        with fomo_client.browser_context() as ctx:
            fechadas, pnl = fechar_posicoes_antigas(session, ctx, executar)
        print(f"\n{fechadas} posicoes fechadas, PnL somado: ${pnl:,.2f}")

        if not executar:
            print("\n(simulacao: o arquivamento e a limpeza nao rodaram)")
            return

        destino = arquivar(NOME_DO_ARQUIVO)
        print(f"\nArquivado em: {destino}")

        print("\nZerando o estado de trading:")
        zerar_estado_de_trading(session)
        print("\nPronto. O dado coletado (snapshots, acoes de baleia, carteiras) continua no banco.")
    finally:
        session.close()


if __name__ == "__main__":
    main()
