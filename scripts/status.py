"""Onde o projeto está, num relance - o que o start.bat mostra ao subir.

Serve para retomar depois de dias (ou de uma queda de luz) sem precisar
reconstruir o contexto: banca, posições, quanto já foi coletado para viabilizar
as categorias novas, e o que fazer a seguir.

Uso:
    python -m scripts.status
"""

import os
import sys
from datetime import timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend import coerencia, lancamento, settings, simulation  # noqa: E402
from backend.db import get_session, init_db  # noqa: E402
from backend.models import (  # noqa: E402
    LaunchObservation,
    Position,
    Token,
    Trade,
    WalletAction,
    utcnow,
)

# quantas observações com resultado bastam para os padrões começarem a valer
AMOSTRA_ALVO = 60


def main() -> None:
    init_db()
    session = get_session()
    try:
        v = settings.todos(session)
        banca = simulation.get_fictitious_wallet(session)
        abertas = session.query(Position).filter(Position.closed_at.is_(None)).all()
        custo = sum(p.quantity * p.avg_entry_price_usd for p in abertas)
        fechados = session.query(Trade).filter_by(side="sell").all()
        pnl = sum(t.pnl_usd or 0.0 for t in fechados)

        print("=" * 62)
        print(" MemeAlpha - estado atual")
        print("=" * 62)
        print(f" Banca      ${banca.cash_usd:,.2f} livre + ${custo:,.2f} em {len(abertas)} posições")
        print(f" Resultado  ${pnl:+,.2f} em {len(fechados)} trades fechados")
        print(
            f" Compra     {v['min_baleias']} baleias do top {v['top_n_baleias']} em "
            f"{v['janela_sinal_horas']:g}h (>= ${v['compra_minima_baleia_usd']:,.0f})"
        )
        saidas = []
        if v["vender_apos_n_vendas"]:
            saidas.append(f"{v['vender_apos_n_vendas']} baleia(s) vendendo")
        if v["trailing_stop_pct"]:
            saidas.append(f"trailing {v['trailing_stop_pct']:.0%} após {v['trailing_carencia_horas']:g}h")
        if v["take_profit_pct"]:
            saidas.append(f"take-profit +{v['take_profit_pct']:.0%}")
        if v["stop_loss_pct"]:
            saidas.append(f"stop {v['stop_loss_pct']:.0%}")
        if v["time_stop_horas"]:
            saidas.append(f"time-stop {v['time_stop_horas']:g}h")
        print(f" Venda      {' | '.join(saidas) or 'NADA FECHA POSIÇÃO'}")

        # --- categoria de lancamento (ADR 032) ---
        pos_lanc = lancamento.posicoes_abertas(session)
        if v["lancamento_comprar"]:
            candidatos = len(lancamento.candidatos(session))
            print(
                f" Lançamento LIGADO: stake ${v['lancamento_stake_usd']:,.2f}, "
                f"até {v['lancamento_idade_maxima_min']:g}min de vida, fonte "
                f"{v['lancamento_fonte']}{' / redes ' + v['lancamento_redes'] if v['lancamento_redes'] else ''}"
            )
            saida_l = []
            if v["lancamento_stop_loss_pct"]:
                saida_l.append(f"stop {v['lancamento_stop_loss_pct']:.0%}")
            if v["lancamento_time_stop_horas"]:
                saida_l.append(f"time-stop {v['lancamento_time_stop_horas']:g}h")
            saida_l.append(
                f"patamar +{v['lancamento_patamar_pct']:.0%} devolvendo "
                f"{v['lancamento_devolucao_pct']:.0%} do excedente"
            )
            print(f"            {pos_lanc} posições | {candidatos} candidatos agora | {' | '.join(saida_l)}")
        else:
            print(f" Lançamento desligado (só observa). Posições da categoria: {pos_lanc}")

        # --- coleta para viabilizar as categorias novas ---
        observacoes = session.query(LaunchObservation).all()
        com_resultado = [
            o for o in observacoes
            if o.preco_inicial_usd and o.preco_pico_usd and o.preco_inicial_usd > 0
        ]
        acompanhando = sum(1 for o in observacoes if not o.encerrada)
        print("\n Coleta para as categorias novas")
        print(f"   lançamentos observados       {len(observacoes)} ({acompanhando} em acompanhamento)")
        print(f"   já com resultado medível     {len(com_resultado)} de {AMOSTRA_ALVO} desejados")
        if observacoes:
            redes = {}
            for o in observacoes:
                token = session.query(Token).filter_by(id=o.token_id).one()
                redes[f"{token.chain}/{o.launchpad or '?'}"] = redes.get(f"{token.chain}/{o.launchpad or '?'}", 0) + 1
            principais = sorted(redes.items(), key=lambda kv: -kv[1])[:4]
            print("   fontes                       " + ", ".join(f"{k} ({n})" for k, n in principais))

        # dado bruto que alimenta tudo
        desde = utcnow() - timedelta(hours=24)
        acoes_24h = session.query(WalletAction).filter(WalletAction.ts_observed >= desde).count()
        print(f"   ações de baleia (24h)        {acoes_24h}")

        # retrato precoce: o único que pode virar critério de COMPRA
        com_sinais = [o for o in observacoes if o.sinais_iniciais]
        uteis = [o for o in com_sinais if o.sinais_iniciais.get("n_velas")]
        print(f"   retrato dos primeiros {v['observacao_sinais_minutos']:g}min     "
              f"{len(uteis)} com velas de {len(com_sinais)} tentados")
        if com_sinais and not uteis:
            print("     (nenhum com vela ainda - pode ser atraso da Mobula no minuto zero)")

        # --- o que fazer agora ---
        print("\n Próximo passo")
        if len(com_resultado) < AMOSTRA_ALVO:
            faltam = AMOSTRA_ALVO - len(com_resultado)
            print(f"   deixar coletando: faltam ~{faltam} lançamentos com resultado.")
            print("   o runner faz isso sozinho enquanto estiver rodando.")
        else:
            print("   amostra suficiente! rodar:  python -m scripts.padroes_lancamentos")

        avisos = [a for a in coerencia.verificar(session) if a["nivel"] != "nota"]
        if avisos:
            print("\n Configuração pedindo atenção")
            for a in avisos:
                print(f"   [{a['nivel']}] {a['titulo']}")
        print("=" * 62)
    finally:
        session.close()


if __name__ == "__main__":
    main()
