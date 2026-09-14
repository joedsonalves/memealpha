"""Lançamentos: descobrir token novo cedo, e saber a idade dele na hora de comprar.

O diagnostico que gerou este modulo: o bot so descobria um token quando ele
aparecia na lista de swaps recentes de alguma carteira trackeada. No FLYBRAIN
isso aconteceu **15,6h apos o lancamento**, e a primeira coisa vista foi uma
BALEIA VENDENDO $122 mil - depois do topo, que foi na 7,3a hora. Entrando 1h
apos o lancamento o token fazia 190x; entrando as 8h, 1,4x.

Duas frentes, com custos bem diferentes:

1. **Idade na hora de comprar** (barata e a que mais importa). Uma chamada a
   Mobula no momento da decisao resolve, e o valor fica gravado em
   `Token.launched_at` - nunca mais precisa buscar. E o que permite recusar
   token velho em vez de entrar no fim da festa.

2. **Feed de lancamentos** (cara, cobertura parcial). A aba "Bonding" do
   fomo.family lista tokens ainda na curva - nascidos ha minutos. Hoje ela
   traz sobretudo Solana; lancamento da Robinhood Chain sai da fabrica
   (`PonsV2LaunchFactory` e irmas), e la o endereco do token novo exige uma
   requisicao por lancamento num explorer que limita taxa, com ~1 lancamento
   por minuto. Por isso o feed entra como watchlist, nao como gatilho.
"""

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from . import config, fomo_client, mobula
from .models import Token, utcnow

# Fabricas de token da Robinhood Chain descobertas lendo a origem on-chain dos
# tokens que o bot ja via (ver MemeAlpha-Vault/decisoes). Nao e lista fechada:
# o campo `source` da Mobula nomeia outras (Long.xyz, NOXA Fun, o1 Launchpad).
FABRICAS_ROBINHOOD = {
    "0x7eD598BcEf8bd9Edd8C97A195C6d13f40801EC7e": "Pons V2 (launchToken)",
    "0xe33E9E479dF8802cb0866d5d05258bEc4cF62948": "Pons V2 (launchAndBuy)",
    "0xA5aAb3F0c6EeadF30Ef1D3Eb997108E976351feB": "Pons V1",
    "0x22e99278308B393ea1260859B181AD7E78f5eeED": "Long.xyz",
    "0xe64AC4113848BBC1a6dDE1A6D1da96720A36F297": "RWA ERC20 Launchpad",
}


def _para_naive_utc(texto: str | None) -> datetime | None:
    if not texto:
        return None
    try:
        return datetime.fromisoformat(texto.replace("Z", "+00:00")).astimezone(timezone.utc).replace(tzinfo=None)
    except ValueError:
        return None


def idade_em_horas(session: Session, token: Token) -> float | None:
    """Idade do token em horas, buscando o nascimento na Mobula na primeira vez
    e reusando de `Token.launched_at` daí em diante.

    None = nao foi possivel descobrir. Quem chama NAO deve tratar isso como
    "token novo": nao saber a idade e diferente de ser recente.
    """
    if token.launched_at is None:
        resumo = mobula.resumo_do_token(token.chain, token.contract_address)
        nascimento = _para_naive_utc((resumo or {}).get("criado_em"))
        if nascimento is None:
            return None
        token.launched_at = nascimento
        if resumo.get("launchpad"):
            token.launch_factory_name = resumo["launchpad"]
        if resumo.get("launchpad_fabrica"):
            token.launch_factory = resumo["launchpad_fabrica"]
        session.commit()

    return (utcnow() - token.launched_at).total_seconds() / 3600


def tokens_em_bonding(ctx) -> list[tuple[str, str, str]]:
    """[(chain, endereco, simbolo)] da aba "Bonding" do fomo.family - tokens
    ainda na curva, portanto recem-nascidos.

    Lista vazia quando a aba nao abre ou muda de nome; nunca levanta, porque
    isto e enriquecimento e nao pode derrubar o ciclo.
    """
    page = ctx.new_page()
    try:
        page.goto(f"{config.FOMO_BASE_URL}/", wait_until="networkidle", timeout=30000)
        page.wait_for_timeout(1500)
        antes = {endereco for _, endereco, _ in fomo_client._links_de_token(page)}

        for rotulo in ("Bonding", "Graduados", "Graduated"):
            try:
                page.get_by_text(rotulo, exact=True).first.click(timeout=4000)
            except Exception:
                continue
            page.wait_for_timeout(3000)
            novos = [x for x in fomo_client._links_de_token(page) if x[1] not in antes]
            if novos:
                return novos
        return []
    except Exception:
        return []
    finally:
        page.close()


# --- Modo observacao -------------------------------------------------------
# Registra lancamento novo e acompanha o preco SEM COMPRAR. E a forma barata
# de responder, com dado, o que hoje e chute: a taxa-base de sucesso de um
# lancamento e quais metricas do momento zero separam quem sobe de quem morre.


def _taxa_efetiva_pct(d: dict) -> float | None:
    """Taxas pagas dividido por volume, na janela mais curta com movimento.

    E a medida direta de quanto custa entrar cedo - a duvida que decidiria o
    ramo de lancamento. Medido nos tokens da Robinhood Chain deu 0,23% na
    mediana, longe dos ~80% que outras plataformas cobram no primeiro segundo.
    """
    for janela in ("5min", "15min", "1h", "24h"):
        volume = d.get(f"volume{janela}USD") or 0
        taxas = d.get(f"feesPaid{janela}USD") or 0
        if volume > 0:
            return taxas / volume * 100
    return None


def observar_lancamento(session: Session, token: Token) -> "LaunchObservation | None":
    """Cria a observacao de um token, com o retrato comportamental do inicio.

    Nao compra nada, nunca. Devolve None se a Mobula ainda nao conhece o token
    (comum nos primeiros segundos) - nesse caso vale tentar no proximo ciclo.
    """
    from .models import LaunchObservation

    ja = session.query(LaunchObservation).filter_by(token_id=token.id).one_or_none()
    if ja is not None:
        return ja

    d = mobula.detalhes(token.chain, token.contract_address)
    if not d:
        return None

    nascimento = _para_naive_utc(d.get("createdAt"))
    agora = utcnow()
    fonte = d.get("sourceMetadata") or {}
    preco = d.get("priceUSD")

    obs = LaunchObservation(
        token_id=token.id,
        descoberto_em=agora,
        launched_at=nascimento,
        idade_na_descoberta_h=((agora - nascimento).total_seconds() / 3600) if nascimento else None,
        launchpad=fonte.get("name") or d.get("source"),
        bundlers_count=d.get("bundlersCount"),
        bundlers_pct=d.get("bundlersHoldingsPercentage"),
        insiders_count=d.get("insidersCount"),
        insiders_pct=d.get("insidersHoldingsPercentage"),
        snipers_count=d.get("snipersCount"),
        dev_pct=d.get("devHoldingsPercentage"),
        top10_pct=d.get("top10HoldingsPercentage"),
        security_score=d.get("securityScore"),
        holders_inicial=d.get("holdersCount"),
        liquidez_inicial_usd=d.get("liquidityUSD"),
        taxa_efetiva_pct=_taxa_efetiva_pct(d),
        preco_inicial_usd=preco,
        preco_pico_usd=preco,
        pico_em=agora if preco else None,
        preco_ultimo_usd=preco,
        atualizado_em=agora,
        amostras=[[agora.isoformat(), preco]] if preco else [],
    )
    session.add(obs)
    if nascimento and token.launched_at is None:
        token.launched_at = nascimento
    session.commit()
    return obs


def atualizar_observacoes(session: Session, dias: float = 3.0, maximo: int = 25) -> int:
    """Reamostra preco das observacoes abertas e encerra as que passaram da
    janela. Retorna quantas foram atualizadas."""
    from .models import LaunchObservation

    limite = utcnow() - timedelta(days=dias)
    abertas = (
        session.query(LaunchObservation)
        .filter(LaunchObservation.encerrada.is_(False))
        .order_by(LaunchObservation.atualizado_em)
        .limit(maximo)
        .all()
    )

    atualizadas = 0
    for obs in abertas:
        if obs.descoberto_em < limite:
            obs.encerrada = True
            session.commit()
            continue

        token = session.query(Token).filter_by(id=obs.token_id).one()
        d = mobula.detalhes(token.chain, token.contract_address)
        preco = (d or {}).get("priceUSD")
        agora = utcnow()
        if not preco:
            obs.atualizado_em = agora
            session.commit()
            continue

        obs.preco_ultimo_usd = preco
        if obs.preco_pico_usd is None or preco > obs.preco_pico_usd:
            obs.preco_pico_usd = preco
            obs.pico_em = agora
        # a serie fica limitada: o valor esta na forma da curva, nao em
        # guardar milhares de pontos por token.
        amostras = list(obs.amostras or [])
        amostras.append([agora.isoformat(), preco])
        obs.amostras = amostras[-200:]
        obs.atualizado_em = agora
        session.commit()
        atualizadas += 1

    return atualizadas


def rodar_observacao(session: Session, ctx, log=print) -> None:
    """Passo do ciclo: descobre lancamentos novos e reamostra os abertos.

    NAO COMPRA NADA - e o ponto todo. Falha aqui nunca derruba o ciclo: e
    coleta de evidencia, nao operacao.
    """
    from . import settings
    from .models import LaunchObservation

    if not settings.get(session, "observar_lancamentos"):
        return

    try:
        frescos = tokens_em_bonding(ctx)
    except Exception as exc:
        log(f"  [observacao] nao consegui ler lancamentos: {exc}")
        frescos = []

    teto_novos = settings.get(session, "observacao_novos_por_ciclo")
    registrados = 0
    for chain, address, simbolo in frescos:
        if registrados >= teto_novos:
            break
        token = (
            session.query(Token).filter_by(chain=chain, contract_address=address).one_or_none()
        )
        if token is None:
            token = Token(chain=chain, contract_address=address, symbol=simbolo)
            session.add(token)
            session.commit()
        if session.query(LaunchObservation).filter_by(token_id=token.id).one_or_none():
            continue
        try:
            obs = observar_lancamento(session, token)
        except Exception:
            continue
        if obs is not None:
            registrados += 1
            idade = f"{obs.idade_na_descoberta_h:.1f}h" if obs.idade_na_descoberta_h is not None else "?"
            log(
                f"  [observacao] {simbolo or address[:10]} ({chain}) idade={idade} "
                f"bundlers={obs.bundlers_pct if obs.bundlers_pct is None else round(obs.bundlers_pct)}% "
                f"taxa={obs.taxa_efetiva_pct if obs.taxa_efetiva_pct is None else round(obs.taxa_efetiva_pct, 2)}%"
            )

    try:
        atualizadas = atualizar_observacoes(
            session,
            dias=settings.get(session, "observacao_dias"),
            maximo=settings.get(session, "observacao_atualizar_por_ciclo"),
        )
    except Exception as exc:
        log(f"  [observacao] falha ao reamostrar: {exc}")
        atualizadas = 0

    abertas = session.query(LaunchObservation).filter(LaunchObservation.encerrada.is_(False)).count()
    if registrados or atualizadas:
        log(f"  [observacao] {registrados} novos, {atualizadas} reamostrados, {abertas} em acompanhamento.")
