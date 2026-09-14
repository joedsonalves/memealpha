"""Motor de sinal. Uma estrategia so: seguir as baleias do topo do
leaderboard.

**Compra:** N baleias distintas do top X compraram o mesmo token dentro da
janela. Sem score ponderado, sem decay, sem classificacao por seguidores -
isso tudo saiu na virada para banca unica (ver ADR 025). Contar carteira
distinta e a regra inteira.

**Venda:** quando as baleias que originaram a posicao comecam a sair. Quem
disparou a entrada fica gravado em `Position.signal_wallet_ids`, e a saida
olha SO para essas carteiras - nao para qualquer carteira do site.

Limitacao conhecida da venda: `WalletAction` deduplica por
(carteira, simbolo, acao, valor) porque o site nao expoe o horario do swap
no texto que o Playwright le. Se a baleia vender DUAS vezes o mesmo valor
exato no mesmo token, a segunda linha nao entra - e uma venda pode passar
despercebida. Sub-contar venda e o lado errado do trade-off aqui, e esta
anotado de proposito, nao esquecido.
"""

from datetime import timedelta

from sqlalchemy.orm import Session

from . import settings
from .models import Position, Wallet, WalletAction, utcnow


def candidatos_de_compra(session: Session) -> list[dict]:
    """Tokens que atingiram o minimo de baleias do top N na janela.

    Retorna [{token_id, wallet_ids, action_ids, handles, motivo}], ordenado
    por quantas baleias concordaram (mais baleias primeiro) - com teto de
    posicoes abertas, a ordem decide quem entra.

    So conta acao ainda NAO processada. Sem isso a mesma compra da baleia
    dispararia o sinal de novo no ciclo seguinte - inclusive logo depois de
    uma venda, porque a compra dela continua dentro da janela. Seria um
    ciclo de comprar e vender o mesmo token para sempre.
    """
    top_n = settings.get(session, "top_n_baleias")
    minimo = settings.get(session, "min_baleias")
    janela_horas = settings.get(session, "janela_sinal_horas")
    compra_minima = settings.get(session, "compra_minima_baleia_usd")
    desde = utcnow() - timedelta(hours=janela_horas)

    consulta = (
        session.query(WalletAction, Wallet)
        .join(Wallet, Wallet.id == WalletAction.wallet_id)
        .filter(WalletAction.action == "buy")
        .filter(WalletAction.resolved.is_(True))
        .filter(WalletAction.processed.is_(False))
        .filter(WalletAction.token_id.isnot(None))
        .filter(WalletAction.ts_observed >= desde)
        .filter(Wallet.leaderboard_rank.isnot(None))
        .filter(Wallet.leaderboard_rank <= top_n)
    )
    if compra_minima > 0:
        # poeira de $3 nao e convicção - 20% das compras coletadas ficam
        # abaixo de $100, e varias abaixo de $10.
        consulta = consulta.filter(WalletAction.size_usd_estimate >= compra_minima)
    linhas = consulta.all()

    # dedupe por carteira: dez compras da mesma baleia no mesmo token
    # continuam sendo UMA baleia concordando.
    por_token: dict[int, dict[int, Wallet]] = {}
    acoes_por_token: dict[int, list[int]] = {}
    for acao, wallet in linhas:
        por_token.setdefault(acao.token_id, {})[wallet.id] = wallet
        acoes_por_token.setdefault(acao.token_id, []).append(acao.id)

    if settings.get(session, "exigir_baleia_ainda_dentro"):
        por_token = _somente_quem_ainda_esta_dentro(session, por_token)

    candidatos = []
    for token_id, carteiras in por_token.items():
        if len(carteiras) < minimo:
            continue
        ordenadas = sorted(carteiras.values(), key=lambda w: w.leaderboard_rank or 9999)
        handles = [w.handle for w in ordenadas]
        candidatos.append(
            {
                "token_id": token_id,
                "wallet_ids": [w.id for w in ordenadas],
                "action_ids": acoes_por_token[token_id],
                "handles": handles,
                "motivo": (
                    f"{len(carteiras)} baleias do top {top_n} compraram em {janela_horas:g}h: "
                    + ", ".join(f"@{w.handle} (#{w.leaderboard_rank})" for w in ordenadas)
                ),
            }
        )

    candidatos.sort(key=lambda c: -len(c["wallet_ids"]))
    return candidatos


def _somente_quem_ainda_esta_dentro(
    session: Session, por_token: dict[int, dict[int, Wallet]]
) -> dict[int, dict[int, Wallet]]:
    """Descarta a baleia cuja ULTIMA acao observada naquele token foi venda.

    Sem isto o bot entra atras de quem ja esta saindo - e nao em teoria:
    pego no trade #1 (token AI). A carteira @notanicecat69 comprou as 15:27,
    vendeu DUAS VEZES as 19:24, e as 19:37 o bot comprou contando a compra
    dela das 15:27 como se ela ainda estivesse dentro. Vendeu 34 min depois,
    no prejuizo, quando a venda seguinte dela apareceu.

    Olha o historico inteiro da carteira naquele token, nao so a janela do
    sinal: uma venda 10 minutos antes da janela continua significando que
    ela esta saindo.
    """
    pares = [(token_id, wallet_id) for token_id, carteiras in por_token.items() for wallet_id in carteiras]
    if not pares:
        return por_token

    token_ids = {t for t, _ in pares}
    wallet_ids = {w for _, w in pares}
    acoes = (
        session.query(WalletAction)
        .filter(WalletAction.token_id.in_(token_ids))
        .filter(WalletAction.wallet_id.in_(wallet_ids))
        .order_by(WalletAction.ts_observed)
        .all()
    )

    ultima_acao: dict[tuple[int, int], str] = {}
    for acao in acoes:
        ultima_acao[(acao.token_id, acao.wallet_id)] = acao.action

    filtrado: dict[int, dict[int, Wallet]] = {}
    for token_id, carteiras in por_token.items():
        dentro = {
            wallet_id: wallet
            for wallet_id, wallet in carteiras.items()
            if ultima_acao.get((token_id, wallet_id)) == "buy"
        }
        if dentro:
            filtrado[token_id] = dentro
    return filtrado


def baleias_que_sairam(session: Session, position: Position) -> list[str]:
    """Handles das baleias do sinal que ja venderam este token depois que a
    posicao abriu. Lista vazia = ninguem saiu ainda."""
    ids = position.signal_wallet_ids or []
    if not ids:
        return []

    linhas = (
        session.query(WalletAction, Wallet)
        .join(Wallet, Wallet.id == WalletAction.wallet_id)
        .filter(WalletAction.token_id == position.token_id)
        .filter(WalletAction.wallet_id.in_(ids))
        .filter(WalletAction.action == "sell")
        .filter(WalletAction.ts_observed >= position.opened_at)
        .all()
    )
    return sorted({wallet.handle for _, wallet in linhas})


def marcar_processadas(session: Session, action_ids: list[int]) -> None:
    """Tira estas acoes do calculo de sinal daqui pra frente. Chamado depois
    que o candidato virou decisao (comprou, ou foi descartado por um motivo
    que nao vai mudar no proximo ciclo) - nunca depois de falha de rede."""
    if not action_ids:
        return
    (
        session.query(WalletAction)
        .filter(WalletAction.id.in_(action_ids))
        .update({WalletAction.processed: True}, synchronize_session=False)
    )
    session.commit()
