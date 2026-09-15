"""Quanto sobe, e em quanto tempo - para calibrar o take-profit com medida.

O take-profit esta em +3000% por chute. Este estudo diz se esse numero faz
sentido, e mede a subida sob **dois enquadramentos diferentes**, porque medir
errado aqui produz um alvo fantasioso:

1. **Desde o lancamento** (contexto, nao acionavel). Num launchpad de bonding
   curve o preco em t=0 e quase zero: o FLYBRAIN foi de $0,0000126 para $0,261,
   ou seja 20.690x. Nenhum bot compra em t=0, entao esse numero nao serve para
   decidir onde vender - so descreve o formato do mercado.

2. **Desde a entrada tipica do bot** (o numero que importa). O MemeAlpha compra
   quando ja viu N baleias comprando, que e sempre DEPOIS, com o preco ja
   subido. Este estudo usa como marco a **primeira compra de baleia que o bot
   observou** naquele token, com o mesmo filtro de valor minimo do sinal real,
   e mede quanto o preco ainda subiu a partir dali.

Pavio tambem nao e preco alcancavel: num pool fino um trade solitario imprime
um preco que dura segundos. Por isso o pico e medido por **fechamento** de
candle, nao pelo topo do pavio.

Uso:
    python -m scripts.estudo_ath
    python -m scripts.estudo_ath --periodo 5m --chain robinhood
"""

import argparse
import os
import statistics
import sys
from datetime import timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend import mobula, settings  # noqa: E402
from backend.db import get_session, init_db  # noqa: E402
from backend.models import Token, Wallet, WalletAction  # noqa: E402


def _ms(dt) -> int:
    return int(dt.replace(tzinfo=timezone.utc).timestamp() * 1000)


def _fmt_horas(h: float) -> str:
    if h < 1:
        return f"{h * 60:.0f}min"
    if h < 48:
        return f"{h:.1f}h"
    return f"{h / 24:.1f}d"


def primeira_compra_de_baleia(session, token: Token, valor_minimo: float, top_n: int):
    """Quando o bot VIU a primeira compra de baleia que contaria como sinal.

    E a melhor aproximacao disponivel do instante de entrada: o sinal real
    exige N baleias, mas a primeira ja marca o momento em que o token entrou
    no radar com tamanho relevante.
    """
    return (
        session.query(WalletAction)
        .join(Wallet, Wallet.id == WalletAction.wallet_id)
        .filter(WalletAction.token_id == token.id)
        .filter(WalletAction.action == "buy")
        .filter(WalletAction.size_usd_estimate >= valor_minimo)
        .filter(Wallet.leaderboard_rank.isnot(None), Wallet.leaderboard_rank <= top_n)
        .order_by(WalletAction.ts_observed)
        .first()
    )


def estudar(session, token: Token, periodo: str, quantidade: int, valor_minimo: float, top_n: int):
    resumo = mobula.resumo_do_token(token.chain, token.contract_address)
    if not resumo or not resumo.get("criado_em"):
        return None

    candles = mobula.ohlcv(token.chain, token.contract_address, period=periodo, quantidade=quantidade)
    if len(candles) < 3:
        return None

    saida = {
        "symbol": token.symbol or token.contract_address[:10],
        "launchpad": resumo.get("launchpad"),
        "ath_usd": resumo.get("ath_usd"),
        "atl_usd": resumo.get("atl_usd"),
        "mult_lancamento": None,
        "entrada_preco": None,
        "mult_desde_entrada": None,
        "horas_ate_pico": None,
        "mult_agora": None,
    }

    # 1) desde o lancamento, usando o ATL (que num launchpad e o preco inicial)
    if resumo.get("atl_usd") and resumo.get("ath_usd"):
        saida["mult_lancamento"] = resumo["ath_usd"] / resumo["atl_usd"]

    # 2) desde a entrada tipica do bot
    acao = primeira_compra_de_baleia(session, token, valor_minimo, top_n)
    if acao is None:
        return saida

    entrada_ms = _ms(acao.ts_observed)
    depois = [c for c in candles if c["time"] >= entrada_ms and c.get("close")]
    anteriores = [c for c in candles if c["time"] <= entrada_ms and c.get("close")]
    if not depois or not anteriores:
        return saida

    preco_entrada = anteriores[-1]["close"]
    if not preco_entrada or preco_entrada <= 0:
        return saida

    pico = max(depois, key=lambda c: c["close"])
    saida["entrada_preco"] = preco_entrada
    saida["mult_desde_entrada"] = pico["close"] / preco_entrada
    saida["horas_ate_pico"] = (pico["time"] - entrada_ms) / 3_600_000
    saida["mult_agora"] = depois[-1]["close"] / preco_entrada
    return saida


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--periodo", default="5m")
    parser.add_argument("--quantidade", type=int, default=1000)
    parser.add_argument("--chain", default="robinhood")
    args = parser.parse_args()

    if not mobula.chave():
        print("Chave da Mobula nao configurada.")
        raise SystemExit(1)

    init_db()
    session = get_session()
    try:
        valor_minimo = settings.get(session, "compra_minima_baleia_usd")
        top_n = settings.get(session, "top_n_baleias")
        tokens = session.query(Token).filter(Token.chain == args.chain).order_by(Token.first_seen_at).all()

        print(f"{len(tokens)} tokens da chain '{args.chain}', candles de {args.periodo}")
        print(f"Entrada = 1a compra de baleia do top {top_n} acima de ${valor_minimo:,.0f} vista pelo bot\n")
        print(f"{'token':<14} {'launchpad':<12} {'x do lancam.':>13} {'x da entrada':>13} {'ate o pico':>11} {'x agora':>8}")
        print("-" * 78)

        resultados = []
        for token in tokens:
            # Cota estourada PARA o estudo. Continuar imprimiria "sem dado"
            # para token que tem dado, e um estudo assim mente com cara de
            # resultado - foi o que aconteceu em 15/09 numa medicao de
            # lancamento, com 138 de 200 tokens falsamente vazios.
            try:
                r = estudar(session, token, args.periodo, args.quantidade, valor_minimo, top_n)
            except mobula.LimiteDeTaxa as exc:
                print(f"\nPAREI: {exc}")
                print("A cota por minuto acabou. Espere alguns minutos e rode de novo -")
                print("o que ja saiu acima vale; o que falta NAO e 'sem dado'.")
                break
            if r is None:
                print(f"{(token.symbol or '?'):<14} {'-':<12} {'sem dado':>13}")
                continue
            resultados.append(r)
            col_lanc = f"{r['mult_lancamento']:,.0f}x" if r["mult_lancamento"] else "-"
            col_entrada = f"{r['mult_desde_entrada']:.1f}x" if r["mult_desde_entrada"] else "-"
            col_tempo = _fmt_horas(r["horas_ate_pico"]) if r["horas_ate_pico"] is not None else "-"
            col_agora = f"{r['mult_agora']:.2f}x" if r["mult_agora"] else "-"
            print(
                f"{r['symbol']:<14} {(r['launchpad'] or '-')[:12]:<12} "
                f"{col_lanc:>13} {col_entrada:>13} {col_tempo:>11} {col_agora:>8}"
            )
    finally:
        session.close()

    uteis = [r for r in resultados if r["mult_desde_entrada"]]
    if not uteis:
        print("\nNenhum token com entrada de baleia identificada - nada a concluir.")
        return

    mults = sorted(r["mult_desde_entrada"] for r in uteis)
    horas = sorted(r["horas_ate_pico"] for r in uteis)
    agora = sorted(r["mult_agora"] for r in uteis if r["mult_agora"])

    print(f"\n=== A PARTIR DA ENTRADA DO BOT (n={len(mults)}) - e este o numero que calibra o take-profit ===")
    print(f"  mediana:   {statistics.median(mults):>7.2f}x   ({(statistics.median(mults) - 1) * 100:+.0f}%)")
    print(f"  p25 / p75: {mults[len(mults)//4]:>7.2f}x / {mults[3*len(mults)//4]:.2f}x")
    print(f"  maximo:    {mults[-1]:>7.2f}x")
    print(f"  tempo ate o pico (mediana): {_fmt_horas(statistics.median(horas))}")
    if agora:
        print(f"  onde esta hoje (mediana):   {statistics.median(agora):.2f}x da entrada")

    print("\n  quantos tokens chegariam a cada alvo de take-profit, a partir da entrada:")
    for alvo_pct in (50, 100, 200, 500, 1000, 3000):
        alvo = 1 + alvo_pct / 100
        n = sum(1 for m in mults if m >= alvo)
        print(f"    +{alvo_pct:>5}%  ({alvo:>5.1f}x): {n:>3} de {len(mults)} ({n / len(mults) * 100:>3.0f}%)")

    lanc = sorted(r["mult_lancamento"] for r in resultados if r["mult_lancamento"])
    if lanc:
        print(f"\n=== desde o lancamento, para contexto (n={len(lanc)}) ===")
        print(f"  mediana: {statistics.median(lanc):,.0f}x - numero que NENHUM bot captura,")
        print("  porque exige comprar no primeiro segundo da bonding curve.")


if __name__ == "__main__":
    main()
