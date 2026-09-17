"""Existe sinal de vida nos primeiros minutos de um lançamento?

Esta é a pergunta que ficou aberta quando a medição de 15/09 mostrou que o
critério que discrimina de verdade - holders aos 30 minutos - chega tarde
demais: dos 76 lançamentos que fizeram >=1,5x, o pico mediano foi aos 20
minutos e 57% já tinham topado antes dos 30. Ou o critério de entrada vem de
algo visível nos primeiros minutos, ou a categoria de lançamento não fecha.

O método: candles de 1 MINUTO desde o nascimento do contrato (não desde a
descoberta), comparando quem subiu com quem morreu. Cada token custa UMA
chamada à Mobula, que devolve o caminho inteiro.

O que se mede em cada janela (1, 3, 5, 10 e 15 minutos):
  - volume acumulado em dólar
  - quantos minutos tiveram negociação nenhuma
  - múltiplo do preço em relação à primeira vela

Uso:
    python -m scripts.estudo_primeiros_minutos
    python -m scripts.estudo_primeiros_minutos --quantos 40 --alvo 2.0
    python -m scripts.estudo_primeiros_minutos --token 0x4eb9...  # um só, detalhado
"""

import argparse
import os
import statistics
import sys
import time
from datetime import timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend import mobula  # noqa: E402
from backend.db import get_session  # noqa: E402
from backend.models import LaunchObservation, Token  # noqa: E402

JANELAS = (1, 3, 5, 10, 15)


def nascimento_ms(token: Token) -> int | None:
    if token.launched_at is None:
        return None
    return int(token.launched_at.replace(tzinfo=timezone.utc).timestamp() * 1000)


def caminho_inicial(token: Token, minutos: int = 20) -> list[dict] | None:
    """Candles de 1 minuto a partir do NASCIMENTO do contrato."""
    desde = nascimento_ms(token)
    if desde is None:
        return None
    velas = mobula.ohlcv(
        token.chain, token.contract_address, period="1m", desde_ms=desde, quantidade=minutos + 5
    )
    return velas or None


def medir(velas: list[dict], inicio_ms: int | None = None) -> dict:
    """Janelas recortadas pelo CARIMBO DE TEMPO, nunca pela posição na lista.

    A Mobula devolve só os minutos que tiveram negociação - não uma vela por
    minuto. Fatiar `velas[:5]` chamaria de "5 primeiros minutos" um pedaço que
    pode cobrir meia hora, e faria "minutos mudos" dar sempre zero.
    """
    # vela da Mobula e balde alinhado ao minuto - ancora no balde do
    # nascimento, senao a vela do proprio nascimento cai no indice -1
    referencia = inicio_ms if inicio_ms is not None else velas[0].get("time")
    base_ms = (referencia // 60_000) * 60_000 if referencia is not None else None
    base = velas[0].get("close") or velas[0].get("open")
    saida = {}
    for janela in JANELAS:
        limite = base_ms + janela * 60_000 if base_ms is not None else None
        pedaco = [v for v in velas if limite and v.get("time") is not None and v["time"] < limite]
        fechamentos = [v.get("close") for v in pedaco if v.get("close")]
        negociados = {
            i for i in ({int((v["time"] - base_ms) // 60_000) for v in pedaco if (v.get("volume") or 0) > 0})
            if 0 <= i < janela
        }
        saida[f"vol_{janela}"] = sum((v.get("volume") or 0.0) for v in pedaco)
        saida[f"mudos_{janela}"] = max(0, janela - len(negociados))
        saida[f"mult_{janela}"] = (max(fechamentos) / base) if (fechamentos and base) else 1.0
    return saida


def _mediana(valores: list[float]) -> float:
    return statistics.median(valores) if valores else 0.0


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--quantos", type=int, default=25, help="tokens por grupo")
    parser.add_argument("--alvo", type=float, default=2.0, help="múltiplo que define 'subiu'")
    parser.add_argument("--morto-ate", type=float, default=1.1, help="pico até isto conta como 'morreu'")
    parser.add_argument("--token", type=str, default=None, help="um contrato só, minuto a minuto")
    parser.add_argument("--pausa", type=float, default=0.0,
                        help="segundos entre tokens - o runner também consome a cota da Mobula")
    args = parser.parse_args()

    session = get_session()
    try:
        if args.token:
            token = (
                session.query(Token)
                .filter(Token.contract_address == args.token.lower())
                .one_or_none()
            )
            if token is None:
                print("token não está no banco.")
                return
            velas = caminho_inicial(token, minutos=40)
            if not velas:
                print("sem candles (ou sem nascimento conhecido).")
                return
            base = velas[0].get("close") or velas[0].get("open")
            print(f"{token.symbol or token.contract_address[:12]} ({token.chain}) nasceu {token.launched_at}")
            print(f"{'min':>4} {'preço':>16} {'x da 1ª vela':>13} {'volume $':>12}")
            for i, v in enumerate(velas[:40]):
                fechamento = v.get("close") or 0.0
                print(f"{i:>4} {fechamento:>16.10f} {(fechamento / base if base else 0):>13.2f} {(v.get('volume') or 0):>12,.0f}")
            return

        # Só observações descobertas NOVAS: "pico desde a descoberta" só serve
        # como rótulo de vencedor se a descoberta foi perto do nascimento.
        base_query = (
            session.query(LaunchObservation)
            .filter(
                LaunchObservation.pico_mult.isnot(None),
                LaunchObservation.idade_na_descoberta_h <= 1.0,
            )
        )
        subiram = base_query.filter(LaunchObservation.pico_mult >= args.alvo).all()
        morreram = (
            base_query.filter(LaunchObservation.pico_mult <= args.morto_ate)
            .order_by(LaunchObservation.descoberto_em.desc())
            .limit(args.quantos)
            .all()
        )
        subiram = subiram[: args.quantos]

        print(f"Grupos: {len(subiram)} que fizeram >={args.alvo:g}x, {len(morreram)} que ficaram até {args.morto_ate:g}x")
        print("Uma chamada de candles por token; a cota da Mobula PARA o estudo em vez de mentir.\n")

        resultados = {"subiu": [], "morreu": []}
        estourou = False
        for rotulo, grupo in (("subiu", subiram), ("morreu", morreram)):
            if estourou:
                break
            for obs in grupo:
                token = session.get(Token, obs.token_id)
                if token is None:
                    continue
                try:
                    velas = caminho_inicial(token)
                except mobula.LimiteDeTaxa as exc:
                    # para o estudo INTEIRO, não só este grupo: seguir para o
                    # outro deixaria os dois lados com amostras de tamanhos
                    # diferentes por motivo nenhum, e a comparação mentiria.
                    print(f"PAREI: {exc}")
                    print("O que já saiu vale; o que falta NÃO é 'sem dado'. Espere e rode de novo.")
                    estourou = True
                    break
                if args.pausa:
                    time.sleep(args.pausa)
                if not velas:
                    continue
                m = medir(velas, nascimento_ms(token))
                m["symbol"] = token.symbol or token.contract_address[:10]
                m["pico_mult"] = obs.pico_mult
                resultados[rotulo].append(m)
                print(f"  [{rotulo:6}] {m['symbol']:<12} vol5min ${m['vol_5']:>10,.0f}  "
                      f"mudos5 {m['mudos_5']}  x5 {m['mult_5']:.2f}  (pico final {obs.pico_mult:.2f}x)")

        print("\n=== Mediana por grupo ===")
        print(f"{'janela':>8} {'volume (subiu)':>16} {'volume (morreu)':>16} {'mult (subiu)':>14} {'mult (morreu)':>14}")
        for janela in JANELAS:
            vs = _mediana([r[f"vol_{janela}"] for r in resultados["subiu"]])
            vm = _mediana([r[f"vol_{janela}"] for r in resultados["morreu"]])
            ms = _mediana([r[f"mult_{janela}"] for r in resultados["subiu"]])
            mm = _mediana([r[f"mult_{janela}"] for r in resultados["morreu"]])
            print(f"{janela:>6}min ${vs:>15,.0f} ${vm:>15,.0f} {ms:>14.2f} {mm:>14.2f}")

        # Onde um corte separaria os dois grupos sem matar os vencedores
        print("\n=== Um corte de volume nos 5 primeiros minutos separaria? ===")
        print(f"{'corte $':>10} {'vencedores que passam':>22} {'mortos que passam':>20}")
        for corte in (100, 250, 500, 1000, 2500, 5000):
            ps = sum(1 for r in resultados["subiu"] if r["vol_5"] >= corte)
            pm = sum(1 for r in resultados["morreu"] if r["vol_5"] >= corte)
            ts, tm = len(resultados["subiu"]) or 1, len(resultados["morreu"]) or 1
            print(f"{corte:>10,} {ps:>10}/{ts:<10} {pm:>10}/{tm:<9}")

        if len(resultados["subiu"]) < 8:
            print("\nAMOSTRA PEQUENA demais do lado dos vencedores para concluir qualquer coisa.")
            print("Deixe o runner coletando e rode de novo - ele registra lançamento sozinho.")
    finally:
        session.close()


if __name__ == "__main__":
    main()
