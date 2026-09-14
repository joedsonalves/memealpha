"""Auditoria de coerência da configuração, em linha de comando.

Mesma checagem que o dashboard mostra (backend/coerencia.py). Útil antes de
ligar o bot depois de mexer em vários parâmetros.

Uso:
    python -m scripts.auditar_config
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend import coerencia, settings, simulation  # noqa: E402
from backend.db import get_session, init_db  # noqa: E402

MARCA = {"erro": "[ERRO]   ", "atencao": "[ATENCAO]", "nota": "[nota]   "}


def main() -> None:
    init_db()
    session = get_session()
    try:
        valores = settings.todos(session)
        banca = simulation.get_fictitious_wallet(session)
        reserva = valores["banca_inicial_usd"] * valores["reserva_caixa_pct"]
        utilizavel = max(0.0, banca.cash_usd - reserva)

        print(f"Caixa ${banca.cash_usd:,.2f} | reserva ${reserva:,.2f} | utilizável ${utilizavel:,.2f}")
        print(
            f"Compra: {valores['min_baleias']} baleias do top {valores['top_n_baleias']} "
            f"em {valores['janela_sinal_horas']:g}h, acima de ${valores['compra_minima_baleia_usd']:,.0f}"
        )
        print(
            f"Entrada: {valores['stake_pct_banca']:.0%} = ${utilizavel * valores['stake_pct_banca']:,.2f} "
            f"(mín ${valores['stake_minimo_usd']:,.2f}, gás ${valores['gas_usd_por_transacao']:.2f})\n"
        )

        avisos = coerencia.verificar(session)
        if not avisos:
            print("Nada destoando - a combinação de valores está coerente.")
            return
        for a in avisos:
            print(f"{MARCA[a['nivel']]} {a['titulo']}")
            print(f"           {a['detalhe']}\n")

        erros = sum(1 for a in avisos if a["nivel"] == "erro")
        raise SystemExit(1 if erros else 0)
    finally:
        session.close()


if __name__ == "__main__":
    main()
