"""Motor de simulacao: uma banca so, um portfolio so (ver ADR 025).

Antes eram 8 bancas isoladas (5 categorias x portfolios A/B). Virou uma
unica, porque comparar 8 bancas com 15 trades fechados nao respondia nada -
so dividia a amostra por 8. As colunas `category`/`portfolio` continuam no
schema para o historico antigo continuar legivel; tudo que e escrito agora
usa CATEGORIA/PORTFOLIO abaixo.

Slippage e taxa continuam modelados (PRD.md secao 7): preco de tela nao e
preco de execucao, e fingir que e seria mentir para si mesmo no relatorio.
"""

from sqlalchemy.orm import Session

from . import baselines, config, settings
from .models import FictitiousWallet, Position, Token, Trade, utcnow

CATEGORIA = "baleias"
# Segunda categoria que COMPRA (ADR 032). Divide a mesma banca da "baleias" -
# banca unica continua valendo (ADR 025) -, mas tem stake, entrada e saida
# proprias, porque o alvo dela e outro: o bilhete de loteria de 100x, nao o
# trade de horas atras da baleia.
CATEGORIA_LANCAMENTO = "lancamento"
PORTFOLIO = "A"


def get_open_position(session: Session, token_id: int, categoria: str = CATEGORIA) -> Position | None:
    return (
        session.query(Position)
        .filter_by(token_id=token_id, category=categoria, portfolio=PORTFOLIO)
        .filter(Position.closed_at.is_(None))
        .one_or_none()
    )


def tem_posicao_aberta(session: Session, token_id: int) -> bool:
    """PRD.md secao 3: checagem de posicao existente roda ANTES do Scam Gate,
    por ser muito mais barata (uma query local vs. uma pagina na rede).

    Olha TODAS as categorias de proposito: a regra do vault fala em "a
    carteira simulada ja esta posicionada naquele token", nao em "posicionada
    por esta estrategia". Com duas categorias comprando, filtrar por categoria
    faria o bot comprar o mesmo token duas vezes com duas teses diferentes -
    e a banca e uma so.
    """
    return (
        session.query(Position)
        .filter_by(token_id=token_id, portfolio=PORTFOLIO)
        .filter(Position.closed_at.is_(None))
        .count()
        > 0
    )


def compute_slippage_pct(size_usd: float, liquidity_usd: float | None) -> float:
    """PRD.md secao 7: impacto ~= tamanho_ordem / (2 * liquidez_pool)."""
    if not liquidity_usd or liquidity_usd <= 0:
        return 0.05  # sem dado de liquidez - assume impacto conservador alto
    return min(size_usd / (2 * liquidity_usd), 0.5)  # nunca modela >50% de impacto


def caixa_utilizavel(session: Session, cash_usd: float) -> float:
    """Caixa menos a reserva. A reserva e uma fatia da banca INICIAL, nao do
    caixa atual: reservar percentual do que sobra nunca chega a zero (a cada
    compra o piso desce junto) e vira uma trava que nao trava nada. Com piso
    fixo da pra dizer a frase que interessa - "os ultimos $2.000 nao entram
    em trade nenhum".
    """
    reserva = settings.get(session, "banca_inicial_usd") * settings.get(session, "reserva_caixa_pct")
    return max(0.0, cash_usd - reserva)


def compute_position_size_usd(
    session: Session,
    cash_usd: float,
    liquidity_usd: float | None,
    n_baleias: int = 0,
) -> float:
    """Menor entre: % do caixa utilizavel, teto em dolar, 1% da liquidez do
    pool, e o proprio caixa utilizavel.

    O teto existe porque com poucos sinais por dia a % sozinha faz um unico
    trade carregar a banca inteira; o limite de liquidez existe porque uma
    ordem grande demais para o pool nao seria executavel no mundo real - o
    slippage modelado ficaria fantasioso.

    Sinal convicto (muitas baleias concordando) multiplica a % E o teto - de
    nada adianta dobrar a fatia se o teto corta a metade extra de volta. O
    limite de liquidez NAO e multiplicado: convicção é opinião, liquidez de
    pool é fato.
    """
    convicto = n_baleias >= settings.get(session, "conviccao_min_baleias")
    multiplicador = max(1.0, settings.get(session, "stake_multiplicador_conviccao")) if convicto else 1.0

    # A reserva existe pra sobrar bala quando um sinal forte aparecer - se
    # ela NUNCA pudesse ser usada, seria so caixa morto, e o sinal forte
    # chegaria com a mesma banca vazia. Por isso o sinal convicto e quem
    # destrava a reserva. Desligavel: com 'reserva_liberada_na_conviccao'
    # em nao, ela vira um piso duro que nada atravessa.
    if convicto and settings.get(session, "reserva_liberada_na_conviccao"):
        disponivel = max(0.0, cash_usd)
    else:
        disponivel = caixa_utilizavel(session, cash_usd)

    limites = [disponivel * settings.get(session, "stake_pct_banca") * multiplicador, disponivel]

    teto = settings.get(session, "stake_teto_usd")
    if teto > 0:
        limites.append(teto * multiplicador)

    if liquidity_usd:
        limites.append(liquidity_usd * config.MAX_POSITION_PCT_OF_POOL_LIQUIDITY)

    return max(0.0, min(limites))


def get_fictitious_wallet(session: Session) -> FictitiousWallet:
    """Uma so, sempre - mesmo com duas categorias comprando. A linha continua
    chaveada em CATEGORIA por causa do historico; dividir o caixa por
    categoria e o desenho do ADR 030, que ainda nao foi feito.
    """
    wallet = (
        session.query(FictitiousWallet)
        .filter_by(category=CATEGORIA, portfolio=PORTFOLIO)
        .one_or_none()
    )
    if wallet is None:
        wallet = FictitiousWallet(
            category=CATEGORIA,
            portfolio=PORTFOLIO,
            cash_usd=settings.get(session, "banca_inicial_usd"),
        )
        session.add(wallet)
        session.commit()
    return wallet


def execute_simulated_buy(
    session: Session,
    token: Token,
    price_usd: float,
    liquidity_usd: float | None,
    reason: str,
    scam_check_id: int | None = None,
    signal_wallet_ids: list[int] | None = None,
    research_run_id: int | None = None,
    config_version_id: int | None = None,
    categoria: str = CATEGORIA,
    size_usd_fixo: float | None = None,
) -> Trade | None:
    """`size_usd_fixo` existe para a categoria de lancamento, que nao dimensiona
    a entrada por % da banca: ela usa um valor fixo e pequeno, igual em toda
    entrada, porque a tese e "muitos bilhetes baratos". O limite de liquidez do
    pool continua valendo mesmo assim - convicção é opinião, pool é fato."""
    wallet = get_fictitious_wallet(session)
    gas = settings.get(session, "gas_usd_por_transacao")
    if size_usd_fixo is not None:
        size_usd = min(size_usd_fixo, max(0.0, wallet.cash_usd))
        if liquidity_usd:
            size_usd = min(size_usd, liquidity_usd * config.MAX_POSITION_PCT_OF_POOL_LIQUIDITY)
    else:
        size_usd = compute_position_size_usd(
            session, wallet.cash_usd, liquidity_usd, n_baleias=len(signal_wallet_ids or [])
        )
    # o gas sai do mesmo caixa: nao adianta dimensionar a ordem ignorando que
    # ainda e preciso pagar a rede pra ela existir.
    if size_usd + gas > wallet.cash_usd:
        size_usd = wallet.cash_usd - gas
    # o minimo geral e da estrategia de baleia: a de lancamento tem stake
    # proprio e menor, e aplicar o minimo dela aqui zeraria a categoria.
    minimo = 0.0 if size_usd_fixo is not None else settings.get(session, "stake_minimo_usd")
    if size_usd <= 0 or size_usd < minimo:
        # caixa no piso da reserva, liquidez baixa demais, ou os dois
        return None

    slippage_pct = compute_slippage_pct(size_usd, liquidity_usd)
    fill_price = price_usd * (1 + slippage_pct) * (1 + config.SIMULATED_FEE_PCT)
    quantity = size_usd / fill_price

    now = utcnow()
    trade = Trade(
        token_id=token.id,
        category=categoria,
        portfolio=PORTFOLIO,
        side="buy",
        ts_signal=now,
        ts_fill=now,
        size_usd=size_usd,
        modeled_slippage_pct=slippage_pct,
        gas_usd=gas,
        fill_price_usd=fill_price,
        pnl_usd=None,
        is_simulated=True,
        reason=reason,
        scam_check_id=scam_check_id,
        research_run_id=research_run_id,
        config_version_id=config_version_id,
    )
    session.add(trade)

    position = get_open_position(session, token.id, categoria)
    if position is None:
        position = Position(
            token_id=token.id,
            category=categoria,
            portfolio=PORTFOLIO,
            quantity=quantity,
            avg_entry_price_usd=fill_price,
            opened_at=now,
            signal_wallet_ids=signal_wallet_ids or [],
            # o pico comeca no proprio preco de entrada: antes de subir, o
            # trailing mede a queda a partir de onde se comprou.
            peak_price_usd=fill_price,
            gas_acumulado_usd=gas,
        )
        session.add(position)
    else:
        total_cost = position.quantity * position.avg_entry_price_usd + quantity * fill_price
        position.quantity += quantity
        position.avg_entry_price_usd = total_cost / position.quantity
        # reforco de posicao herda as baleias novas tambem - a saida passa a
        # considerar qualquer uma das duas levas.
        position.signal_wallet_ids = sorted(set((position.signal_wallet_ids or []) + (signal_wallet_ids or [])))
        position.gas_acumulado_usd = (position.gas_acumulado_usd or 0.0) + gas

    wallet.cash_usd -= size_usd + gas
    wallet.updated_at = now

    session.commit()
    return trade


def execute_simulated_sell(
    session: Session,
    token: Token,
    price_usd: float,
    liquidity_usd: float | None,
    reason: str,
    categoria: str = CATEGORIA,
) -> Trade | None:
    position = get_open_position(session, token.id, categoria)
    if position is None or position.quantity <= 0:
        return None

    wallet = get_fictitious_wallet(session)
    size_usd = position.quantity * price_usd
    slippage_pct = compute_slippage_pct(size_usd, liquidity_usd)
    fill_price = price_usd * (1 - slippage_pct) * (1 - config.SIMULATED_FEE_PCT)

    gas = settings.get(session, "gas_usd_por_transacao")
    gas_total = (position.gas_acumulado_usd or 0.0) + gas
    # PnL honesto: o que a posicao rendeu MENOS a rede cobrada nas duas pernas
    pnl_usd = (fill_price - position.avg_entry_price_usd) * position.quantity - gas_total

    now = utcnow()
    entry_ts = position.opened_at
    quantity = position.quantity

    trade = Trade(
        token_id=token.id,
        category=categoria,
        portfolio=PORTFOLIO,
        side="sell",
        ts_signal=now,
        ts_fill=now,
        size_usd=quantity * fill_price,
        modeled_slippage_pct=slippage_pct,
        gas_usd=gas,
        fill_price_usd=fill_price,
        pnl_usd=pnl_usd,
        is_simulated=True,
        reason=reason,
        scam_check_id=None,
    )
    session.add(trade)

    wallet.cash_usd += quantity * fill_price - gas
    wallet.updated_at = now

    position.quantity = 0
    position.closed_at = now

    session.commit()

    # baseline compara contra a MESMA janela que a posicao ficou aberta - so
    # da pra calcular depois que trade.id existe (precisa do commit acima).
    baselines.compute_and_record_baseline(session, trade, token.id, entry_ts, now)

    return trade
