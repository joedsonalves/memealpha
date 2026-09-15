"""Modelos ORM. Subconjunto pragmatico do schema desenhado no PRD.md secao 7
(SQLite para comecar a rodar hoje, nao Postgres - ver
MemeAlpha-Vault/decisoes/ADR 012). Normalizar mais tarde se o volume pedir.
"""

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utcnow() -> datetime:
    # SQLite/SQLAlchemy guarda DateTime como naive - se misturarmos aware e
    # naive, comparacoes (ex.: decay do Signal Score, time-stop) quebram com
    # TypeError assim que o valor volta do banco. Padroniza tudo em naive UTC.
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


class Token(Base):
    """Identidade sempre por (chain, contract_address) - nunca por ticker.
    Ver MemeAlpha-Vault/regras/Nunca identificar token por ticker.
    """

    __tablename__ = "tokens"
    __table_args__ = (UniqueConstraint("chain", "contract_address", name="uq_token_chain_address"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    chain: Mapped[str] = mapped_column(String(32), index=True)
    contract_address: Mapped[str] = mapped_column(String(128), index=True)
    symbol: Mapped[str | None] = mapped_column(String(64), nullable=True)
    name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    # Nascimento do contrato, lido on-chain (nao e "quando o bot viu"). Sem
    # isto nao da pra medir nada desde o lancamento - nem idade de verdade
    # pro Scam Gate, que hoje depende do texto "Created" da pagina.
    launched_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, index=True)
    launch_factory: Mapped[str | None] = mapped_column(String(64), nullable=True)
    launch_factory_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    # Projeto listado (rank de mercado e/ou exchange centralizada) - muda a
    # estrategia de saida inteira daquele trade, ver ADR 029.
    projeto_listado: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    listado_rank: Mapped[int | None] = mapped_column(Integer, nullable=True)
    listado_cexs: Mapped[int | None] = mapped_column(Integer, nullable=True)
    listado_checado_em: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    snapshots: Mapped[list["TokenSnapshot"]] = relationship(back_populates="token")


class Wallet(Base):
    __tablename__ = "wallets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    handle: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    display_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    clan: Mapped[str | None] = mapped_column(String(128), nullable=True)
    followers_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    pnl_allzeit_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    trades_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # posicao no leaderboard na ultima leitura (1 = topo). Vem do proprio DOM
    # quando o site mostra o numero; o podio nao mostra, e ai cai pra ordem
    # de leitura - ver fomo_client.parse_leaderboard_row.
    leaderboard_rank: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    # "urgente" | "emergentes" | None (nao classificada / nao qualifica ainda)
    category: Mapped[str | None] = mapped_column(String(32), nullable=True)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    profile_checked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class TokenSnapshot(Base):
    __tablename__ = "token_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    token_id: Mapped[int] = mapped_column(ForeignKey("tokens.id"), index=True)
    ts: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    price_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    market_cap_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    liquidity_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    holders: Mapped[int | None] = mapped_column(Integer, nullable=True)
    top10_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    buy_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sell_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    distinct_buyers: Mapped[int | None] = mapped_column(Integer, nullable=True)
    distinct_sellers: Mapped[int | None] = mapped_column(Integer, nullable=True)
    raw_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    token: Mapped["Token"] = relationship(back_populates="snapshots")


class WalletAction(Base):
    __tablename__ = "wallet_actions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    wallet_id: Mapped[int] = mapped_column(ForeignKey("wallets.id"), index=True)
    token_id: Mapped[int | None] = mapped_column(ForeignKey("tokens.id"), nullable=True, index=True)
    symbol_raw: Mapped[str | None] = mapped_column(String(64), nullable=True)
    action: Mapped[str] = mapped_column(String(8))  # "buy" | "sell"
    ts_observed: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    size_usd_estimate: Mapped[float | None] = mapped_column(Float, nullable=True)
    resolved: Mapped[bool] = mapped_column(Boolean, default=False)
    # ja virou tentativa de sinal (buy/sell simulado ou descartado)? evita
    # reavaliar a mesma acao em todo ciclo do runner para sempre.
    processed: Mapped[bool] = mapped_column(Boolean, default=False)
    # evita reprocessar a mesma linha de swap em ciclos seguintes
    dedupe_key: Mapped[str] = mapped_column(String(256), unique=True, index=True)


class ScamCheck(Base):
    __tablename__ = "scam_checks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    token_id: Mapped[int] = mapped_column(ForeignKey("tokens.id"), index=True)
    ts: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    top10_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    cluster_flag: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    verdict: Mapped[str] = mapped_column(String(32))  # CLEAN | SUSPECT | BLOCKED
    insufficient_history: Mapped[bool] = mapped_column(Boolean, default=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    raw_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)


class Position(Base):
    """Posicao simulada aberta/fechada por categoria e portfolio. A checagem
    de posicao existente (PRD.md secao 3) consulta esta tabela antes de
    qualquer entrada. portfolio: 'A' (sinal puro) | 'B' (sinal + ajuste da
    LLM) - ver ADR 018. Sniping usa portfolio 'A' (nao tem A/B, PRD.md secao 5).
    """

    __tablename__ = "positions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    token_id: Mapped[int] = mapped_column(ForeignKey("tokens.id"), index=True)
    category: Mapped[str] = mapped_column(String(32), index=True)  # urgente|emergentes|cruzamento|sniping
    portfolio: Mapped[str] = mapped_column(String(4), default="A")  # A|B
    quantity: Mapped[float] = mapped_column(Float, default=0.0)
    avg_entry_price_usd: Mapped[float] = mapped_column(Float, default=0.0)
    opened_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # ids das carteiras que dispararam a entrada. A saida principal depende
    # disto: vende quando uma DELAS vender (nao qualquer carteira do site).
    signal_wallet_ids: Mapped[list | None] = mapped_column(JSON, nullable=True)
    # Maior preco visto DESDE A ENTRADA - base do trailing stop. Guardado na
    # posicao (e nao recalculado dos snapshots) porque o trailing precisa do
    # pico que o bot realmente observou, no ritmo em que ele observa.
    peak_price_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    # gas ja pago nesta posicao (entradas). O PnL da venda desconta isto mais
    # o gas da propria venda - sem isso a banca pequena parece render mais do
    # que rende.
    gas_acumulado_usd: Mapped[float] = mapped_column(Float, default=0.0)

    __table_args__ = (
        UniqueConstraint("token_id", "category", "portfolio", name="uq_open_position_per_category_portfolio"),
    )


class Trade(Base):
    """Decisao + execucao simulada combinadas (v1 pragmatico - PRD.md
    distingue decisions/executions separadamente; aqui fica um so registro,
    o suficiente para responder 'qual foi a melhor configuracao'."""

    __tablename__ = "trades"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    token_id: Mapped[int] = mapped_column(ForeignKey("tokens.id"), index=True)
    category: Mapped[str] = mapped_column(String(32), index=True)
    portfolio: Mapped[str] = mapped_column(String(4), default="A")  # A|B
    side: Mapped[str] = mapped_column(String(8))  # buy | sell
    ts_signal: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    ts_fill: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    size_usd: Mapped[float] = mapped_column(Float)
    modeled_slippage_pct: Mapped[float] = mapped_column(Float)
    gas_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    fill_price_usd: Mapped[float] = mapped_column(Float)
    pnl_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    scam_check_id: Mapped[int | None] = mapped_column(ForeignKey("scam_checks.id"), nullable=True)
    research_run_id: Mapped[int | None] = mapped_column(ForeignKey("research_runs.id"), nullable=True)
    config_version_id: Mapped[int | None] = mapped_column(ForeignKey("config_versions.id"), nullable=True)


class FictitiousWallet(Base):
    """Uma linha por categoria+portfolio - cada combinacao roda sua propria
    banca ficticia isolada (PRD.md secao 2 e 6: comparar taxa de acerto por
    categoria E entre sinal puro (A) vs sinal+LLM (B))."""

    __tablename__ = "fictitious_wallets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    category: Mapped[str] = mapped_column(String(32))
    portfolio: Mapped[str] = mapped_column(String(4), default="A")  # A|B
    cash_usd: Mapped[float] = mapped_column(Float)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    __table_args__ = (UniqueConstraint("category", "portfolio", name="uq_wallet_category_portfolio"),)


class Alert(Base):
    """Alerta ativo (PRD.md RF7): sessao caiu, coletor voltou vazio varias
    vezes seguidas, ou um ciclo de LLM falhou. O modo de falha mais provavel
    do sistema nao e crash - e rodar 'normal' devolvendo lixo por dias sem
    ninguem notar (PRD.md RF7); isto existe pra isso nao acontecer caladamente."""

    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    kind: Mapped[str] = mapped_column(String(32), index=True)  # session_dead|empty_data|llm_failed
    message: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class ResearchRun(Base):
    """Uma rodada de pesquisa via Claude Code (PRD.md secao 6) - portfolio
    (analisa sinais ja trackeados) ou snipe_discovery (caca lancamentos)."""

    __tablename__ = "research_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ts: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    run_type: Mapped[str] = mapped_column(String(32), index=True)  # portfolio|snipe_discovery
    prompt_sent: Mapped[str] = mapped_column(Text)
    raw_response: Mapped[str | None] = mapped_column(Text, nullable=True)
    structured_output: Mapped[dict | list | None] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(String(16))  # ok|erro
    error_detail: Mapped[str | None] = mapped_column(Text, nullable=True)
    duration_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    cost_usd: Mapped[float | None] = mapped_column(Float, nullable=True)


class SnipeTarget(Base):
    """Candidato de sniping descoberto pelo Discovery (PRD.md secao 5).
    Token normalmente ainda nao tem contrato conhecido na descoberta - o
    Trigger tenta resolver a cada ciclo (backend/runner.py::check_snipe_triggers).

    strategy distingue os dois snipers (ver ADR 020):
    - 'sniping': o original - token ja lancado/lancando, compra ao resolver,
      saida pelas regras normais de stop/take/time-stop (horas).
    - 'relampago': token AINDA NAO lancado no momento da descoberta - compra
      assim que resolver e VENDE quase no mesmo instante (minutos, nao
      horas), pra pegar so o pump inicial do lancamento.
    """

    __tablename__ = "snipe_targets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    token_name: Mapped[str] = mapped_column(String(128))
    platform: Mapped[str | None] = mapped_column(String(128), nullable=True)
    strategy: Mapped[str] = mapped_column(String(16), default="sniping")  # sniping|relampago
    expected_launch_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    requirements: Mapped[str | None] = mapped_column(Text, nullable=True)
    contract_address: Mapped[str | None] = mapped_column(String(128), nullable=True)
    chain: Mapped[str | None] = mapped_column(String(32), nullable=True)
    discovery_source: Mapped[str | None] = mapped_column(Text, nullable=True)
    discovery_run_id: Mapped[int | None] = mapped_column(ForeignKey("research_runs.id"), nullable=True)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    fired_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    outcome: Mapped[str | None] = mapped_column(String(32), nullable=True)  # None|fired|expired


class ConfigVersion(Base):
    """PRD.md secao 8: todo Trade carrega qual versao de pesos/thresholds
    estava ativa, pra "qual foi a melhor configuracao" ser respondivel
    retroativamente sobre o dado bruto - sem isso e so opiniao. Gravada por
    backend/config_versioning.py: uma linha nova so quando o snapshot dos
    parametros de config.py muda de verdade (hash diferente do ultimo)."""

    __tablename__ = "config_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(32))  # "v1", "v2", ...
    snapshot_hash: Mapped[str] = mapped_column(String(64), index=True)
    snapshot_json: Mapped[dict] = mapped_column(JSON)
    active_from: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class Baseline(Base):
    """PRD.md secao 8 e 10: baseline duplo por trade fechado - buy-and-hold
    do mesmo token na mesma janela (retorno puro do preco, sem a fricção de
    slippage/fee nem a regra de saida do bot) e cesta aleatoria de outros
    tokens trackeados na mesma janela (proxy de "mercado de memecoin
    trending do dia", usando os TokenSnapshot que ja coletamos - ver ADR 021
    item 1). Sem isso nao da pra saber se o bot bate o obvio."""

    __tablename__ = "baselines"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    trade_id: Mapped[int] = mapped_column(ForeignKey("trades.id"), unique=True, index=True)
    window_hours: Mapped[float] = mapped_column(Float)
    buyhold_pnl_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    random_basket_pnl_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    random_basket_n: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class CategoryGate(Base):
    """PRD.md secao 10: 'falsificacao automatica' - com >= 100 trades
    fechados numa categoria, se o Sharpe nao for consistentemente positivo E
    o PnL nao superar as duas baselines, a categoria se desliga sozinha
    (para de abrir posicao nova, continua so registrando) - escrito no
    codigo, nao deixado ao humor do momento. Ver backend/validation.py."""

    __tablename__ = "category_gates"

    category: Mapped[str] = mapped_column(String(32), primary_key=True)
    disabled: Mapped[bool] = mapped_column(Boolean, default=False)
    disabled_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)


class Setting(Base):
    """Configuracao editavel em runtime, pelo dashboard - o que antes era
    constante no config.py e so mudava com edicao de codigo e restart.

    Guardado como texto e convertido na leitura (backend/settings.py tem as
    definicoes: tipo, default, rotulo e ajuda). Uma linha por chave; chave
    que nao existe aqui cai no default da definicao.
    """

    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)


class LaunchObservation(Base):
    """Modo observacao do ramo de lancamento: registra token novo e acompanha
    o que ACONTECERIA, sem comprar nada.

    Existe para responder com dado, antes de arriscar banca, duas perguntas
    que hoje sao chute: qual a taxa-base de sucesso de um lancamento (de ~1.400
    por dia, quantos vao a algum lugar?) e quais metricas do momento zero
    separam os que sobem dos que morrem.

    As metricas comportamentais sao gravadas UMA VEZ, na descoberta - o valor
    de "bundlers seguravam 40% quando nasceu" e justamente ser do inicio. Ja
    preco e liquidez sao reamostrados ao longo do tempo em `amostras`.
    """

    __tablename__ = "launch_observations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    token_id: Mapped[int] = mapped_column(ForeignKey("tokens.id"), index=True, unique=True)
    descoberto_em: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    launched_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    idade_na_descoberta_h: Mapped[float | None] = mapped_column(Float, nullable=True)
    launchpad: Mapped[str | None] = mapped_column(String(64), nullable=True)
    # DE ONDE veio o token: "fabrica" = mangueira bruta dos logs do launchpad,
    # "curada" = lista que o proprio fomo.family monta. Medido: na mangueira
    # 0,7% fizeram 1,5x; na lista curada, 31% (n=16). Se a curadoria do site
    # vale isso, entender o filtro dela vale mais que inventar limiar.
    fonte: Mapped[str | None] = mapped_column(String(16), nullable=True, index=True)

    # retrato comportamental do nascimento
    bundlers_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    bundlers_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    insiders_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    insiders_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    snipers_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    dev_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    top10_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    security_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    holders_inicial: Mapped[int | None] = mapped_column(Integer, nullable=True)
    liquidez_inicial_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    # taxas pagas / volume na janela curta: e a medida direta de quanto custa
    # entrar cedo, que e o que decidiria a viabilidade do ramo.
    taxa_efetiva_pct: Mapped[float | None] = mapped_column(Float, nullable=True)

    preco_inicial_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    preco_pico_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    pico_em: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    preco_ultimo_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    atualizado_em: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    encerrada: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    amostras: Mapped[list | None] = mapped_column(JSON, nullable=True)  # [[ts_iso, preco], ...]

    # Segundo retrato, tirado quando as metricas JA EXISTEM. No minuto zero o
    # token tem 3 holders e top10 de 100% - nao ha bundler nem insider porque
    # nao houve negociacao ainda. Medido: bundlers_pct era 0 em 678 de 762
    # observacoes. E este retrato que serve de criterio, nao o do nascimento.
    metricas_maduras: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    metricas_maduras_em: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # PRIMEIRO retrato, dos minutos iniciais - e o unico que pode virar
    # criterio de COMPRA, porque o dos 30min chega depois do pico em 57% dos
    # casos que sobem. Medido em VELAS DE 1 MINUTO desde o nascimento, e nao
    # nos campos buyers15min/volume1h da Mobula: aqueles sao janelas relativas
    # ao INSTANTE DA CONSULTA, entao aos 30 minutos de vida eles descrevem os
    # minutos 15-30, depois da festa. Foi o que fez a mediana de
    # "compradores_15min" dar 0 tanto para quem fez 2x quanto para quem morreu.
    sinais_iniciais: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    sinais_iniciais_em: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # resultado final, calculado dos candles (nao da amostragem esparsa)
    pico_mult: Mapped[float | None] = mapped_column(Float, nullable=True)
    horas_ate_pico: Mapped[float | None] = mapped_column(Float, nullable=True)
