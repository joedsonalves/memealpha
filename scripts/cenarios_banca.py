"""Exercita a banca em cenários extremos, sem esperar dias de bot rodando.

Roda contra um banco TEMPORÁRIO (nunca o de produção) e mostra, passo a passo,
o que acontece com o caixa: compra normal, banca acabando, venda no lucro,
venda no prejuízo, sinal convicto destravando a reserva, e o gás comendo
trade pequeno.

Serve para responder "como ela se vira quando não houver mais saldo" sem
descobrir isso em produção três dias depois.

Uso:
    python -m scripts.cenarios_banca              # banca de $100
    python -m scripts.cenarios_banca --banca 1000
"""

import argparse
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# O banco precisa ser trocado ANTES de importar qualquer coisa que crie engine.
_TMP = os.path.join(tempfile.mkdtemp(prefix="memealpha_cenarios_"), "cenarios.db")
os.environ["MEMEALPHA_DB_OVERRIDE"] = _TMP

from backend import config  # noqa: E402

config.DATABASE_URL = f"sqlite:///{_TMP}"
config.DB_PATH = _TMP

from backend import lancamento, settings, simulation  # noqa: E402
from backend.db import get_session, init_db  # noqa: E402
from backend.models import Token  # noqa: E402

LIQUIDEZ = 500_000.0  # pool grande: isola o efeito do caixa, sem trava de liquidez


def _linha(session, rotulo: str) -> None:
    banca = simulation.get_fictitious_wallet(session)
    livre = simulation.caixa_utilizavel(session, banca.cash_usd)
    print(f"    {rotulo:<46} caixa ${banca.cash_usd:>9,.2f}   utilizável ${livre:>9,.2f}")


def _token(session, simbolo: str) -> Token:
    t = Token(chain="robinhood", contract_address=f"0x{abs(hash(simbolo)):040x}"[:42], symbol=simbolo)
    session.add(t)
    session.commit()
    return t


def comprar(session, simbolo: str, preco: float, n_baleias: int = 2):
    token = _token(session, simbolo)
    trade = simulation.execute_simulated_buy(
        session, token, price_usd=preco, liquidity_usd=LIQUIDEZ,
        reason=f"cenario ({n_baleias} baleias)", signal_wallet_ids=list(range(n_baleias)),
    )
    if trade is None:
        print(f"  [{simbolo}] NAO COMPROU - entrada ficaria abaixo do mínimo ou sem caixa")
        return None, token
    print(f"  [{simbolo}] comprou ${trade.size_usd:,.2f} @ ${trade.fill_price_usd:.6f} (gás ${trade.gas_usd:.2f})")
    return trade, token


def vender(session, token: Token, preco: float, motivo: str):
    trade = simulation.execute_simulated_sell(
        session, token, price_usd=preco, liquidity_usd=LIQUIDEZ, reason=motivo
    )
    if trade is None:
        print(f"  [{token.symbol}] nada a vender")
        return None
    print(f"  [{token.symbol}] vendeu por ${trade.size_usd:,.2f} -> PnL ${trade.pnl_usd:+,.2f} ({motivo})")
    return trade


def comprar_lancamento(session, simbolo: str, preco: float):
    """Entrada da categoria de lancamento: stake FIXO, sem % da banca."""
    token = _token(session, simbolo)
    trade = simulation.execute_simulated_buy(
        session, token, price_usd=preco, liquidity_usd=LIQUIDEZ,
        reason="cenario de lancamento", categoria=lancamento.CATEGORIA,
        size_usd_fixo=settings.get(session, "lancamento_stake_usd"),
    )
    if trade is None:
        print(f"  [{simbolo}] NAO COMPROU - sem caixa para o stake de lancamento")
        return None, token
    print(f"  [{simbolo}] comprou ${trade.size_usd:,.2f} @ ${trade.fill_price_usd:.8f} (gas ${trade.gas_usd:.2f})")
    return trade, token


def caminhar(session, token: Token, precos: list[float]) -> None:
    """Passa o preco por um caminho e aplica a regra dos +3000% em cada passo -
    o mesmo que o runner faz a cada ciclo, sem esperar o ciclo."""
    posicao = simulation.get_open_position(session, token.id, lancamento.CATEGORIA)
    if posicao is None:
        return
    entrada = posicao.avg_entry_price_usd
    for preco in precos:
        if preco > (posicao.peak_price_usd or 0.0):
            posicao.peak_price_usd = preco
            session.commit()
        pico = posicao.peak_price_usd or entrada
        motivo = lancamento.motivo_de_saida(session, posicao, preco, pico)
        print(f"    preco {preco / entrada:>7,.1f}x   pico {pico / entrada:>7,.1f}x   -> {motivo or 'segura'}")
        if motivo:
            trade = simulation.execute_simulated_sell(
                session, token, price_usd=preco, liquidity_usd=LIQUIDEZ,
                reason=motivo, categoria=lancamento.CATEGORIA,
            )
            if trade:
                print(f"  [{token.symbol}] vendeu por ${trade.size_usd:,.2f} -> PnL ${trade.pnl_usd:+,.2f}")
            return
    print(f"  [{token.symbol}] SEGUE ABERTA - nada nesta categoria fechou a posicao")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--banca", type=float, default=100.0)
    parser.add_argument("--minimo", type=float, default=None, help="stake mínimo (default: o configurado)")
    args = parser.parse_args()

    init_db()
    session = get_session()
    try:
        settings.set(session, "banca_inicial_usd", args.banca)
        if args.minimo is not None:
            settings.set(session, "stake_minimo_usd", args.minimo)
        banca = simulation.get_fictitious_wallet(session)
        banca.cash_usd = args.banca
        session.commit()

        pct = settings.get(session, "stake_pct_banca")
        reserva = settings.get(session, "reserva_caixa_pct")
        minimo = settings.get(session, "stake_minimo_usd")
        gas = settings.get(session, "gas_usd_por_transacao")
        print(f"=== Banca de ${args.banca:,.2f} ===")
        print(f"stake {pct:.0%} | reserva {reserva:.0%} (= ${args.banca * reserva:,.2f}) | "
              f"mínimo ${minimo:,.2f} | gás ${gas:.2f}/transação")
        print(f"entrada esperada: {pct:.0%} de ${args.banca * (1 - reserva):,.2f} = "
              f"${args.banca * (1 - reserva) * pct:,.2f}\n")

        print("1) Compra normal (2 baleias)")
        t1, tok1 = comprar(session, "NORM", 1.0)
        _linha(session, "depois da compra")

        print("\n2) Sinal convicto (3 baleias) - dobra e pode usar a reserva")
        t2, tok2 = comprar(session, "CONV", 1.0, n_baleias=3)
        _linha(session, "depois da compra convicta")

        print("\n3) Comprando ate o caixa acabar")
        for i in range(12):
            trade, _ = comprar(session, f"SEQ{i}", 1.0)
            if trade is None:
                break
        _linha(session, "caixa no fim da sequência")

        print("\n4) Venda no LUCRO (+80%) - a banca cresce")
        if t1:
            vender(session, tok1, 1.8, "take-profit")
            _linha(session, "depois da venda com lucro")

        print("\n5) Venda no PREJUIZO (-60%)")
        if t2:
            vender(session, tok2, 0.4, "trailing stop")
            _linha(session, "depois da venda com prejuízo")

        print("\n6) Agora que entrou caixa, consegue comprar de novo?")
        comprar(session, "RETRY", 1.0)
        _linha(session, "final")

        print("\n7) Quanto o gás pesa numa entrada deste tamanho")
        entrada = args.banca * (1 - reserva) * pct
        if entrada > 0:
            print(f"    ida e volta = ${gas * 2:.2f} em ${entrada:,.2f} = "
                  f"{gas * 2 / entrada:.1%} do trade, só de rede")
            print(f"    + taxa de DEX {config.SIMULATED_FEE_PCT:.1%} em cada perna = "
                  f"{(gas * 2 / entrada) + 2 * config.SIMULATED_FEE_PCT:.1%} de atrito total")
        print("")
        print("8) Categoria de LANCAMENTO (ADR 032): segura ate +3000%, depois devolve metade do excedente")
        patamar = settings.get(session, "lancamento_patamar_pct")
        devolve = settings.get(session, "lancamento_devolucao_pct")
        stake_l = settings.get(session, "lancamento_stake_usd")
        print(f"   stake fixo ${stake_l:,.2f} | patamar +{patamar:.0%} | devolve {devolve:.0%} do excedente | "
              f"stop-loss {settings.get(session, 'lancamento_stop_loss_pct'):.0%} | "
              f"time-stop {settings.get(session, 'lancamento_time_stop_horas'):g}h")

        print("")
        print("   8a) O bicho raro: sobe a 51x e volta a 41x")
        t8a, tok8a = comprar_lancamento(session, "FLYB", 0.000001)
        if t8a:
            caminhar(session, tok8a, [0.000002, 0.00002, 0.000051, 0.000045, 0.000041])

        print("")
        print("   8b) O caso de 999 em 1000: sobe um pouco e morre")
        t8b, tok8b = comprar_lancamento(session, "MORTO", 0.000001)
        if t8b:
            caminhar(session, tok8b, [0.0000012, 0.0000008, 0.0000002, 0.00000005])
        _linha(session, "depois dos dois lancamentos")

    finally:
        session.close()
        print(f"\n(banco temporário: {_TMP})")


if __name__ == "__main__":
    main()
