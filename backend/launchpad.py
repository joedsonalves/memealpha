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

from itertools import zip_longest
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


# Como cada fabrica chama o endereco do token recem-criado no log decodificado.
# Ordem importa: `asset` da Long.xyz vem junto de `poolOrHook` com o MESMO
# valor, entao qualquer um dos dois serve, mas manter a lista explicita evita
# capturar por engano um endereco que nao e o token (numeraire, launcher).
NOMES_DE_PARAMETRO_DO_TOKEN = ("token", "asset")


# networkId como o fomo.family usa na API propria (visto no trafego da pagina).
# Ethereum saiu e Polygon entrou no lugar (decisao do usuario, 15/09/2026): o
# gas da L1 come o trade neste tamanho de banca, e a rede so tinha 6 compras de
# baleia em toda a coleta. Este mapa TRADUZ o que o site manda - se o
# fomo.family nao servir Polygon, a linha nao inventa lancamento nenhum, so
# fica sem uso.
REDE_POR_NETWORK_ID = {
    4663: "robinhood",
    1399811149: "solana",
    56: "bnb",
    137: "polygon",
    8453: "base",
}


def tokens_em_alta(ctx) -> list[tuple[str, str, str]]:
    """[(chain, endereco, simbolo)] da lista curada pelo proprio fomo.family.

    A home chama `prod-api.fomo.family/proxy/trendingTokens` sozinha ao
    carregar, entao basta escutar a resposta - sem requisicao extra e sem
    lidar com o token de autenticacao, que a sessao do navegador ja carrega.

    Por que isso importa: a lista curada e a comparacao direta com a mangueira
    bruta dos logs da fabrica. Medido nas primeiras horas, na mangueira 0,7%
    dos lancamentos fizeram 1,5x; na amostra curada, 31% - se a curadoria vale
    isso, ela e um criterio melhor que qualquer limiar inventado. Amostras
    pequenas dos dois lados ainda; e o que esta sendo medido.
    """
    capturado: list[dict] = []

    def ao_responder(resposta):
        if "trendingTokens" not in resposta.url or capturado:
            return
        try:
            corpo = resposta.json()
        except Exception:
            return
        itens = (corpo or {}).get("responseObject")
        if isinstance(itens, list):
            capturado.extend(itens)

    page = ctx.new_page()
    try:
        page.on("response", ao_responder)
        page.goto(f"{config.FOMO_BASE_URL}/", wait_until="networkidle", timeout=30000)
        page.wait_for_timeout(3000)
    except Exception:
        return []
    finally:
        page.close()

    saida = []
    for item in capturado:
        token = (item or {}).get("token") or {}
        endereco = token.get("address")
        chain = REDE_POR_NETWORK_ID.get(token.get("networkId"))
        if endereco and chain:
            saida.append((chain, str(endereco).lower(), token.get("symbol")))
    return saida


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


def observar_lancamento(session: Session, token: Token, fonte: str = "fabrica") -> "LaunchObservation | None":
    """Cria a observacao de um token, com o retrato comportamental do inicio.

    Nao compra nada, nunca. Devolve None se a Mobula ainda nao conhece o token
    (comum nos primeiros segundos) - nesse caso vale tentar no proximo ciclo.
    """
    from .models import LaunchObservation

    ja = session.query(LaunchObservation).filter_by(token_id=token.id).one_or_none()
    if ja is not None:
        return ja

    # LimiteDeTaxa sobe de proposito: quem chama precisa saber que a cota
    # acabou, e nao registrar o token como "a Mobula ainda nao conhece".
    d = mobula.detalhes(token.chain, token.contract_address)
    if not d:
        return None

    nascimento = _para_naive_utc(d.get("createdAt"))
    agora = utcnow()
    # nome diferente de `fonte` de proposito: aquele e o parametro que diz se
    # o token veio da mangueira ou da lista curada; este e o metadata do
    # launchpad que a Mobula devolve. Ja se atropelaram uma vez.
    metadata_launchpad = d.get("sourceMetadata") or {}
    preco = d.get("priceUSD")

    obs = LaunchObservation(
        token_id=token.id,
        fonte=fonte,
        descoberto_em=agora,
        launched_at=nascimento,
        idade_na_descoberta_h=((agora - nascimento).total_seconds() / 3600) if nascimento else None,
        launchpad=metadata_launchpad.get("name") or d.get("source"),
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


def sinais_dos_primeiros_minutos(velas: list[dict], minutos: int = 5, inicio_ms: int | None = None) -> dict:
    """Sinal de vida dos primeiros minutos, a partir de velas de 1 minuto.

    Tudo e contado DESDE O NASCIMENTO, que e o que falta nos campos prontos da
    Mobula: `buyers15min` e `volume1hUSD` sao janelas relativas ao instante da
    consulta. Consultados aos 30 minutos de vida, eles falam dos minutos 15-30 -
    e a mediana de "compradores_15min" deu 0 tanto para quem fez 2x quanto para
    quem morreu, porque a essa altura ja tinha acabado.

    **As janelas sao recortadas pelo CARIMBO DE TEMPO de cada vela, nunca pela
    posicao dela na lista.** A Mobula devolve so os minutos que tiveram
    negociacao, e nao uma vela por minuto: na primeira coleta, tokens de 30
    minutos de vida voltaram com 1 ou 2 velas. Fatiar `velas[:5]` chamava de
    "os 5 primeiros minutos" um pedaco que podia cobrir meia hora, e fazia
    "minutos mudos" dar sempre zero - minuto sem negociacao nao vira vela, logo
    nao havia o que contar. Mesmo erro de sempre: numero plausivel no lugar de
    um erro.
    """
    # A vela da Mobula e um BALDE alinhado ao minuto: um token que nasce no
    # segundo 38 tem a vela do proprio nascimento comecando 38s ANTES dele.
    # Ancorar no instante exato do nascimento jogava essa vela para o indice
    # -1 e fazia "negociados" passar do tamanho da janela (6 de 5). O minuto
    # zero e o balde em que o contrato nasceu, nao o segundo em que nasceu.
    referencia = inicio_ms if inicio_ms is not None else velas[0].get("time")
    base_ms = (referencia // 60_000) * 60_000 if referencia is not None else None
    base = velas[0].get("close") or velas[0].get("open")
    saida = {"versao": 2, "n_velas": len(velas)}
    for janela in (1, 3, 5):
        limite = (base_ms + janela * 60_000) if base_ms is not None else None
        if limite is None:
            pedaco = []
        else:
            pedaco = [v for v in velas if v.get("time") is not None and v["time"] < limite]
        fechamentos = [v.get("close") for v in pedaco if v.get("close")]
        indices = {
            int((v["time"] - base_ms) // 60_000) for v in pedaco if (v.get("volume") or 0) > 0
        }
        # so conta minuto DENTRO da janela: fora dela nao e "negociado aqui"
        minutos_negociados = {i for i in indices if 0 <= i < janela}
        saida[f"vol_{janela}min_usd"] = sum((v.get("volume") or 0.0) for v in pedaco)
        saida[f"negociados_{janela}min"] = len(minutos_negociados)
        saida[f"mudos_{janela}min"] = max(0, janela - len(minutos_negociados))
        saida[f"mult_{janela}min"] = (max(fechamentos) / base) if (fechamentos and base) else None
    saida["preco_1a_vela_usd"] = base
    # As velas cruas ficam guardadas: sao poucas, e sem elas qualquer conserto
    # de conta como este precisaria gastar cota de novo para recalcular.
    saida["velas"] = [
        {"t": v.get("time"), "c": v.get("close"), "v": v.get("volume")}
        for v in velas[: minutos + 5]
    ]
    return saida


def atualizar_observacoes(session: Session, dias: float = 3.0, maximo: int = 25) -> int:
    """Avanca as observacoes abertas em tres etapas, e fecha na maturidade.

    0. **Retrato precoce** (aos `observacao_sinais_minutos`): velas de 1
       minuto desde o nascimento. E o UNICO retrato que pode virar criterio de
       compra - o dos 30 minutos chega depois do pico em 57% dos casos que
       sobem, entao usa-lo como gatilho seria comprar o fim do movimento.
    1. **Segundo retrato** (aos `observacao_metricas_minutos`): as metricas
       comportamentais so existem depois que houve negociacao. No minuto zero
       o token tem 3 holders e top10 de 100% - medido, bundlers ficou zerado
       em 678 de 762 observacoes feitas no nascimento. E ESTE retrato que
       serve de criterio de compra, nao o do nascimento.
    2. **Maturidade** (as `observacao_maturar_horas`): busca os candles UMA
       vez e calcula pico e tempo-ate-o-pico do caminho inteiro, com
       resolucao de minutos. Amostrar preco a cada ciclo nao escala - com
       762 observacoes abertas e 20 reamostradas por ciclo, cada token era
       revisitado a cada 38 ciclos, o que dava 2 pontos de preco por token.

    Retorna quantas foram tocadas.
    """
    from . import settings
    from .models import LaunchObservation

    idade_sinais = settings.get(session, "observacao_sinais_minutos")
    idade_sinais_maxima = settings.get(session, "observacao_sinais_idade_maxima_min")
    idade_metricas = settings.get(session, "observacao_metricas_minutos")
    maturar_horas = settings.get(session, "observacao_maturar_horas")
    limite_descarte = utcnow() - timedelta(days=dias)

    # A FILA TEM ORDEM DE PRIORIDADE, e ela importa mais do que parece: a cota
    # da Mobula é escassa e um ciclo só consegue algumas chamadas. Processando
    # da mais antiga para a mais nova, como era antes, o orçamento inteiro ia
    # para observações velhas e o token recém-nascido - que é o único que ainda
    # dá para fotografar nos primeiros minutos - nunca era alcançado.
    corte_jovem = utcnow() - timedelta(minutes=idade_sinais_maxima)
    jovens = (
        session.query(LaunchObservation)
        .filter(
            LaunchObservation.encerrada.is_(False),
            LaunchObservation.sinais_iniciais.is_(None),
            LaunchObservation.descoberto_em >= corte_jovem,
        )
        .order_by(LaunchObservation.descoberto_em.desc())
        .limit(maximo)
        .all()
    )
    resto = (
        session.query(LaunchObservation)
        .filter(
            LaunchObservation.encerrada.is_(False),
            LaunchObservation.id.notin_([o.id for o in jovens]) if jovens else True,
        )
        .order_by(LaunchObservation.descoberto_em)
        .limit(max(0, maximo - len(jovens)))
        .all()
    )
    abertas = jovens + resto

    tocadas = 0
    for obs in abertas:
        agora = utcnow()
        idade_h = (agora - obs.descoberto_em).total_seconds() / 3600
        token = session.query(Token).filter_by(id=obs.token_id).one()

        if obs.descoberto_em < limite_descarte:
            obs.encerrada = True
            session.commit()
            continue

        # 0) retrato precoce: o sinal de vida dos primeiros minutos.
        # A idade aqui e contada do NASCIMENTO, nao da descoberta - as velas
        # sao buscadas desde o nascimento, entao um token descoberto tarde
        # ainda devolve os primeiros minutos dele, se a Mobula ainda os tiver.
        nasceu = token.launched_at
        idade_real_min = ((agora - nasceu).total_seconds() / 60.0) if nasceu else idade_h * 60
        if obs.sinais_iniciais is None and idade_real_min >= idade_sinais:
            if nasceu is None:
                # sem nascimento on-chain nao da pra contar "desde o minuto
                # zero" - registrado como isso mesmo, e nao como volume zero.
                obs.sinais_iniciais = {"sem_nascimento": True}
                obs.sinais_iniciais_em = agora
                session.commit()
            elif idade_sinais_maxima > 0 and idade_real_min > idade_sinais_maxima:
                # velho demais para fotografar ao vivo. Marcado sem gastar
                # chamada, para a fila não travar em cima do passado - a
                # medição retroativa é trabalho do scripts.estudo_primeiros_minutos.
                obs.sinais_iniciais = {"tarde_demais": True, "idade_min": round(idade_real_min)}
                obs.sinais_iniciais_em = agora
                session.commit()
            else:
                try:
                    velas = mobula.ohlcv(
                        token.chain,
                        token.contract_address,
                        period="1m",
                        desde_ms=int(nasceu.replace(tzinfo=timezone.utc).timestamp() * 1000),
                        quantidade=int(idade_sinais) + 5,
                    )
                except mobula.LimiteDeTaxa:
                    return tocadas
                if velas:
                    obs.sinais_iniciais = sinais_dos_primeiros_minutos(
                        velas,
                        int(idade_sinais),
                        inicio_ms=int(nasceu.replace(tzinfo=timezone.utc).timestamp() * 1000),
                    )
                    obs.sinais_iniciais_em = agora
                    session.commit()
                    tocadas += 1
                    continue
                if idade_real_min > 120:
                    # duas horas sem vela nenhuma: ou nunca negociou, ou a
                    # Mobula nao guarda mais esse minuto. Marca e para de
                    # tentar - mas marca QUAL das duas coisas nao da pra saber.
                    obs.sinais_iniciais = {"sem_candle": True, "idade_min": round(idade_real_min)}
                    obs.sinais_iniciais_em = agora
                    session.commit()

        # 1) segundo retrato, quando as metricas ja se formaram
        if obs.metricas_maduras is None and idade_h * 60 >= idade_metricas:
            try:
                d = mobula.detalhes(token.chain, token.contract_address)
            except mobula.LimiteDeTaxa:
                # a cota acabou: PARA o lote. Insistir so queima tentativa, e
                # gravar o que nao veio seria inventar retrato vazio. As
                # observacoes ficam abertas e o proximo ciclo pega de onde
                # parou - "nao consegui ler" nunca vira "nao tem".
                return tocadas
            if d:
                obs.metricas_maduras = {
                    "bundlers_count": d.get("bundlersCount"),
                    "bundlers_pct": d.get("bundlersHoldingsPercentage"),
                    "insiders_count": d.get("insidersCount"),
                    "insiders_pct": d.get("insidersHoldingsPercentage"),
                    "snipers_count": d.get("snipersCount"),
                    "dev_pct": d.get("devHoldingsPercentage"),
                    "top10_pct": d.get("top10HoldingsPercentage"),
                    "holders": d.get("holdersCount"),
                    "liquidez_usd": d.get("liquidityUSD"),
                    "compradores_15min": d.get("buyers15min"),
                    "compradores_1h": d.get("buyers1h"),
                    "volume_1h_usd": d.get("volume1hUSD"),
                    "taxa_efetiva_pct": _taxa_efetiva_pct(d),
                    "preco_usd": d.get("priceUSD"),
                }
                obs.metricas_maduras_em = agora
                session.commit()
                tocadas += 1
            continue

        # 2) maturidade: uma chamada de candles resolve o caminho inteiro
        if idade_h >= maturar_horas:
            try:
                candles = mobula.ohlcv(
                    token.chain,
                    token.contract_address,
                    period="5m",
                    desde_ms=int(obs.descoberto_em.replace(tzinfo=timezone.utc).timestamp() * 1000),
                    quantidade=int(maturar_horas * 12) + 24,
                )
            except mobula.LimiteDeTaxa:
                # nao encerra a observacao: sem candles, encerrar gravaria
                # "sem resultado" num token que so nao pode ser lido agora.
                return tocadas
            fechamentos = [c for c in candles if c.get("close")]
            if fechamentos and obs.preco_inicial_usd:
                pico = max(fechamentos, key=lambda c: c["close"])
                obs.preco_pico_usd = pico["close"]
                obs.pico_em = agora
                obs.preco_ultimo_usd = fechamentos[-1]["close"]
                obs.pico_mult = pico["close"] / obs.preco_inicial_usd
                inicio_ms = fechamentos[0]["time"]
                obs.horas_ate_pico = (pico["time"] - inicio_ms) / 3_600_000
            obs.encerrada = True
            obs.atualizado_em = agora
            session.commit()
            tocadas += 1

    return tocadas


def rodar_observacao(session: Session, ctx, log=print) -> None:
    """Passo do ciclo: AVANCA as observacoes abertas e so entao descobre novas.

    NAO COMPRA NADA - e o ponto todo. Falha aqui nunca derruba o ciclo: e
    coleta de evidencia, nao operacao.

    **A ordem e deliberada e custou uma coleta parada para ser descoberta.**
    Antes era o contrario: descobrir primeiro, avancar depois. Cada token novo
    registrado custa uma chamada a Mobula, e a cota do plano gratuito da para
    poucas por minuto - entao o registro comia o orcamento inteiro do ciclo e o
    avanco nunca acontecia. O problema e que o retrato dos primeiros minutos e
    PERECIVEL: ou ele e tirado enquanto o token e novo, ou nao existe mais.
    Registrar mais um lancamento, ao contrario, pode esperar o proximo ciclo -
    nascem ~1.400 por dia.
    """
    from . import settings
    from .models import LaunchObservation

    if not settings.get(session, "observar_lancamentos"):
        return

    # 0) avanca o que ja esta aberto - retrato precoce primeiro de tudo
    try:
        atualizadas = atualizar_observacoes(
            session,
            dias=settings.get(session, "observacao_dias"),
            maximo=settings.get(session, "observacao_atualizar_por_ciclo"),
        )
    except Exception as exc:
        log(f"  [observacao] falha ao reamostrar: {exc}")
        atualizadas = 0

    # (fonte, chain, endereco, simbolo) - a fonte e o que permite comparar
    # depois "mangueira bruta" contra "lista curada" na MESMA rede.
    frescos = []

    # 1) lista curada pelo proprio fomo.family (cobre 5 redes, metade e Robinhood)
    try:
        frescos.extend(("curada", c, a, s_) for c, a, s_ in tokens_em_alta(ctx))
    except Exception as exc:
        log(f"  [observacao] lista curada indisponivel: {exc}")

    # 2) aba Bonding - tokens ainda na curva, sobretudo Solana
    try:
        frescos.extend(("curada", c, a, s_) for c, a, s_ in tokens_em_bonding(ctx))
    except Exception as exc:
        log(f"  [observacao] aba Bonding indisponivel: {exc}")

    # 2) fabricas da Robinhood Chain - onde esta a maior parte do movimento de
    # baleia do bot, e que a aba Bonding nao cobre.
    try:
        from . import blockscout

        explorer = blockscout.Explorer(ctx)
        try:
            # TODAS as fabricas, e intercaladas. Antes eram so as duas da Pons
            # V2, e isso enviesou a coleta inteira: de 1.334 lancamentos
            # observados, 1.211 eram Pons V2 - a fabrica que, em 5 dias,
            # produziu UM unico token que alguma baleia do top 50 comprou,
            # contra 4 da Long.xyz que nem era lida. Intercalar importa porque
            # a Pons V2 lanca ~1 por minuto e as outras bem menos: em ordem,
            # ela sozinha estouraria o teto do ciclo e as outras nunca
            # apareceriam.
            por_fabrica = []
            for fabrica in FABRICAS_ROBINHOOD:
                try:
                    por_fabrica.append(lancamentos_da_fabrica(explorer, fabrica, maximo=10))
                except Exception as exc:
                    log(f"  [observacao] fabrica {FABRICAS_ROBINHOOD[fabrica]} indisponivel: {exc}")
            for enderecos in zip_longest(*por_fabrica):
                for endereco in enderecos:
                    if endereco:
                        frescos.append(("fabrica", "robinhood", endereco, None))
        finally:
            explorer.close()
    except Exception as exc:
        log(f"  [observacao] fabricas da Robinhood indisponiveis: {exc}")

    teto_novos = settings.get(session, "observacao_novos_por_ciclo")
    registrados = 0
    for fonte, chain, address, simbolo in frescos:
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
            obs = observar_lancamento(session, token, fonte=fonte)
        except mobula.LimiteDeTaxa:
            log("  [observacao] cota da Mobula estourada - paro de registrar neste ciclo.")
            break
        except Exception:
            continue
        if obs is not None:
            registrados += 1
            idade = f"{obs.idade_na_descoberta_h:.1f}h" if obs.idade_na_descoberta_h is not None else "?"
            log(
                f"  [observacao] [{fonte}] {simbolo or address[:10]} ({chain}) idade={idade} "
                f"bundlers={obs.bundlers_pct if obs.bundlers_pct is None else round(obs.bundlers_pct)}% "
                f"taxa={obs.taxa_efetiva_pct if obs.taxa_efetiva_pct is None else round(obs.taxa_efetiva_pct, 2)}%"
            )

    abertas = session.query(LaunchObservation).filter(LaunchObservation.encerrada.is_(False)).count()
    if registrados or atualizadas:
        log(f"  [observacao] {registrados} novos, {atualizadas} reamostrados, {abertas} em acompanhamento.")


# --- Projeto listado -------------------------------------------------------


def eh_projeto_listado(session: Session, token: Token, revalidar_horas: float = 24.0) -> bool:
    """Token com rank de mercado e/ou listagem em exchange centralizada.

    Serve de indicador de "projeto de verdade" em vez de memecoin recem-saida
    da curva, e MUDA A ESTRATEGIA DE SAIDA daquele trade (ver ADR 029).

    A distincao e limpa na Mobula: LINK tem rank 17 e 5 exchanges, SOL tem
    rank 6, e o FLYBRAIN - memecoin de 4 dias - tem rank nulo e nenhuma
    exchange.

    **Ressalva honesta:** isto e a base agregada da Mobula, nao a CoinMarketCap
    literalmente. Correlaciona fortemente (quem tem rank e CEX esta na CMC),
    mas se um dia for preciso o veredito exato da CMC, ai sim entra a API
    deles, que pede chave propria.

    O resultado fica em cache no token e so e revalidado depois de
    `revalidar_horas` - listagem muda de mes em mes, nao de minuto em minuto.
    """
    recente = (
        token.listado_checado_em is not None
        and (utcnow() - token.listado_checado_em).total_seconds() < revalidar_horas * 3600
    )
    if recente and token.projeto_listado is not None:
        return bool(token.projeto_listado)

    resumo = mobula.resumo_do_token(token.chain, token.contract_address)
    if resumo is None:
        # nao saber nao vira "sim": mantem o que havia e nao promove o token
        return bool(token.projeto_listado)

    rank = resumo.get("rank")
    cexs = resumo.get("cexs") or 0
    token.listado_rank = rank
    token.listado_cexs = cexs
    token.projeto_listado = bool(rank) or cexs > 0
    token.listado_checado_em = utcnow()
    session.commit()
    return bool(token.projeto_listado)


def lancamentos_da_fabrica(explorer, fabrica: str, maximo: int = 30) -> list[str]:
    """Enderecos de token recem-lancados por uma fabrica, lendo os LOGS dela.

    Os logs vem decodificados pelo explorer e trazem o endereco do contrato
    novo num parametro - uma requisicao cobre dezenas de lancamentos de uma
    vez. E o caminho barato: ler a transacao de cada lancamento para achar o
    `created_contract` custaria uma requisicao por token, num explorer que
    limita taxa, com cerca de um lancamento por minuto.

    **Cada fabrica batiza esse parametro do jeito dela**, e assumir um nome so
    faz a fabrica inteira sumir em silencio: a Pons chama de `token`, a
    Long.xyz emite `LaunchCreated(...)` e chama de `asset`. Como o codigo so
    procurava `token`, a Long.xyz devolvia zero lancamento desde sempre - e ela
    e a fabrica que mais produziu token que baleia do top 50 comprou (4,
    contra 1 da Pons V2, que era a unica sendo lida de verdade).

    Mais recente primeiro; lista vazia se nao der pra ler.
    """
    resposta = explorer.get(f"/api/v2/addresses/{fabrica}/logs")
    itens = (resposta or {}).get("items") or []

    enderecos: list[str] = []
    for log in itens:
        if not isinstance(log, dict):
            continue
        decodificado = log.get("decoded") or {}
        por_nome = {
            p.get("name"): p.get("value")
            for p in (decodificado.get("parameters") or [])
            if isinstance(p, dict)
        }
        bruto = next((por_nome[n] for n in NOMES_DE_PARAMETRO_DO_TOKEN if por_nome.get(n)), None)
        if not bruto:
            continue
        endereco = str(bruto).lower()
        if endereco not in enderecos:
            enderecos.append(endereco)
        if len(enderecos) >= maximo:
            break
    return enderecos
