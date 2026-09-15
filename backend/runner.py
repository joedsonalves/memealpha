"""Loop principal. Uma estrategia so, uma banca so (ver ADR 025):

    leaderboard -> perfis do top N -> saidas -> sinal -> compras

Compra quando N baleias do top X compram o mesmo token na janela; vende
quando uma delas sai (ou no take-profit configurado). A pesquisa por IA
roda aqui tambem, mas e CONSULTIVA - nao abre nem fecha posicao.
Dashboard em backend/api.py + backend/static/.

Uso:
    python -m backend.runner              # um ciclo e sai
    python -m backend.runner --loop 600   # roda em loop, 600s entre ciclos
"""

import argparse
import os
import time
import traceback
from datetime import datetime, timedelta, timezone

from . import (
    alerts,
    claude_research,
    config,
    config_versioning,
    fomo_client,
    lancamento,
    launchpad,
    mobula,
    scam_gate,
    session_login,
    settings,
    signal_engine,
    simulation,
    token_filter,
    validation,
)
from .db import get_session, init_db
from .models import Position, ScamCheck, Token, TokenSnapshot, Wallet, WalletAction, utcnow

# Config version ativa do ciclo em curso - setada uma vez no topo de
# run_cycle() e lida por try_execute_buy(). Global de proposito (mesmo
# padrao de _consecutive_empty_leaderboard abaixo): o runner e sincrono, um
# ciclo de cada vez, e passar isso como parametro em toda a cadeia de
# chamadas so adicionaria ruido sem ganho real.
_current_config_version_id: int | None = None


def kill_switch_active() -> bool:
    return os.path.exists(config.KILL_SWITCH_PATH)


def _log(msg: str) -> None:
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{ts}] {msg}", flush=True)


def fetch_and_record_snapshot(session, ctx, token: Token) -> dict:
    """Le o snapshot do token E grava o dado bruto (PRD.md RF1: 'grava
    sempre o dado bruto, mesmo quando nao ha trade' - e o dataset que
    decide se o sinal e real ou nao). Levanta a mesma excecao de
    fomo_client.get_token_snapshot - quem chama continua tratando erro de
    rede como ja fazia, so ganha o registro historico de brinde."""
    snapshot = fomo_client.get_token_snapshot(ctx, token.chain, token.contract_address)
    session.add(
        TokenSnapshot(
            token_id=token.id,
            price_usd=snapshot.get("price_usd"),
            market_cap_usd=snapshot.get("market_cap_usd"),
            liquidity_usd=snapshot.get("liquidity_usd"),
            holders=snapshot.get("holders"),
            top10_pct=snapshot.get("top10_pct"),
            buy_count=snapshot.get("buy_count"),
            sell_count=snapshot.get("sell_count"),
            distinct_buyers=snapshot.get("distinct_buyers"),
            distinct_sellers=snapshot.get("distinct_sellers"),
            raw_json=snapshot,
        )
    )
    session.commit()
    return snapshot


def get_or_create_token(session, chain: str, contract_address: str, symbol: str | None = None) -> Token:
    token = (
        session.query(Token)
        .filter_by(chain=chain, contract_address=contract_address)
        .one_or_none()
    )
    if token is None:
        token = Token(chain=chain, contract_address=contract_address, symbol=symbol)
        session.add(token)
        session.commit()
    elif symbol and not token.symbol:
        token.symbol = symbol
        session.commit()
    return token


# O ranking do site tem 100 linhas (conferido em 15/09/2026). Abaixo disto a
# leitura pegou a pagina no meio da montagem - a lista e virtualizada - e o que
# veio nao e ranking nenhum.
MINIMO_LEADERBOARD = 50


def ingest_leaderboard_and_profiles(session, ctx) -> int:
    """Le o leaderboard e atualiza os perfis do topo (seguidores + swaps).

    So o top N importa agora - a amostra do fundo do ranking existia pra
    achar carteira "Emergente" (ADR 009), categoria que saiu junto com a
    fusao das bancas. Em troca, o topo e revisitado com MUITO mais
    frequencia: e de la que sai o sinal, e sinal velho nao serve.
    """
    _log("Lendo leaderboard...")
    leaderboard = fomo_client.get_leaderboard(ctx, limit=150)
    _log(f"Leaderboard: {len(leaderboard)} carteiras.")

    top_n = settings.get(session, "top_n_baleias")
    por_ciclo = settings.get(session, "perfis_por_ciclo")
    idade_minima = settings.get(session, "perfil_idade_minutos")

    # Leitura curta e leitura QUEBRADA, nao um ranking menor - e gravar o rank
    # a partir dela e pior que nao ler nada. Aconteceu em 14/09 23:01: um ciclo
    # leu 3 linhas (o podio, que vem sem numero na tela e cai pra ordem de
    # leitura) e carimbou #1, #2 e #3 em tres carteiras que nao estao no
    # ranking - @sharingan, @gogson e @FuzzyGrumpyOpossum, com PnL de $68M
    # contra $10M do #1 de verdade, ou seja, vindas de outra aba de filtro.
    # As tres ficaram contando como baleia do top 50 desde entao.
    if len(leaderboard) < MINIMO_LEADERBOARD:
        _log(
            f"  leitura curta demais ({len(leaderboard)} linhas, minimo {MINIMO_LEADERBOARD}) - "
            "mantendo o ranking anterior e pulando os perfis deste ciclo."
        )
        return 0

    now = utcnow()
    pendentes = []
    for row in leaderboard:
        wallet = session.query(Wallet).filter_by(handle=row["handle"]).one_or_none()
        if wallet is None:
            wallet = Wallet(handle=row["handle"])
            session.add(wallet)
        wallet.display_name = row["display_name"]
        wallet.pnl_allzeit_usd = row["pnl_usd"]
        wallet.leaderboard_rank = row["rank"]
        if wallet.trades_count is None:
            wallet.trades_count = row["trades_count_approx"]

        dentro_do_topo = row["rank"] is not None and row["rank"] <= top_n
        velho = (
            wallet.profile_checked_at is None
            or (now - wallet.profile_checked_at).total_seconds() > idade_minima * 60
        )
        if dentro_do_topo and velho:
            pendentes.append((row["rank"], row["handle"]))

    # Quem saiu do ranking PERDE o rank. Sem isto o numero e um carimbo que
    # nunca vence: a carteira cai fora do top 100 e continua valendo como
    # baleia pra sempre, porque o rank dela so era reescrito quando ela
    # aparecia de novo. O ranking tem 100 linhas e o banco tinha 142 carteiras
    # com rank - 14 delas empilhadas no #100, 7 no #99, que e onde cada uma
    # estava no ultimo dia em que apareceu. No topo isso virava sinal: o
    # "top 50" tinha 53 carteiras.
    presentes = {row["handle"] for row in leaderboard}
    caidas = (
        session.query(Wallet)
        .filter(Wallet.leaderboard_rank.isnot(None), Wallet.handle.notin_(presentes))
        .all()
    )
    for wallet in caidas:
        wallet.leaderboard_rank = None
    if caidas:
        _log(f"  {len(caidas)} carteiras sairam do ranking e perderam o rank.")
    session.commit()

    # mais alto no ranking primeiro: se o ciclo nao der conta de todos, quem
    # fica de fora e quem tem menos peso no sinal.
    pendentes.sort()
    handles = [handle for _, handle in pendentes[:por_ciclo]]

    _log(f"Atualizando perfil de {len(handles)} carteiras do top {top_n} (de {len(pendentes)} vencidas)...")
    for handle in handles:
        # A API do proprio site da contrato, horario REAL do trade e valor
        # exato - a raspagem de tela dava so o simbolo, resolvia ~30% dele e
        # carimbava "quando eu li" como se fosse "quando ela comprou". A
        # raspagem fica como plano B, se a API nao responder.
        profile = None
        via_api = False
        try:
            profile = fomo_client.get_wallet_swaps_api(ctx, handle)
            via_api = profile is not None
        except Exception:
            profile = None
        if profile is None:
            try:
                profile = fomo_client.get_wallet_profile(ctx, handle)
            except Exception as e:
                _log(f"  falhou perfil @{handle}: {e}")
                continue

        wallet = session.query(Wallet).filter_by(handle=handle).one()
        wallet.followers_count = profile["followers_count"]
        if profile["trades_count"] is not None:
            wallet.trades_count = profile["trades_count"]
        wallet.profile_checked_at = utcnow()

        novos = 0
        for swap in profile["swaps"]:
            # id do swap vindo da API = dedupe perfeito. A chave antiga
            # (carteira+simbolo+acao+valor) fundia duas ordens identicas numa
            # so, limitacao documentada em varios ADRs.
            if swap.get("swap_id"):
                dedupe_key = f"swap:{swap['swap_id']}"
            else:
                dedupe_key = f"{handle}:{swap['dedupe_key']}"
            exists = session.query(WalletAction).filter_by(dedupe_key=dedupe_key).one_or_none()
            if exists is not None:
                continue

            token_id = None
            resolved = False
            if swap["chain"] and swap["contract_address"]:
                token = get_or_create_token(
                    session, swap["chain"], swap["contract_address"], symbol=swap.get("symbol_raw")
                )
                token_id = token.id
                resolved = True

            session.add(
                WalletAction(
                    wallet_id=wallet.id,
                    token_id=token_id,
                    symbol_raw=swap.get("symbol_raw"),
                    action=swap["action"],
                    ts_observed=swap["ts_observed"],
                    size_usd_estimate=swap["size_usd_estimate"],
                    resolved=resolved,
                    dedupe_key=dedupe_key,
                )
            )
            novos += 1
        session.commit()
        if novos:
            _log(f"  @{handle} (#{wallet.leaderboard_rank}): {novos} swaps novos{'' if via_api else ' (via tela)'}.")

    return len(leaderboard)


def reresolver_acoes(session, ctx, maximo: int = 40) -> int:
    """Tenta de novo descobrir o contrato de acoes que ficaram sem resolver.

    A resolucao so acontecia na insercao, e a deduplicacao impede reinserir a
    mesma linha - entao acao que nasceu sem contrato ficava cega PARA SEMPRE,
    mesmo com o simbolo perfeitamente resolvivel depois. Foi o que aconteceu
    quando o cache de simbolo envenenou: 44 compras de baleia na janela, zero
    utilizaveis, 18 ciclos sem sinal nenhum.

    So mexe no que ainda pode virar sinal (dentro da janela configurada) -
    ressuscitar acao de dias atras nao serve pra nada.
    """
    janela = settings.get(session, "janela_sinal_horas")
    desde = utcnow() - timedelta(hours=max(janela, 2.0))

    pendentes = (
        session.query(WalletAction)
        .filter(WalletAction.resolved.is_(False))
        .filter(WalletAction.token_id.is_(None))
        .filter(WalletAction.ts_observed >= desde)
        .order_by(WalletAction.ts_observed.desc())
        .limit(maximo)
        .all()
    )
    if not pendentes:
        return 0

    # um simbolo aparece em varias acoes; resolve uma vez e aplica em todas
    por_simbolo: dict[str, list] = {}
    for acao in pendentes:
        if acao.symbol_raw:
            por_simbolo.setdefault(acao.symbol_raw, []).append(acao)

    recuperadas = 0
    for simbolo, acoes in por_simbolo.items():
        resolvido = fomo_client.search_token_by_name(ctx, simbolo)
        if not resolvido:
            continue
        chain, endereco = resolvido
        token = get_or_create_token(session, chain, endereco, symbol=simbolo)
        for acao in acoes:
            acao.token_id = token.id
            acao.resolved = True
            recuperadas += 1
        session.commit()

    if recuperadas:
        _log(f"  repescagem: {recuperadas} acoes de baleia ganharam contrato ({len(por_simbolo)} simbolos tentados).")
    return recuperadas


def try_execute_buy(session, ctx, token: Token, motivo: str, wallet_ids: list[int]) -> str:
    """Portoes antes de comprar, do mais barato pro mais caro: kill switch,
    gate de validacao, teto de posicoes, filtro de memecoin, posicao ja
    aberta, preco, e so entao o Scam Gate (que custa rede).

    Retorna "decidido" (comprou ou descartou por motivo que nao muda no
    proximo ciclo) ou "adiar" (falha de rede, kill switch, teto cheio - vale
    tentar de novo depois). Quem chama usa isso pra decidir se ja marca a
    acao de baleia como processada.
    """
    if kill_switch_active():
        _log("  kill switch ativo - nenhuma compra nova ate ser desligado na GUI.")
        return "adiar"

    if validation.category_gate_disabled(session, simulation.CATEGORIA):
        _log("  estrategia desligada pelo gate de validacao (PRD.md secao 10) - so registrando, sem compra.")
        return "adiar"

    teto_posicoes = settings.get(session, "max_posicoes_abertas")
    if teto_posicoes > 0:
        abertas = session.query(Position).filter(Position.closed_at.is_(None)).count()
        if abertas >= teto_posicoes:
            _log(f"  teto de posicoes abertas atingido ({abertas}/{teto_posicoes}) - sinal registrado, sem compra.")
            return "adiar"

    # O MemeAlpha tradeia memecoin, nao ETH/stablecoin/acao tokenizada so
    # porque uma baleia trackeada tambem tem esses ativos na carteira.
    ok, razao = token_filter.is_probable_memecoin(token.symbol)
    if not ok:
        _log(f"  {token.chain}/{token.contract_address[:10]}... descartado pelo filtro de memecoin: {razao}")
        return "decidido"

    if simulation.tem_posicao_aberta(session, token.id):
        _log(f"  {token.symbol or token.contract_address[:10]} ja tem posicao aberta, ignorando.")
        return "decidido"

    # Idade do token: o bot chegava 15-40h depois do lancamento, quando o topo
    # ja tinha passado (FLYBRAIN: pico na 7,3a hora). Entrar velho e a causa
    # medida do resultado ruim, nao azar.
    idade_maxima = settings.get(session, "idade_maxima_token_horas")
    if idade_maxima > 0:
        idade = launchpad.idade_em_horas(session, token)
        if idade is None:
            _log(f"  {token.symbol or token.contract_address[:10]}: idade desconhecida - nao compro com o filtro ligado.")
            return "adiar"
        if idade > idade_maxima:
            _log(f"  {token.symbol or token.contract_address[:10]}: {idade:.1f}h de vida (maximo {idade_maxima:g}h) - tarde demais.")
            return "decidido"

    try:
        snapshot = fetch_and_record_snapshot(session, ctx, token)
    except Exception as e:
        _log(f"  falhou snapshot do token {token.contract_address[:10]}...: {e}")
        return "adiar"

    price = snapshot.get("price_usd")
    if not price:
        _log(f"  sem preco pra {token.contract_address[:10]}..., pulando.")
        return "adiar"

    ok, razao = token_filter.is_probable_memecoin(token.symbol, snapshot.get("market_cap_usd"))
    if not ok:
        _log(f"  {token.chain}/{token.contract_address[:10]}... descartado pelo filtro de memecoin (pos-snapshot): {razao}")
        return "decidido"

    gate = scam_gate.evaluate(ctx, token.chain, token.contract_address, None)
    scam_check = ScamCheck(
        token_id=token.id,
        ts=gate["ts"],
        top10_pct=gate["top10_pct"],
        cluster_flag=gate["cluster_flag"],
        verdict=gate["verdict"],
        insufficient_history=gate["insufficient_history"],
        reason=gate["reason"],
        raw_json=gate["raw_json"],
    )
    session.add(scam_check)
    session.commit()

    if gate["verdict"] == "BLOCKED":
        _log(f"  BLOCKED pelo Scam Gate: {gate['reason']}")
        return "decidido"

    trade = simulation.execute_simulated_buy(
        session,
        token,
        price_usd=price,
        liquidity_usd=snapshot.get("liquidity_usd"),
        reason=f"{motivo} | Scam Gate: {gate['verdict']} - {gate['reason']}",
        scam_check_id=scam_check.id,
        signal_wallet_ids=wallet_ids,
        config_version_id=_current_config_version_id,
    )
    if trade:
        _log(f"  COMPRA simulada: {token.symbol} ${trade.size_usd:.2f} @ ${trade.fill_price_usd:.8f} ({gate['verdict']})")
        return "decidido"

    _log("  compra nao executada (banca/liquidez abaixo do minimo configurado).")
    return "adiar"


def processar_sinais(session, ctx) -> None:
    candidatos = signal_engine.candidatos_de_compra(session)
    minimo = settings.get(session, "min_baleias")
    _log(f"Sinais: {len(candidatos)} tokens com {minimo}+ baleias comprando.")
    for candidato in candidatos:
        token = session.query(Token).filter_by(id=candidato["token_id"]).one()

        # Marcar tira estas compras do calculo daqui pra frente. Sem isso a
        # venda pela saida da baleia seria seguida de recompra no ciclo
        # seguinte - a compra dela continua dentro da janela.
        if simulation.tem_posicao_aberta(session, token.id):
            # ja estamos dentro: sinal considerado e declinado, sem log
            # ruidoso (e o caso mais comum de todos).
            signal_engine.marcar_processadas(session, candidato["action_ids"])
            continue

        _log(f" {token.symbol or token.contract_address[:10]}: {candidato['motivo']}")
        resultado = try_execute_buy(session, ctx, token, candidato["motivo"], candidato["wallet_ids"])
        if resultado == "decidido":
            signal_engine.marcar_processadas(session, candidato["action_ids"])


def check_exits(session, ctx) -> None:
    """Saida das posicoes, em DOIS REGIMES que nao se misturam:

    - **Token comum** (o normal): manda o grupo "Venda" da configuracao -
      saida pela baleia, trailing com carencia, take-profit, stop-loss e
      time-stop.
    - **Projeto listado** (tem rank de mercado / esta em exchange): manda o
      grupo "Projeto listado". Nada do grupo "Venda" se aplica - nem
      take-profit, nem stop-loss, nem trailing, nem time-stop. So o patamar
      e o recuo em pontos, mais a saida da baleia se
      `listado_ignora_saida_de_baleia` estiver desligado. Ver ADR 029.

    - **Lancamento** (`category == "lancamento"`, ADR 032): manda o grupo
      "Venda (lancamento)". Nada dos outros dois grupos se aplica - segura ate
      o patamar de +3000% e so entao protege, devolvendo metade do excedente.
      A saida da baleia nao existe aqui: ninguem entrou por causa de baleia.

    "Token comum" e o que nao for nenhum dos outros dois.
    """
    abertas = session.query(Position).filter(Position.closed_at.is_(None)).all()
    if not abertas:
        return
    _log(f"Checando saida de {len(abertas)} posicoes abertas...")

    vender_apos = settings.get(session, "vender_apos_n_vendas")
    take = settings.get(session, "take_profit_pct")
    stop = settings.get(session, "stop_loss_pct")
    time_stop_horas = settings.get(session, "time_stop_horas")
    trailing = settings.get(session, "trailing_stop_pct")
    carencia_horas = settings.get(session, "trailing_carencia_horas")
    agora = utcnow()

    categoria_listado = settings.get(session, "listado_categoria_ativa")
    # quando a cota da Mobula estoura, as posicoes de lancamento deste ciclo
    # sao adiadas em bloco - nao adianta tentar uma a uma.
    sem_cota_mobula = False

    for position in abertas:
        token = session.query(Token).filter_by(id=position.token_id).one()

        # Lancamento tem regime proprio e preco lido de outra fonte (a Mobula):
        # token de minutos de vida muitas vezes ainda nao existe na pagina do
        # fomo.family, que e de onde o resto do runner le preco.
        if position.category == lancamento.CATEGORIA:
            if sem_cota_mobula:
                continue
            try:
                price, liquidez = lancamento.preco_atual(session, token)
            except mobula.LimiteDeTaxa:
                # nao encerra nem decide nada: "nao consegui ler o preco" nao
                # pode virar "o preco nao mexeu". As posicoes de lancamento
                # ficam para o proximo ciclo; as de baleia seguem, porque leem
                # preco de outra fonte.
                _log("  [lancamento] cota da Mobula estourada - adio as saidas de lancamento deste ciclo.")
                sem_cota_mobula = True
                continue
            if not price:
                continue
            pico_anterior = position.peak_price_usd or position.avg_entry_price_usd
            if price > pico_anterior:
                position.peak_price_usd = price
                session.commit()
            pico = position.peak_price_usd or position.avg_entry_price_usd
            motivo = lancamento.motivo_de_saida(session, position, price, pico)
            if motivo is None:
                continue
            trade = simulation.execute_simulated_sell(
                session, token, price_usd=price, liquidity_usd=liquidez,
                reason=f"Saida por {motivo}", categoria=lancamento.CATEGORIA,
            )
            if trade:
                _log(f"  VENDA simulada de lancamento {token.symbol} ({motivo}): pnl=${trade.pnl_usd:.2f}")
            continue

        # Projeto listado joga outro jogo: segura ate o patamar, sem
        # trailing/take/time-stop, e so depois protege. Ver ADR 029.
        listado = categoria_listado and launchpad.eh_projeto_listado(session, token)

        # o motivo mais barato primeiro: sai de query local, sem rede.
        sairam = signal_engine.baleias_que_sairam(session, position)
        motivo = None
        ignora_baleia = listado and settings.get(session, "listado_ignora_saida_de_baleia")
        if vender_apos > 0 and len(sairam) >= vender_apos and not ignora_baleia:
            motivo = f"baleia(s) do sinal venderam: {', '.join('@' + h for h in sairam)}"

        # o time-stop e regra do token comum: projeto listado nao fecha por
        # tempo, que e o ponto da categoria ("nao e pra ficar poucas horas").
        if motivo is None and time_stop_horas > 0 and not listado:
            if (agora - position.opened_at).total_seconds() > time_stop_horas * 3600:
                motivo = f"time-stop ({time_stop_horas:g}h)"

        # com trailing ligado o preco e sempre necessario: o pico precisa ser
        # acompanhado mesmo durante a carencia, senao quando ela terminar o
        # trailing comeca a medir de um pico que ninguem viu.
        precisa_de_preco = motivo is not None or take > 0 or stop < 0 or trailing > 0
        if not precisa_de_preco:
            continue

        try:
            snapshot = fetch_and_record_snapshot(session, ctx, token)
        except Exception as e:
            _log(f"  falhou snapshot pra checar saida de {token.symbol}: {e}")
            continue

        price = snapshot.get("price_usd")
        if not price:
            continue

        # o pico sobe durante a carencia tambem - ele so nao PODE VENDER ainda
        pico_anterior = position.peak_price_usd or position.avg_entry_price_usd
        if price > pico_anterior:
            position.peak_price_usd = price
            session.commit()
        pico = position.peak_price_usd or position.avg_entry_price_usd

        variacao = (price - position.avg_entry_price_usd) / position.avg_entry_price_usd
        horas_aberta = (agora - position.opened_at).total_seconds() / 3600

        if motivo is None and listado:
            # Regra da categoria: nada fecha antes do patamar. Depois dele, o
            # recuo tolerado e contado em PONTOS do ganho (escolha explicita
            # do usuario): pico em +1060% com 50 pontos fecha em +1010%.
            patamar = settings.get(session, "listado_patamar_pct")
            pontos = settings.get(session, "listado_trailing_pontos") / 100.0
            ganho_pico = (pico - position.avg_entry_price_usd) / position.avg_entry_price_usd
            if ganho_pico >= patamar and variacao <= ganho_pico - pontos:
                motivo = (
                    f"projeto listado: ganho recuou de +{ganho_pico:.0%} para {variacao:+.0%} "
                    f"({pontos * 100:.0f} pontos abaixo do pico, patamar +{patamar:.0%})"
                )
            else:
                continue  # segura: nem trailing, nem take-profit, nem time-stop

        if motivo is None:
            queda_do_pico = (price - pico) / pico if pico > 0 else 0.0
            if trailing > 0 and horas_aberta >= carencia_horas and queda_do_pico <= -trailing:
                motivo = (
                    f"trailing stop ({queda_do_pico:.1%} do pico de ${pico:.8f}, "
                    f"limite {-trailing:.0%}, {horas_aberta:.1f}h aberta)"
                )
            elif take > 0 and variacao >= take:
                motivo = f"take-profit ({variacao:.1%} >= {take:.0%})"
            elif stop < 0 and variacao <= stop:
                motivo = f"stop-loss ({variacao:.1%} <= {stop:.0%})"
            else:
                continue

        trade = simulation.execute_simulated_sell(
            session, token, price_usd=price,
            liquidity_usd=snapshot.get("liquidity_usd"),
            reason=f"Saida por {motivo}",
        )
        if trade:
            _log(f"  VENDA simulada de {token.symbol} ({motivo}): pnl=${trade.pnl_usd:.2f}")


def rodar_pesquisas_automaticas(session):
    """Pesquisa por IA: CONSULTIVA (ADR 025). Nao compra, nao vende, nao
    mexe em posicao - grava o ResearchRun pro dashboard mostrar. Ambas vem
    desligadas por padrao; `should_run` ja checa a chave de ativacao.

    Retorna a lista de runs que rodaram neste ciclo (vazia e o normal)."""
    runs = []
    if claude_research.should_run(session, "portfolio"):
        radar = claude_research.radar_tokens(session)
        if radar:
            _log(f"Pesquisa de portfolio via Claude Code ({len(radar)} tokens no radar)...")
            runs.append(claude_research.run_portfolio_research(session))
        else:
            _log("Pesquisa de portfolio: nada em posicao aberta, pulando a rodada.")

    if claude_research.should_run(session, "snipe_discovery"):
        _log("Caca de sniping via Claude Code...")
        runs.append(claude_research.run_snipe_discovery(session))

    for run in runs:
        if run.status == "ok":
            _log(f"  pesquisa '{run.run_type}' ok ({run.duration_seconds:.0f}s, ${run.cost_usd or 0:.2f}) - ver no dashboard.")
        else:
            _log(f"  pesquisa '{run.run_type}' falhou: {run.error_detail}")

    falhas = [r for r in runs if r.status == "erro"]
    if falhas:
        detalhe = "; ".join(f"{r.run_type}: {r.error_detail}" for r in falhas)
        alerts.raise_alert(session, "llm_failed", f"Pesquisa via Claude Code falhou - {detalhe}")
    elif any(r.status == "ok" for r in runs):
        alerts.resolve_alert(session, "llm_failed")

    return runs


def _ensure_fomo_session(session) -> bool:
    """Sessao viva? Se nao, abre a janela de login pro usuario e espera (ver
    backend/session_login.py). So vira alerta quando o login nao acontece -
    sessao vencida deixou de ser motivo pra parar o bot ate alguem reparar
    na mao."""
    if session_login.session_is_alive():
        alerts.resolve_alert(session, "session_dead")
        return True

    _log("Sessao do fomo.family vencida - abrindo a janela de login.")
    ok, detail = session_login.login_interactively(log=lambda m: _log(f"  [login] {m}"))
    if ok:
        alerts.resolve_alert(session, "session_dead")
        return True

    msg = f"Sessao do fomo.family vencida e o login nao foi concluido. {detail}"
    _log(f"ERRO: {msg}")
    alerts.raise_alert(session, "session_dead", msg)
    return False


def run_cycle() -> None:
    global _consecutive_empty_leaderboard, _current_config_version_id
    init_db()
    session = get_session()
    try:
        _current_config_version_id = config_versioning.get_or_create_active_version(session).id
        validation.check_and_apply_gate(session, simulation.CATEGORIA)

        if not _ensure_fomo_session(session):
            return

        with fomo_client.browser_context() as ctx:
            lidas = ingest_leaderboard_and_profiles(session, ctx)
            if lidas == 0:
                _consecutive_empty_leaderboard += 1
            else:
                _consecutive_empty_leaderboard = 0
            if _consecutive_empty_leaderboard >= 3:
                alerts.raise_alert(
                    session, "empty_data",
                    f"Leaderboard voltou vazio {_consecutive_empty_leaderboard} ciclos seguidos - o site pode ter mudado ou a sessao esta com problema.",
                )
            elif _consecutive_empty_leaderboard == 0:
                alerts.resolve_alert(session, "empty_data")

            reresolver_acoes(session, ctx)
            check_exits(session, ctx)
            processar_sinais(session, ctx)
            # observacao de lancamentos: coleta evidencia, nunca compra
            launchpad.rodar_observacao(session, ctx, log=_log)
            # compra de lancamento (ADR 032): roda DEPOIS da observacao, que e
            # quem registra os tokens novos deste ciclo - senao o candidato
            # mais fresco so seria visto no ciclo seguinte, com 5 minutos a
            # mais de idade. Vem desligada por padrao.
            if not kill_switch_active():
                lancamento.comprar(session, ctx, log=_log)
            rodar_pesquisas_automaticas(session)

        _log("Ciclo concluido.")
    finally:
        session.close()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--loop", type=int, default=0, help="segundos entre ciclos; 0 = roda um ciclo e sai")
    args = parser.parse_args()

    if args.loop <= 0:
        run_cycle()
        return

    while True:
        try:
            run_cycle()
        except Exception:
            _log("ERRO no ciclo:")
            traceback.print_exc()
        _log(f"Dormindo {args.loop}s ate o proximo ciclo...")
        time.sleep(args.loop)


if __name__ == "__main__":
    main()
