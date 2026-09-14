"""Fase 0 do plano de launchpads: de onde nascem os tokens da Robinhood Chain?

A pergunta apareceu cruzando dois fatos: a Robinhood Chain e a rede com mais
compra de baleia no banco, e a pesquisa de whitelist afirmou que nao existe
launchpad de memecoin documentado nela. Alguma das duas coisas estava
incompleta.

Este script responde lendo a origem on-chain de cada token que o bot ja viu:
quem fez o deploy, por qual transacao, e se veio de uma FABRICA (launchpad) ou
de deploy direto.

Uso:
    python -m scripts.investigar_robinhood_chain
"""

import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend import blockscout, fomo_client  # noqa: E402
from backend.db import get_session, init_db  # noqa: E402
from backend.models import Token  # noqa: E402


def main() -> None:
    init_db()
    session = get_session()
    try:
        tokens = (
            session.query(Token)
            .filter(Token.chain == "robinhood")
            .order_by(Token.first_seen_at)
            .all()
        )
        print(f"Tokens da Robinhood Chain no banco: {len(tokens)}\n")

        origens = []
        with fomo_client.browser_context() as ctx:
            explorer = blockscout.Explorer(ctx)
            try:
                for token in tokens:
                    origem = explorer.origem_do_contrato(token.contract_address)
                    origem["symbol"] = token.symbol
                    origem["address"] = token.contract_address
                    origens.append(origem)
                    if origem.get("erro"):
                        rotulo = f"!! {origem['erro']}"
                    elif origem["fabrica"]:
                        rotulo = f"via {origem['fabrica_nome'] or origem['fabrica']}  [{origem['metodo'] or '-'}]"
                    elif origem["tx"]:
                        rotulo = "deploy direto (sem fabrica)"
                    else:
                        rotulo = "sem transacao de criacao no explorer"
                    print(f"  {(token.symbol or '?'):<14} {origem['nome_contrato'] or '-':<24} {rotulo}")
            finally:
                explorer.close()

        def classificar(o):
            if o.get("erro"):
                return "NAO LIDO (explorer recusou)"
            if o["fabrica"]:
                return o["fabrica_nome"] or o["fabrica"]
            if o["tx"]:
                return "deploy direto (sem fabrica)"
            return "sem transacao de criacao no explorer"

        print("\n=== Por origem ===")
        for chave, n in Counter(classificar(o) for o in origens).most_common():
            print(f"  {n:>3} tokens  {chave}")

        nao_lidos = [o["symbol"] for o in origens if o.get("erro")]
        if nao_lidos:
            print(f"\n  ATENCAO: {len(nao_lidos)} token(s) nao foram lidos. Isso NAO quer dizer que")
            print("  nao tem fabrica - quer dizer que o explorer nao respondeu:")
            print("   ", ", ".join(str(s) for s in nao_lidos))

        print("\n=== Enderecos de fabrica encontrados ===")
        for endereco, nome in sorted({(o["fabrica"], o["fabrica_nome"]) for o in origens if o["fabrica"]}):
            print(f"  {endereco}  {nome or '(sem nome)'}")

        print("\n=== Quem faz o deploy (EOA criadora) ===")
        for criador, n in Counter(o["criador"] for o in origens if o["criador"]).most_common(10):
            print(f"  {n:>3} tokens  {criador}")

        sem_origem = [o["symbol"] for o in origens if not o["tx"]]
        if sem_origem:
            print(f"\nSem dado de criacao no explorer: {', '.join(str(s) for s in sem_origem)}")
    finally:
        session.close()


if __name__ == "__main__":
    main()
