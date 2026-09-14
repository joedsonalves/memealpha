"""O que os lançamentos que subiram tinham em comum no nascimento?

Lê as observações coletadas pelo modo observação (`backend/launchpad.py`) e
compara o retrato do minuto zero — bundlers, insiders, liquidez, taxa,
holders — entre os que subiram e os que morreram.

É o que transforma "qual o critério de compra de token novo?" de chute em
número. Rodar depois de alguns dias de coleta:

    python -m scripts.padroes_lancamentos
    python -m scripts.padroes_lancamentos --subiu 3   # "subir" = fazer 3x
"""

import argparse
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.db import get_session, init_db  # noqa: E402
from backend.models import LaunchObservation, Token, utcnow  # noqa: E402

# Preferir SEMPRE o segundo retrato: no nascimento as metricas nao existem
# (3 holders, top10 de 100%, bundlers zerado em 89% dos casos medidos).
METRICAS_MADURAS = [
    ("bundlers_pct", "bundlers %"),
    ("insiders_pct", "insiders %"),
    ("snipers_count", "snipers"),
    ("dev_pct", "dev %"),
    ("top10_pct", "top 10 %"),
    ("holders", "holders"),
    ("liquidez_usd", "liquidez $"),
    ("compradores_15min", "compradores 15min"),
    ("compradores_1h", "compradores 1h"),
    ("volume_1h_usd", "volume 1h $"),
    ("taxa_efetiva_pct", "taxa efetiva %"),
]

METRICAS = [
    ("bundlers_pct", "bundlers %"),
    ("insiders_pct", "insiders %"),
    ("snipers_count", "snipers"),
    ("dev_pct", "dev %"),
    ("top10_pct", "top 10 %"),
    ("liquidez_inicial_usd", "liquidez inicial $"),
    ("taxa_efetiva_pct", "taxa efetiva %"),
    ("holders_inicial", "holders"),
    ("security_score", "security score"),
    ("idade_na_descoberta_h", "idade ao descobrir (h)"),
]


def _mediana(valores):
    limpos = [v for v in valores if v is not None]
    return statistics.median(limpos) if limpos else None


def _fmt(v):
    if v is None:
        return "-"
    return f"{v:,.2f}" if abs(v) < 10000 else f"{v:,.0f}"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--subiu", type=float, default=2.0, help="múltiplo que conta como 'subiu' (default 2 = dobrou)")
    parser.add_argument("--min-horas", type=float, default=2.0,
                        help="idade mínima da observação para entrar na comparação (default 2h)")
    args = parser.parse_args()

    init_db()
    session = get_session()
    try:
        observacoes = (
            session.query(LaunchObservation, Token)
            .join(Token, Token.id == LaunchObservation.token_id)
            .all()
        )
        if not observacoes:
            print("Nenhuma observação ainda. O modo observação registra a cada ciclo do runner.")
            return

        print(f"=== {len(observacoes)} lançamentos observados ===\n")

        por_fonte = {}
        for obs, token in observacoes:
            chave = f"{token.chain} / {obs.launchpad or '?'}"
            por_fonte.setdefault(chave, []).append(obs)
        for chave, lista in sorted(por_fonte.items(), key=lambda kv: -len(kv[1])):
            idades = [o.idade_na_descoberta_h for o in lista if o.idade_na_descoberta_h is not None]
            mais_novo = f"{min(idades) * 60:.0f}min" if idades else "?"
            print(f"  {chave:<28} {len(lista):>4}   mais novo capturado: {mais_novo}")

        # so entram na analise as que tem preco inicial e pico
        uteis = [
            (o, t)
            for o, t in observacoes
            if o.preco_inicial_usd and o.preco_pico_usd and o.preco_inicial_usd > 0
        ]
        if not uteis:
            print("\nSem preço suficiente para medir resultado ainda.")
            return

        for obs, _ in uteis:
            # pico_mult vem dos candles (caminho inteiro); so cai na amostragem
            # esparsa quando a observacao ainda nao maturou.
            obs._mult = obs.pico_mult or (obs.preco_pico_usd / obs.preco_inicial_usd)
            obs._agora = (obs.preco_ultimo_usd or 0) / obs.preco_inicial_usd

        mults = sorted(o._mult for o, _ in uteis)
        print(f"\n=== Resultado desde a descoberta (n={len(mults)}) ===")
        print(f"  pico mediano:  {statistics.median(mults):.2f}x")
        print(f"  p75 / máximo:  {mults[3 * len(mults) // 4]:.2f}x / {mults[-1]:.2f}x")
        agora = sorted(o._agora for o, _ in uteis)
        print(f"  onde estão hoje (mediana): {statistics.median(agora):.2f}x")

        print("\n  taxa-base: quantos atingiram cada múltiplo")
        for alvo in (1.5, 2, 3, 5, 10):
            n = sum(1 for m in mults if m >= alvo)
            print(f"    {alvo:>4.1f}x: {n:>4} de {len(mults)} ({n / len(mults) * 100:>4.1f}%)")

        # A comparacao que mais importa: mangueira bruta contra lista curada,
        # controlando a rede - senao o efeito da curadoria se confunde com o
        # efeito da chain.
        print("\n=== Fonte x resultado (a curadoria do site vale alguma coisa?) ===")
        # Observacao recem-criada esta em 1,00x porque nao deu tempo, nao porque
        # o token e ruim. Sem este corte a comparacao mente - aconteceu aqui: a
        # lista curada da Robinhood apareceu com 0% tendo 2,4 minutos de vida.
        maduras = [(o, t) for o, t in uteis
                   if (utcnow() - o.descoberto_em).total_seconds() / 3600 >= args.min_horas]
        crus = len(uteis) - len(maduras)
        if crus:
            print(f"  ({crus} observações com menos de {args.min_horas:g}h ficaram de fora - "
                  f"ainda não deu tempo de se mover)")

        por_fonte_rede = {}
        for o, t in maduras:
            por_fonte_rede.setdefault((o.fonte or "?", t.chain), []).append(o._mult)
        print(f"  {'fonte':<9} {'rede':<11} {'n':>5} {'mediana':>9} {'>=1.5x':>9} {'>=2x':>8} {'max':>8}")
        print("  " + "-" * 62)
        for (fonte, chain), ms in sorted(por_fonte_rede.items(), key=lambda kv: -len(kv[1])):
            ms = sorted(ms)
            a15 = sum(1 for m in ms if m >= 1.5)
            a20 = sum(1 for m in ms if m >= 2)
            print(
                f"  {fonte:<9} {chain:<11} {len(ms):>5} {statistics.median(ms):>8.2f}x "
                f"{a15 / len(ms) * 100:>8.1f}% {a20 / len(ms) * 100:>7.1f}% {ms[-1]:>7.2f}x"
            )
        mesma_rede = {k: v for k, v in por_fonte_rede.items() if k[1] == "robinhood"}
        if len(mesma_rede) >= 2 and all(len(v) >= 5 for v in mesma_rede.values()):
            print("  (as linhas de robinhood isolam o efeito da curadoria: mesma rede, fontes diferentes)")
        else:
            print("  (ainda sem as duas fontes na mesma rede com amostra suficiente para isolar a curadoria)")

        subiram = [o for o, _ in uteis if o._mult >= args.subiu]
        morreram = [o for o, _ in uteis if o._mult < args.subiu]
        print(f"\n=== O que diferencia quem fez {args.subiu:g}x (n={len(subiram)}) de quem não fez (n={len(morreram)}) ===")
        if not subiram or not morreram:
            print("  amostra insuficiente em um dos grupos - deixe coletar mais tempo.")
            return

        com_retrato = [o for o in subiram + morreram if o.metricas_maduras]
        usar_maduras = len(com_retrato) >= 0.5 * len(subiram + morreram)
        fonte = "aos 30min (retrato maduro)" if usar_maduras else "no nascimento (ainda vazio!)"
        print(f"  {'métrica ' + fonte:<26} {'subiu':>12} {'não subiu':>12}   diferença")
        print("  " + "-" * 68)

        def valor(o, campo):
            if usar_maduras and o.metricas_maduras:
                return (o.metricas_maduras or {}).get(campo)
            return getattr(o, campo, None)

        lista = METRICAS_MADURAS if usar_maduras else METRICAS
        for campo, rotulo in lista:
            a = _mediana([valor(o, campo) for o in subiram])
            b = _mediana([valor(o, campo) for o in morreram])
            if a is None or b is None:
                continue
            if b != 0:
                razao = a / b
                marca = "  <-- olhar" if (razao >= 1.5 or razao <= 0.67) else ""
                dif = f"{razao:.2f}x{marca}"
            else:
                dif = "-"
            print(f"  {rotulo:<26} {_fmt(a):>12} {_fmt(b):>12}   {dif}")

        print("\n  (mediana de cada grupo. 'olhar' marca onde os dois grupos diferem 50%+,")
        print("   que é candidato a virar critério de compra - depois de confirmar com mais amostra.)")
    finally:
        session.close()


if __name__ == "__main__":
    main()
