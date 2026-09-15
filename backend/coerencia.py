"""Checagem de coerência entre as configurações.

Cada parâmetro sozinho pode estar num valor razoável e o conjunto continuar
sem sentido - take-profit baixo anulando o trailing, entrada menor que o
mínimo, teto que nunca morde. O código aceita tudo isso e não reclama; aqui
é onde a combinação é olhada.

**Avisa, nunca bloqueia.** Travar a configuração do usuário na marra é pior
do que deixá-lo ver o efeito - e várias dessas combinações podem ser
deliberadas. Cada aviso diz o que acontece na prática, não o que "deveria
ser".
"""

from sqlalchemy.orm import Session

from . import config, settings, simulation

# nivel: "erro" (quase certamente nao e o que se quer), "atencao" (depende da
# intencao), "nota" (so informa uma consequencia)
NIVEIS = ("erro", "atencao", "nota")


def verificar(session: Session) -> list[dict]:
    """[{nivel, titulo, detalhe}] - vazio quando nada destoa."""
    v = settings.todos(session)
    avisos: list[dict] = []

    def aviso(nivel, titulo, detalhe):
        avisos.append({"nivel": nivel, "titulo": titulo, "detalhe": detalhe})

    banca = simulation.get_fictitious_wallet(session)
    caixa = banca.cash_usd
    reserva_usd = v["banca_inicial_usd"] * v["reserva_caixa_pct"]
    utilizavel = max(0.0, caixa - reserva_usd)
    entrada = utilizavel * v["stake_pct_banca"]

    # --- o bot consegue comprar? ---
    if entrada < v["stake_minimo_usd"]:
        aviso(
            "erro",
            "A entrada normal não alcança o mínimo - o bot não compra",
            f"entrada = {v['stake_pct_banca']:.0%} de ${utilizavel:,.2f} = ${entrada:,.2f}, "
            f"abaixo do mínimo de ${v['stake_minimo_usd']:,.2f}. Só sinal convicto compraria "
            f"(ele dobra e usa a reserva). Baixe o mínimo ou suba a %.",
        )

    # --- take-profit anulando o trailing ---
    if v["take_profit_pct"] > 0 and v["trailing_stop_pct"] > 0:
        aviso(
            "atencao",
            "Take-profit anula o trailing na prática",
            f"o take-profit fecha em +{v['take_profit_pct']:.0%} a qualquer momento, enquanto o "
            f"trailing só pode vender depois de {v['trailing_carencia_horas']:g}h. Todo token que "
            f"suba além disso é cortado antes de o trailing agir - o trailing vira só um piso, "
            f"não o mecanismo de deixar o ganhador correr. Para que ele funcione como desenhado, "
            f"take-profit em 0.",
        )

    # --- nada fecha a posicao ---
    fecha = [
        v["vender_apos_n_vendas"] > 0,
        v["take_profit_pct"] > 0,
        v["stop_loss_pct"] < 0,
        v["time_stop_horas"] > 0,
        v["trailing_stop_pct"] > 0,
    ]
    if not any(fecha):
        aviso("erro", "Nenhuma regra fecha posição", "sem saída por baleia, take-profit, stop, time-stop ou trailing.")

    # --- janela sem protecao ---
    if v["stop_loss_pct"] == 0 and v["trailing_stop_pct"] > 0 and v["trailing_carencia_horas"] > 0:
        aviso(
            "nota",
            f"As primeiras {v['trailing_carencia_horas']:g}h de cada posição ficam sem proteção de preço",
            "sem stop-loss e com o trailing em carência, só a venda da baleia fecha a posição "
            "nesse período. É o desenho escolhido - mas uma queda forte no início não é cortada.",
        )

    # --- conviccao ---
    if v["conviccao_min_baleias"] <= v["min_baleias"]:
        aviso(
            "erro",
            "Todo sinal vira convicto",
            f"'baleias para ampliar' ({v['conviccao_min_baleias']}) não é maior que 'baleias para "
            f"comprar' ({v['min_baleias']}) - o multiplicador deixa de distinguir qualquer coisa.",
        )

    # --- reserva ---
    if v["reserva_caixa_pct"] >= 1.0:
        aviso("erro", "Reserva de 100% ou mais", "nenhum sinal normal consegue comprar.")

    # --- teto inerte ---
    if v["stake_teto_usd"] > 0 and v["stake_teto_usd"] > caixa:
        aviso(
            "nota",
            "O teto de entrada não morde neste tamanho de banca",
            f"teto de ${v['stake_teto_usd']:,.2f} com caixa de ${caixa:,.2f} - quem limita a "
            f"entrada é a % e o caixa. Volta a valer se a banca crescer.",
        )

    # --- cobertura do top N ---
    if v["perfis_por_ciclo"] < v["top_n_baleias"]:
        aviso(
            "atencao",
            "Parte do top N quase nunca é lida",
            f"o sinal conta baleia até o rank {v['top_n_baleias']}, mas só {v['perfis_por_ciclo']} "
            f"perfis são lidos por ciclo, priorizando os melhores ranks. As últimas posições do "
            f"top N ficam desatualizadas e na prática não geram sinal.",
        )

    # --- atrito ---
    if entrada > 0:
        atrito = (v["gas_usd_por_transacao"] * 2 / entrada) + 2 * config.SIMULATED_FEE_PCT
        nivel = "atencao" if atrito > 0.05 else "nota"
        aviso(
            nivel,
            f"Atrito de {atrito:.1%} por trade neste tamanho de entrada",
            f"gás de ${v['gas_usd_por_transacao']:.2f} na ida e na volta sobre ${entrada:,.2f}, "
            f"mais {config.SIMULATED_FEE_PCT:.1%} de DEX em cada perna. É o que a estratégia "
            f"precisa vencer antes de qualquer lucro.",
        )

    # --- categoria de projeto listado ---
    if v["listado_categoria_ativa"]:
        if v["listado_ignora_saida_de_baleia"]:
            aviso(
                "nota",
                "Projeto listado nunca vende no prejuízo",
                f"sem stop-loss, sem time-stop e ignorando a baleia, só o patamar de "
                f"+{v['listado_patamar_pct']:.0%} destrava alguma saída. Um token listado que caia "
                f"90% fica em carteira indefinidamente.",
            )

    # --- categoria de lancamento (ADR 032) ---
    if v["lancamento_comprar"]:
        stake = v["lancamento_stake_usd"]
        atrito = (2 * v["gas_usd_por_transacao"] / stake + 2 * config.SIMULATED_FEE_PCT) if stake > 0 else 0
        if atrito >= 0.05:
            aviso(
                "atencao",
                "Atrito alto no stake de lançamento",
                f"com stake de ${stake:,.2f}, o gás nas duas pernas mais {config.SIMULATED_FEE_PCT:.1%} "
                f"de DEX em cada uma somam {atrito:.1%} - é o que o lançamento precisa subir só para "
                f"empatar. Stake maior dilui o gás, mas aumenta o que se perde por bilhete.",
            )
        if v["lancamento_stop_loss_pct"] == 0 and v["lancamento_time_stop_horas"] == 0:
            aviso(
                "erro",
                "Posição de lançamento sem saída nenhuma abaixo do patamar",
                f"sem stop-loss e sem time-stop, só o patamar de +{v['lancamento_patamar_pct']:.0%} "
                f"fecha uma posição desta categoria. Medido: de 909 lançamentos com pico medido, "
                f"NENHUM chegou a 31x - na prática a posição fica aberta até o token virar pó. É a "
                f"regra como foi enunciada; ligar um dos dois é a forma de limitar a perda.",
            )
        if v["lancamento_min_holders"] > 0 and 0 < v["lancamento_idade_maxima_min"] <= 30:
            aviso(
                "atencao",
                "Holders mínimos + idade máxima curta quase zeram as compras",
                f"o retrato com holders só é tirado aos {v['observacao_metricas_minutos']:g} minutos, "
                f"e o filtro de idade corta em {v['lancamento_idade_maxima_min']:g}. Enquanto o "
                f"retrato não existe, o candidato é descartado por 'holders desconhecidos' - os dois "
                f"filtros juntos se cancelam.",
            )
        if v["lancamento_scam_gate_bloqueia"]:
            aviso(
                "nota",
                "Scam Gate pode barrar lançamento por concentração estrutural",
                f"acima de {config.SCAM_GATE_MIN_TOKEN_AGE_HOURS}h de vida o gate lê holders de "
                f"verdade, e token recém-nascido tem o top 10 com ~100% do supply - o que é como a "
                f"fábrica emite, não sinal de fraude. A checagem roda e fica registrada de qualquer "
                f"jeito; este campo decide só se o BLOCKED impede a compra.",
            )

    # --- pesquisa ---
    if not v["pesquisa_portfolio_ativa"] and not v["pesquisa_sniping_ativa"]:
        aviso(
            "nota",
            "Pesquisa por IA desligada",
            "as automáticas estão desligadas; os botões de rodada manual continuam funcionando.",
        )

    ordem = {n: i for i, n in enumerate(NIVEIS)}
    avisos.sort(key=lambda a: ordem.get(a["nivel"], 9))
    return avisos
