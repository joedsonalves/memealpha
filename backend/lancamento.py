"""Categoria de compra de lancamento (ADR 032).

A tese, nas palavras do usuario: **comprar o lancamento e segurar sem nenhuma
saida ate +3000%; dai em diante, tolerar devolver 50% do que foi ganho ACIMA
dos 3000%.** O caso que a inspirou e o FLYBRAIN, que fez +380.000% de ATH sem
nunca entrar em CoinMarketCap - por isso ela NAO e a categoria de projeto
listado (ADR 029), cujo recuo de 50 pontos fecharia um bicho desses no
primeiro solavanco.

O que esta medido, e que este modulo nao esconde:

- de 909 lancamentos observados com pico medido, o maior foi **15,21x** e
  **nenhum** chegou aos 31x do patamar. Com a amostra de hoje esta categoria
  compra bilhete de loteria - por isso ela nasce DESLIGADA e com stake fixo
  pequeno, nao com % da banca;
- a amostra e enviesada (91% da Pons V2, a fabrica que quase nunca produz
  token que alguem queira comprar), entao o numero nao condena a tese;
- sem stop-loss e sem time-stop - que e a regra como foi enunciada - a posicao
  que nao alcanca o patamar **nao tem saida nenhuma**. E deliberado, e a
  auditoria de coerencia avisa.

Ver MemeAlpha-Vault/medicoes/"Alvo de venda do lancamento - 3000% e trailing
sobre o excedente.md".
"""

from datetime import timedelta

from sqlalchemy.orm import Session

from . import launchpad, mobula, scam_gate, settings, simulation
from .models import LaunchObservation, Position, ScamCheck, Token, TokenSnapshot, Trade, utcnow

CATEGORIA = simulation.CATEGORIA_LANCAMENTO


def _lista(texto: str) -> list[str]:
    return [p.strip().lower() for p in (texto or "").split(",") if p.strip()]


def idade_em_minutos(session: Session, token: Token, obs: LaunchObservation) -> float | None:
    """Idade real do contrato quando ela existe; senao, desde a descoberta.

    O fallback e pessimista de proposito: descoberto_em nunca e ANTES do
    nascimento, entao ele so pode superestimar a idade - o erro empurra para
    nao comprar, nunca para comprar achando que o token e mais novo do que e.
    """
    horas = launchpad.idade_em_horas(session, token)
    if horas is not None:
        return horas * 60.0
    if obs.descoberto_em is None:
        return None
    return (utcnow() - obs.descoberto_em).total_seconds() / 60.0


def _holders_conhecidos(obs: LaunchObservation) -> int | None:
    maduras = obs.metricas_maduras or {}
    if maduras.get("holders") is not None:
        return maduras.get("holders")
    return obs.holders_inicial


def candidatos(session: Session) -> list[tuple[LaunchObservation, Token, float]]:
    """Observacoes abertas que passam nos filtros de entrada da categoria.

    Devolve [(observacao, token, idade_em_minutos)] das mais novas para as
    mais velhas - com idade maxima apertada, quem esta prestes a estourar o
    limite e quem menos interessa.
    """
    if not settings.get(session, "lancamento_comprar"):
        return []

    fonte_aceita = (settings.get(session, "lancamento_fonte") or "curada").strip().lower()
    redes = _lista(settings.get(session, "lancamento_redes"))
    pads = _lista(settings.get(session, "lancamento_launchpads"))
    idade_maxima = settings.get(session, "lancamento_idade_maxima_min")
    min_holders = settings.get(session, "lancamento_min_holders")

    saida = []
    abertas = (
        session.query(LaunchObservation)
        .filter(LaunchObservation.encerrada.is_(False))
        .order_by(LaunchObservation.descoberto_em.desc())
        .all()
    )
    for obs in abertas:
        if fonte_aceita != "ambas" and (obs.fonte or "fabrica").lower() != fonte_aceita:
            continue
        token = session.get(Token, obs.token_id)
        if token is None:
            continue
        if redes and token.chain.lower() not in redes:
            continue
        if pads:
            nome = (obs.launchpad or token.launch_factory_name or "").lower()
            if not any(p in nome for p in pads):
                continue
        if min_holders > 0:
            holders = _holders_conhecidos(obs)
            # "nao sei quantos holders tem" nao pode passar por "tem poucos"
            # nem por "tem muitos": com o filtro ligado, desconhecido nao
            # compra.
            if holders is None or holders < min_holders:
                continue
        idade = idade_em_minutos(session, token, obs)
        if idade is None:
            continue
        if idade_maxima > 0 and idade > idade_maxima:
            continue
        if simulation.tem_posicao_aberta(session, token.id):
            continue
        saida.append((obs, token, idade))
    return saida


def _compras_em_24h(session: Session) -> int:
    desde = utcnow() - timedelta(hours=24)
    return (
        session.query(Trade)
        .filter(Trade.category == CATEGORIA, Trade.side == "buy", Trade.ts_fill >= desde)
        .count()
    )


def posicoes_abertas(session: Session) -> int:
    return (
        session.query(Position)
        .filter(Position.category == CATEGORIA, Position.closed_at.is_(None))
        .count()
    )


def comprar(session: Session, ctx, log=print) -> int:
    """Roda uma rodada de compras da categoria. Retorna quantas entrou."""
    lista = candidatos(session)
    if not lista:
        return 0

    teto_posicoes = settings.get(session, "lancamento_max_posicoes")
    teto_dia = settings.get(session, "lancamento_max_por_dia")
    stake = settings.get(session, "lancamento_stake_usd")
    gate_bloqueia = settings.get(session, "lancamento_scam_gate_bloqueia")

    abertas = posicoes_abertas(session)
    em_24h = _compras_em_24h(session)
    log(f"Lancamentos candidatos: {len(lista)} (posicoes {abertas}, compras em 24h {em_24h})")

    comprou = 0
    for obs, token, idade in lista:
        if teto_posicoes > 0 and abertas >= teto_posicoes:
            log(f"  teto de posicoes de lancamento atingido ({abertas}/{teto_posicoes}).")
            break
        if teto_dia > 0 and em_24h >= teto_dia:
            log(f"  teto diario de compras de lancamento atingido ({em_24h}/{teto_dia}).")
            break

        try:
            resumo = mobula.resumo_do_token(token.chain, token.contract_address)
        except mobula.LimiteDeTaxa:
            # cota estourada PARA a rodada. Insistir so queima tentativa, e o
            # candidato continua candidato no proximo ciclo - ele nao some.
            log("  [lancamento] cota da Mobula estourada - paro de comprar neste ciclo.")
            break
        if not resumo or not resumo.get("preco_usd"):
            continue
        preco = resumo["preco_usd"]
        liquidez = resumo.get("liquidez_usd")

        session.add(
            TokenSnapshot(
                token_id=token.id,
                price_usd=preco,
                market_cap_usd=resumo.get("market_cap_usd"),
                liquidity_usd=liquidez,
                holders=resumo.get("holders"),
                top10_pct=resumo.get("top10_pct"),
                raw_json=resumo,
            )
        )
        session.commit()

        # Regra do vault: nenhum sinal vira posicao sem passar pela checagem
        # anti-scam. Ela SEMPRE roda e sempre fica registrada; o que o usuario
        # configura e so o que fazer com um BLOCKED. Passamos a idade real -
        # lancamento novo cai em INSUFFICIENT_HISTORY (SUSPECT, que nao
        # bloqueia), que e a resposta honesta: nao da pra ler holders de um
        # token que acabou de nascer.
        gate = scam_gate.evaluate(ctx, token.chain, token.contract_address, idade / 60.0)
        check = ScamCheck(
            token_id=token.id,
            ts=gate["ts"],
            top10_pct=gate["top10_pct"],
            cluster_flag=gate["cluster_flag"],
            verdict=gate["verdict"],
            insufficient_history=gate["insufficient_history"],
            reason=gate["reason"],
            raw_json=gate["raw_json"],
        )
        session.add(check)
        session.commit()

        if gate["verdict"] == "BLOCKED" and gate_bloqueia:
            log(f"  {token.symbol or token.contract_address[:10]}: BLOCKED pelo Scam Gate - {gate['reason']}")
            continue

        motivo = (
            f"lancamento {obs.fonte or '?'}/{obs.launchpad or '?'} em {token.chain}, "
            f"{idade:.0f}min de vida | Scam Gate: {gate['verdict']} - {gate['reason']}"
        )
        trade = simulation.execute_simulated_buy(
            session,
            token,
            price_usd=preco,
            liquidity_usd=liquidez,
            reason=motivo,
            scam_check_id=check.id,
            categoria=CATEGORIA,
            size_usd_fixo=stake,
        )
        if trade is None:
            log("  compra de lancamento nao executada (caixa ou liquidez abaixo do necessario).")
            continue

        comprou += 1
        abertas += 1
        em_24h += 1
        log(
            f"  COMPRA de lancamento: {token.symbol or token.contract_address[:10]} "
            f"${trade.size_usd:.2f} @ ${trade.fill_price_usd:.10f} ({idade:.0f}min, {gate['verdict']})"
        )
    return comprou


def motivo_de_saida(session: Session, position: Position, price: float, pico: float) -> str | None:
    """A regra dos +3000%, aplicada so as posicoes desta categoria.

    Piso = patamar + (ganho_do_pico - patamar) * (1 - devolucao). Com patamar
    de +3000% e devolucao de 50%: pico em +5000% fecha em +4000%; pico em
    +10000% fecha em +6500%.

    Antes do patamar nada fecha - nem trailing, nem take-profit, nem saida de
    baleia (que aqui nem existe: ninguem entrou por causa de baleia). As unicas
    excecoes sao o stop-loss e o time-stop desta categoria, os dois desligados
    por padrao porque a regra enunciada nao os tem.
    """
    entrada = position.avg_entry_price_usd
    if not entrada:
        return None

    variacao = (price - entrada) / entrada
    ganho_pico = (max(pico, price) - entrada) / entrada

    stop = settings.get(session, "lancamento_stop_loss_pct")
    if stop < 0 and variacao <= stop:
        return f"stop-loss do lancamento ({variacao:.1%} <= {stop:.0%})"

    horas = settings.get(session, "lancamento_time_stop_horas")
    if horas > 0:
        aberta_h = (utcnow() - position.opened_at).total_seconds() / 3600
        if aberta_h > horas:
            return f"time-stop do lancamento ({aberta_h:.1f}h > {horas:g}h)"

    patamar = settings.get(session, "lancamento_patamar_pct")
    if ganho_pico < patamar:
        return None  # segura: e o ponto da categoria

    devolucao = settings.get(session, "lancamento_devolucao_pct")
    piso = patamar + (ganho_pico - patamar) * (1.0 - devolucao)
    if variacao <= piso:
        return (
            f"lancamento: ganho recuou de +{ganho_pico:.0%} para {variacao:+.0%}, "
            f"abaixo do piso de +{piso:.0%} (patamar +{patamar:.0%}, "
            f"devolve {devolucao:.0%} do excedente)"
        )
    return None


def preco_atual(session: Session, token: Token) -> tuple[float | None, float | None]:
    """(preco, liquidez) pela Mobula, gravando o snapshot.

    A categoria de baleia le preco pelo fomo.family; aqui nao da: token de
    minutos de vida muitas vezes ainda nao existe na pagina do site, e foi pela
    Mobula que ele foi descoberto.
    """
    resumo = mobula.resumo_do_token(token.chain, token.contract_address)
    if not resumo or not resumo.get("preco_usd"):
        return None, None
    session.add(
        TokenSnapshot(
            token_id=token.id,
            price_usd=resumo["preco_usd"],
            market_cap_usd=resumo.get("market_cap_usd"),
            liquidity_usd=resumo.get("liquidez_usd"),
            holders=resumo.get("holders"),
            top10_pct=resumo.get("top10_pct"),
            raw_json=resumo,
        )
    )
    session.commit()
    return resumo["preco_usd"], resumo.get("liquidez_usd")
