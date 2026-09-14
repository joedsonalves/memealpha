"""Preenche `Token.launched_at` / `launch_factory` lendo a criacao on-chain.

Data de nascimento de verdade, do bloco - nao "quando o bot viu o token pela
primeira vez", que e o que `first_seen_at` guarda e que nao serve para medir
nada desde o lancamento.

Roda uma vez por token e grava; tokens ja preenchidos sao pulados, entao pode
rodar de novo sem custo. Só cobre chains com explorer Blockscout configurado
(hoje: robinhood).

Uso:
    python -m scripts.preencher_nascimento_tokens
    python -m scripts.preencher_nascimento_tokens --refazer   # reprocessa tudo
"""

import argparse
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend import blockscout, fomo_client  # noqa: E402
from backend.db import get_session, init_db  # noqa: E402
from backend.models import Token  # noqa: E402


def _parse_ts(texto: str | None) -> datetime | None:
    if not texto:
        return None
    try:
        # o explorer devolve ISO com Z; o banco guarda naive UTC (ver models)
        return datetime.fromisoformat(texto.replace("Z", "+00:00")).replace(tzinfo=None)
    except ValueError:
        return None


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--refazer", action="store_true", help="reprocessa tokens que ja tem data")
    parser.add_argument("--chain", default="robinhood")
    args = parser.parse_args()

    init_db()
    session = get_session()
    try:
        consulta = session.query(Token).filter(Token.chain == args.chain)
        if not args.refazer:
            consulta = consulta.filter(Token.launched_at.is_(None))
        tokens = consulta.order_by(Token.first_seen_at).all()
        print(f"Tokens a preencher: {len(tokens)}\n")
        if not tokens:
            return

        preenchidos, falharam = 0, []
        with fomo_client.browser_context() as ctx:
            explorer = blockscout.Explorer(ctx)
            try:
                for token in tokens:
                    origem = explorer.origem_do_contrato(token.contract_address)
                    nascimento = _parse_ts(origem.get("criado_em"))
                    if origem.get("erro") or nascimento is None:
                        falharam.append(token.symbol or token.contract_address[:10])
                        print(f"  {(token.symbol or '?'):<14} nao lido ({origem.get('erro') or 'sem timestamp'})")
                        continue

                    token.launched_at = nascimento
                    token.launch_factory = origem.get("fabrica")
                    token.launch_factory_name = origem.get("fabrica_nome")
                    session.commit()
                    preenchidos += 1
                    print(
                        f"  {(token.symbol or '?'):<14} nasceu {nascimento:%d/%m %H:%M} UTC "
                        f"via {origem.get('fabrica_nome') or origem.get('fabrica') or 'deploy direto'}"
                    )
            finally:
                explorer.close()

        print(f"\nPreenchidos: {preenchidos} | nao lidos: {len(falharam)}")
        if falharam:
            print("Nao lidos (o explorer recusou, NAO quer dizer que nao existem):")
            print("  " + ", ".join(str(s) for s in falharam))
            print("Rode de novo pra tentar so esses - os ja preenchidos sao pulados.")
    finally:
        session.close()


if __name__ == "__main__":
    main()
