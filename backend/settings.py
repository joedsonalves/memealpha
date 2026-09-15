"""Configuracao editavel em runtime (tabela `settings`), em vez de constante
no config.py.

Antes, mudar "quantas baleias disparam a compra" era editar codigo e
reiniciar os dois processos. Aqui cada parametro tem UMA definicao - tipo,
default, rotulo, ajuda, grupo - e disso sai tudo: a leitura tipada no
backend, o formulario do dashboard e a validacao. Adicionar um botao novo de
configuracao e acrescentar uma linha em DEFINICOES, nada mais.

Regra pratica: leia sempre no momento do uso (`settings.get(session, ...)`),
nunca guarde o valor em variavel de modulo - o usuario pode mudar o numero
no dashboard no meio de um ciclo e a intencao e que valha no ciclo seguinte.
"""

from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session

from . import config
from .models import Setting


# A qual ESTRATEGIA cada grupo de configuracao pertence. Existe porque com duas
# categorias comprando a mesma banca, "Take-profit" e "Patamar antes de
# proteger" aparecem na mesma tela e parecem a mesma coisa - e nao sao: uma vale
# para o trade de baleia e a outra para o lancamento. Errar qual e qual custa
# dinheiro, entao a separacao e explicita aqui e o dashboard desenha por ela.
SECAO_POR_GRUPO = {
    "Compra (sinal de baleia)": "Estratégia 1 — sinal de baleia",
    "Stake (sinal de baleia)": "Estratégia 1 — sinal de baleia",
    "Venda (token comum)": "Estratégia 1 — sinal de baleia",
    "Projeto listado": "Estratégia 1 — sinal de baleia",
    "Compra (lançamento)": "Estratégia 2 — lançamento",
    "Venda (lançamento)": "Estratégia 2 — lançamento",
    "Observação de lançamentos (não compra)": "Estratégia 2 — lançamento",
}
SECAO_PADRAO = "Geral — vale para as duas"


def secao_do_grupo(grupo: str) -> str:
    return SECAO_POR_GRUPO.get(grupo, SECAO_PADRAO)


@dataclass(frozen=True)
class Definicao:
    key: str
    tipo: str  # "int" | "float" | "bool" | "pct" | "str"
    default: Any
    rotulo: str
    ajuda: str
    grupo: str


# pct = porcentagem: o usuario digita 5 e o codigo recebe 0.05. Ninguem
# precisa lembrar de dividir por 100 no lugar errado.
DEFINICOES: list[Definicao] = [
    # --- Sinal de compra ---
    Definicao("top_n_baleias", "int", 30, "Top N do leaderboard",
              "Só carteiras dentro deste ranking contam como baleia.", "Compra (sinal de baleia)"),
    Definicao("min_baleias", "int", 2, "Baleias para comprar",
              "Quantas baleias distintas do top N comprando o mesmo token disparam a compra.", "Compra (sinal de baleia)"),
    Definicao("janela_sinal_horas", "float", 6.0, "Janela do sinal (horas)",
              "As compras das baleias precisam ter sido vistas dentro desta janela para contarem juntas.", "Compra (sinal de baleia)"),
    Definicao("compra_minima_baleia_usd", "float", 500.0, "Compra mínima da baleia (US$)",
              "Compra de baleia abaixo disto não conta como sinal - poeira de $3 não é convicção. "
              "0 aceita qualquer valor.", "Compra (sinal de baleia)"),
    Definicao("exigir_baleia_ainda_dentro", "bool", True, "Exigir que a baleia ainda esteja dentro",
              "Só conta a baleia se a última ação dela NAQUELE token for uma compra. Sem isto o bot "
              "entra atrás de quem já começou a vender.", "Compra (sinal de baleia)"),
    Definicao("idade_maxima_token_horas", "float", 0.0, "Idade máxima do token (horas)",
              "Não compra token mais velho que isto. Vem DESLIGADO (0) de propósito: medido em "
              "13/09, nenhum dos 20 tokens que as baleias do top 50 compraram em 48h tinha menos "
              "de 7 dias, e a mediana era 44 dias. As baleias deste leaderboard não operam "
              "lançamento - ligar este filtro pararia o bot. Só faz sentido se a estratégia mudar "
              "para caçar token novo. Idade desconhecida bloqueia a compra quando ligado.", "Compra (sinal de baleia)"),
    Definicao("max_posicoes_abertas", "int", 20, "Máximo de posições abertas",
              "Trava de risco: 0 desliga o limite. Impede a banca inteira virar 50 posições minúsculas.", "Compra (sinal de baleia)"),

    # --- Tamanho da entrada ---
    Definicao("stake_pct_banca", "pct", 0.05, "Stake: % da banca",
              "Percentual do caixa livre por entrada. Encolhe sozinho quando a banca cai.", "Stake (sinal de baleia)"),
    Definicao("stake_teto_usd", "float", 500.0, "Stake: teto em US$",
              "Teto por entrada, em dólar. 0 remove o teto.", "Stake (sinal de baleia)"),
    Definicao("gas_usd_por_transacao", "float", 0.05, "Gás por transação (US$)",
              "Custo de rede por operação, cobrado na compra E na venda. Medido na Robinhood Chain "
              "em 14/09: o gás custa US$ 1,65e-7 por unidade, e um swap típico usa 150-250 mil "
              "unidades, dando US$ 0,025 a 0,04. Com banca pequena isto pesa: em trade de $5, ida "
              "e volta come 2%.", "Stake (sinal de baleia)"),
    Definicao("stake_minimo_usd", "float", 10.0, "Stake: mínimo em US$",
              "Abaixo disto não vale a pena entrar - o sinal é registrado mas não compra.", "Stake (sinal de baleia)"),
    Definicao("reserva_caixa_pct", "pct", 0.20, "Reserva de caixa (%)",
              "Percentual da banca inicial que os sinais normais não podem gastar. Garante bala "
              "para quando um sinal forte aparecer com o caixa já comprometido. 0 desliga.", "Stake (sinal de baleia)"),
    Definicao("reserva_liberada_na_conviccao", "bool", True, "Sinal convicto usa a reserva",
              "Ligado: só um sinal convicto encosta na reserva - que é o motivo dela existir. "
              "Desligado: a reserva vira piso duro e nada a atravessa.", "Stake (sinal de baleia)"),
    Definicao("conviccao_min_baleias", "int", 3, "Convicção: baleias para ampliar",
              "A partir deste número de baleias no mesmo sinal, a entrada usa o multiplicador "
              "abaixo. Sempre acima de 'Baleias para comprar', senão todo sinal vira convicto.", "Stake (sinal de baleia)"),
    Definicao("stake_multiplicador_conviccao", "float", 2.0, "Convicção: multiplicador",
              "Quanto a entrada cresce num sinal convicto (2 = dobra). Multiplica a % e o teto; "
              "o limite de liquidez do pool não é multiplicado. 1 desliga.", "Stake (sinal de baleia)"),

    # --- Saida ---
    Definicao("vender_apos_n_vendas", "int", 1, "Vender após N baleias venderem",
              "Quantas das baleias que originaram a posição precisam vender para o bot sair. "
              "1 = sai com a primeira. Vale também para projeto listado, a menos que o grupo "
              "'Projeto listado' esteja mandando ignorar a baleia.", "Venda (token comum)"),
    Definicao("take_profit_pct", "pct", 30.0, "Take-profit (%)",
              "Realiza o lucro neste patamar. 3000 = +3000%. 0 desliga.", "Venda (token comum)"),
    Definicao("stop_loss_pct", "pct", 0.0, "Stop-loss (%)",
              "Perda máxima antes de sair. 0 = desligado (é o padrão desta estratégia).", "Venda (token comum)"),
    Definicao("time_stop_horas", "float", 0.0, "Time-stop (horas)",
              "Fecha a posição depois deste tempo, independente de preço. 0 = desligado. NÃO se aplica a projeto listado.", "Venda (token comum)"),
    Definicao("trailing_stop_pct", "pct", 0.30, "Trailing stop (%)",
              "Vende se o preço cair esta % abaixo do MAIOR preço visto desde a entrada. É o que "
              "deixa o ganhador correr sem devolver tudo. 0 = desligado.", "Venda (token comum)"),
    Definicao("trailing_carencia_horas", "float", 7.0, "Carência do trailing (horas)",
              "Tempo mínimo de permanência antes do trailing poder vender. Existe porque a subida "
              "vem com solavancos: no FLYBRAIN o topo foi só na 7,3ª hora, e um trailing ativo "
              "desde o início venderia num tropeço do caminho. O pico continua sendo medido "
              "durante a carência.", "Venda (token comum)"),

    # --- Categoria: projeto listado (CoinMarketCap) ---
    Definicao("listado_categoria_ativa", "bool", True, "Categoria projeto listado",
              "Token com rank de mercado / listado em exchange sai da lógica de curto prazo e passa "
              "a ser segurado até o patamar abaixo. ENQUANTO LIGADO, nenhuma regra do grupo "
              "'Venda (token comum)' vale para esses tokens - nem take-profit, nem stop-loss, nem "
              "trailing, nem time-stop. Desligado, eles voltam a seguir as regras normais.", "Projeto listado"),
    Definicao("listado_patamar_pct", "pct", 10.0, "Patamar para começar a proteger (%)",
              "Até aqui a posição é segurada sem trailing, sem take-profit e sem time-stop. "
              "1000 = +1000%.", "Projeto listado"),
    Definicao("listado_trailing_pontos", "float", 50.0, "Recuo tolerado depois do patamar (pontos)",
              "Depois do patamar, fecha quando o GANHO cair este tanto de PONTOS abaixo do pico. "
              "Ex.: pico em +1060% com 50 pontos fecha em +1010%. Atenção: em preço isso é só "
              "-4,3% nesse nível, e menos ainda quanto maior o ganho.", "Projeto listado"),
    Definicao("listado_ignora_saida_de_baleia", "bool", True, "Ignorar a saída da baleia",
              "Ligado: em projeto listado a tese é o projeto, não a baleia - a venda dela não fecha "
              "a posição. Desligado: a saída da baleia vale como em qualquer outro trade.", "Projeto listado"),

    # --- Categoria: compra de lancamento (ADR 032) ---
    # Esta categoria NAO herda nada do grupo "Venda (token comum)". Ela existe
    # porque o alvo dela e outro: o FLYBRAIN fez +380.000% de ATH sem nunca
    # entrar em CoinMarketCap, e a regra de projeto listado (patamar de +1000%
    # com recuo de 50 pontos) fecharia um bicho desses no primeiro solavanco.
    Definicao("lancamento_comprar", "bool", False, "Comprar lançamentos",
              "Liga a compra da categoria de lançamento. DESLIGADO por padrão: medido em 909 "
              "lançamentos com pico medido, o maior foi 15,21x e NENHUM chegou aos +3000% do "
              "patamar - com a amostra que existe hoje, esta categoria compra bilhete de loteria. "
              "A amostra é enviesada (91% da Pons V2, a fábrica que quase nunca produz token que "
              "alguém queira comprar), então o número não condena a tese - mas ligar isto sem "
              "stake pequeno é queimar banca.", "Compra (lançamento)"),
    Definicao("lancamento_fonte", "str", "curada", "Fonte aceita",
              "curada = só a lista que o próprio fomo.family monta; fabrica = a mangueira bruta "
              "dos logs do launchpad; ambas = as duas. Medido na MESMA rede: a curada dobra a taxa "
              "de ≥1,5x (4,6% → 14,4%).", "Compra (lançamento)"),
    Definicao("lancamento_redes", "str", "", "Redes aceitas",
              "Lista separada por vírgula (ex.: solana,robinhood). Vazio = todas as observadas. "
              "Medido: na amostra curada, solana fez 47,1% de ≥1,5x contra 14,4% da robinhood - "
              "com n=17, que é pouco para decidir.", "Compra (lançamento)"),
    Definicao("lancamento_launchpads", "str", "", "Launchpads aceitos",
              "Lista separada por vírgula, casada por trecho do nome (ex.: Long,NOXA). Vazio = "
              "todos. Existe porque o cruzamento com as compras de baleia sugere que a fábrica "
              "importa mais que a rede - mas está apoiado em 12 tokens com launchpad conhecido de "
              "345 comprados por baleia, então é hipótese, não medida.", "Compra (lançamento)"),
    Definicao("lancamento_idade_maxima_min", "float", 30.0, "Idade máxima na compra (min)",
              "Não compra lançamento mais velho que isto. Medido: dos 76 que fizeram ≥1,5x, o pico "
              "mediano foi aos 20 minutos e 57% já tinham topado antes dos 30. Entrar depois disso "
              "é comprar o fim do movimento.", "Compra (lançamento)"),
    Definicao("lancamento_min_holders", "int", 0, "Holders mínimos",
              "0 desliga. É o critério que MAIS discrimina (quem fez 2x tinha 86 holders aos 30min; "
              "quem não fez, 2) e ao mesmo tempo o que chega mais tarde - exigir holders empurra a "
              "compra para depois do pico. Ligar isto e a idade máxima juntos, com valores "
              "apertados, provavelmente zera as compras.", "Compra (lançamento)"),
    Definicao("lancamento_stake_usd", "float", 1.0, "Stake por lançamento (US$)",
              "Valor FIXO em dólar, exclusivo desta categoria - não é % da banca. É aposta de "
              "loteria: muitas entradas pequenas e iguais, porque o retorno vem de 1 em mil. "
              "Atenção ao atrito: com gás de $0,05 por perna mais 1% de DEX, um stake de $1 "
              "precisa subir ~11% só para empatar.", "Compra (lançamento)"),
    Definicao("lancamento_max_posicoes", "int", 10, "Máximo de posições de lançamento",
              "Trava de risco só desta categoria, contada separada do teto geral. 0 desliga.", "Compra (lançamento)"),
    Definicao("lancamento_max_por_dia", "int", 20, "Máximo de compras por dia",
              "Teto diário de entradas novas. Nascem ~1.400 lançamentos por dia; sem isto a banca "
              "vira pó em horas. 0 desliga.", "Compra (lançamento)"),
    Definicao("lancamento_scam_gate_bloqueia", "bool", True, "Scam Gate bloqueia a compra",
              "A checagem anti-scam SEMPRE roda e sempre fica registrada - isso é regra do projeto. "
              "Este campo decide só o que fazer com o veredito BLOCKED. Ligado (padrão) é o "
              "comportamento honesto; saiba que lançamento com poucas horas cai em "
              "INSUFFICIENT_HISTORY (vira SUSPECT, que não bloqueia) e que, quando o histórico "
              "existe, o top 10 de um token recém-nascido concentra ~100% do supply - o que é "
              "estrutural da fábrica, não sinal de fraude.", "Compra (lançamento)"),

    # --- Categoria: venda do lancamento (a regra dos +3000%) ---
    Definicao("lancamento_patamar_pct", "pct", 30.0, "Patamar antes de proteger (%)",
              "Até aqui NADA fecha a posição: nem trailing, nem take-profit, nem saída de baleia. "
              "3000 = +3000% (31x). O número é do usuário e mira o caso FLYBRAIN, que fez +380.000% "
              "de ATH sem entrar em CoinMarketCap.", "Venda (lançamento)"),
    Definicao("lancamento_devolucao_pct", "pct", 0.50, "Devolução tolerada do excedente (%)",
              "Depois do patamar, fecha quando o ganho devolver esta fatia do que foi ganho ACIMA "
              "do patamar. Ex. com patamar 3000 e devolução 50%: pico em +5000% fecha em +4000%; "
              "pico em +10000% fecha em +6500%. Note que em PREÇO a folga cresce com o movimento "
              "(-19,6% no primeiro caso, -34,7% no segundo) - é o oposto do recuo em pontos do "
              "projeto listado, e foi escolha explícita.", "Venda (lançamento)"),
    Definicao("lancamento_stop_loss_pct", "pct", 0.0, "Stop-loss do lançamento (%)",
              "0 = desligado, que é a regra como foi enunciada. Saiba o que isso significa: como o "
              "patamar quase nunca é atingido, sem stop-loss e sem time-stop a posição de "
              "lançamento não tem NENHUMA saída - ela fica aberta até o token virar pó.", "Venda (lançamento)"),
    Definicao("lancamento_time_stop_horas", "float", 0.0, "Time-stop do lançamento (horas)",
              "0 = desligado. Se ligado, fecha a posição depois deste tempo independente de preço. "
              "Medido: o lançamento mediano da Pons V2 tem 1,4 hora de negociação e depois "
              "simplesmente para de existir - mas o FLYBRAIN só fez o topo na 7,9ª hora, e com "
              "candles de 1 minuto ainda havia 273x pela frente uma hora depois do lançamento.", "Venda (lançamento)"),

    # --- Banca ---
    Definicao("banca_inicial_usd", "float", float(config.FICTITIOUS_STARTING_CASH_USD), "Banca inicial (US$)",
              "Valor usado quando a banca é zerada. Não altera o caixa atual sozinho.", "Banca"),

    # --- Pesquisa por IA (Claude Code) ---
    Definicao("pesquisa_portfolio_ativa", "bool", False, "Pesquisa de portfólio automática",
              "Análise periódica dos tokens em posição aberta. Hoje é só consultiva: não compra nem vende sozinha.", "Pesquisa IA"),
    Definicao("pesquisa_sniping_ativa", "bool", False, "Caça de sniping automática",
              "Busca periódica por lançamentos candidatos. Também consultiva - só lista candidatos.", "Pesquisa IA"),
    Definicao("pesquisa_intervalo_horas", "float", 24.0, "Intervalo entre pesquisas (horas)",
              "Vale para as duas pesquisas automáticas acima.", "Pesquisa IA"),
    Definicao("pesquisa_teto_usd", "float", config.CLAUDE_MAX_BUDGET_USD, "Teto de custo por pesquisa (US$)",
              "Limite de gasto por chamada do Claude Code.", "Pesquisa IA"),

    # --- Coleta ---
    Definicao("perfis_por_ciclo", "int", 30, "Perfis lidos por ciclo",
              "Quantas carteiras do top N o bot visita por ciclo. Mais = sinal mais fresco, ciclo mais lento.", "Coleta"),
    Definicao("perfil_idade_minutos", "float", 20.0, "Idade mínima para revisitar (min)",
              "Não revisita um perfil lido há menos que isto.", "Coleta"),

    # --- Observacao de lancamentos (nao compra nada) ---
    Definicao("observar_lancamentos", "bool", True, "Observar lançamentos",
              "Registra token recém-lançado e acompanha o preço SEM COMPRAR, para medir a taxa-base "
              "de sucesso e descobrir que métricas do minuto zero separam quem sobe de quem morre.", "Observação de lançamentos (não compra)"),
    Definicao("observacao_novos_por_ciclo", "int", 8, "Novos lançamentos por ciclo",
              "Teto de tokens novos registrados por ciclo. Nascem ~1.400 por dia; observar todos "
              "custaria mais do que vale.", "Observação de lançamentos (não compra)"),
    Definicao("observacao_atualizar_por_ciclo", "int", 20, "Observações reamostradas por ciclo",
              "Quantas observações abertas têm o preço atualizado a cada ciclo.", "Observação de lançamentos (não compra)"),
    Definicao("observacao_sinais_minutos", "float", 5.0, "Idade do retrato precoce (min)",
              "Idade em que o bot busca as velas de 1 MINUTO desde o nascimento e grava o sinal de "
              "vida dos primeiros minutos: volume em 1/3/5 min, quantos minutos não tiveram "
              "negociação nenhuma, e quanto o preço andou. É o único retrato que pode virar "
              "critério de compra - o dos 30 minutos chega depois do pico em 57% dos casos que "
              "sobem. Custa uma chamada por observação.", "Observação de lançamentos (não compra)"),
    Definicao("observacao_sinais_idade_maxima_min", "float", 60.0, "Idade limite do retrato precoce (min)",
              "Acima desta idade o retrato precoce nem é tentado - fica marcado como 'tarde demais', "
              "SEM gastar chamada. Existe porque a cota da Mobula é escassa e a fila de observações "
              "é processada da mais antiga para a mais nova: sem este corte, o orçamento inteiro do "
              "ciclo ia para tokens velhos, e os recém-nascidos - que são o motivo do retrato - "
              "nunca chegavam a ser lidos. A medição retroativa continua possível pelo "
              "scripts.estudo_primeiros_minutos.", "Observação de lançamentos (não compra)"),
    Definicao("observacao_metricas_minutos", "float", 30.0, "Idade do 2º retrato (min)",
              "Quando tirar o retrato comportamental que vale como critério. No minuto zero o token "
              "tem 3 holders e top 10 de 100% - bundler e insider ainda não existem porque ninguém "
              "negociou. Medido: bundlers zerado em 89% das observações feitas no nascimento.", "Observação de lançamentos (não compra)"),
    Definicao("observacao_maturar_horas", "float", 24.0, "Maturar em (horas)",
              "Idade em que a observação é fechada e o resultado calculado pelos CANDLES - caminho "
              "de preço completo numa chamada, em vez de amostragem esparsa. Estava em 6h, e 6h "
              "cegava justamente o caso que a categoria existe pra pegar: o FLYBRAIN fez o topo na "
              "7,9ª hora, na borda da janela de candles, e quem topa em 12h ou 24h não aparecia de "
              "jeito nenhum. Custa uma chamada igual - só olha mais longe.", "Observação de lançamentos (não compra)"),
    Definicao("observacao_dias", "float", 3.0, "Janela de observação (dias)",
              "Depois disto a observação é encerrada sem resultado. Precisa ser maior que 'Maturar "
              "em (horas)', senão a observação é descartada antes de virar medida.", "Observação de lançamentos (não compra)"),

    # --- Honestidade ---
    Definicao("gate_validacao_ativo", "bool", True, "Gate de validação automático",
              "Desliga a estratégia sozinho se, com trades suficientes, ela não bater as baselines. É a trava anti-autoengano.", "Honestidade"),
    Definicao("gate_min_trades", "int", config.VALIDATION_GATE_MIN_TRADES, "Trades mínimos para o gate",
              "Antes disto o gate nunca desliga nada - amostra pequena demais para concluir.", "Honestidade"),
]

POR_CHAVE = {d.key: d for d in DEFINICOES}


def _converter(definicao: Definicao, bruto: str) -> Any:
    if definicao.tipo == "int":
        return int(float(bruto))
    if definicao.tipo == "float":
        return float(bruto)
    if definicao.tipo == "pct":
        return float(bruto) / 100.0
    if definicao.tipo == "bool":
        return str(bruto).strip().lower() in ("1", "true", "sim", "on", "yes")
    return bruto


def _serializar(definicao: Definicao, valor: Any) -> str:
    if definicao.tipo == "pct":
        return str(float(valor) * 100.0)
    if definicao.tipo == "bool":
        return "true" if valor else "false"
    return str(valor)


def get(session: Session, key: str) -> Any:
    definicao = POR_CHAVE[key]
    linha = session.query(Setting).filter_by(key=key).one_or_none()
    if linha is None:
        return definicao.default
    try:
        return _converter(definicao, linha.value)
    except (TypeError, ValueError):
        # valor corrompido no banco nao pode derrubar o ciclo do runner
        return definicao.default


def set(session: Session, key: str, valor: Any) -> Any:
    """`valor` chega como o usuario digitou (pct em 0-100). Retorna o valor
    ja convertido, pra quem chama conferir o que ficou gravado."""
    definicao = POR_CHAVE[key]
    texto = str(valor).strip().replace(",", ".")
    convertido = _converter(definicao, texto)  # valida antes de gravar
    linha = session.query(Setting).filter_by(key=key).one_or_none()
    if linha is None:
        session.add(Setting(key=key, value=_serializar(definicao, convertido)))
    else:
        linha.value = _serializar(definicao, convertido)
    session.commit()
    return convertido


def todos(session: Session) -> dict[str, Any]:
    """Todos os valores efetivos, ja convertidos - usado pelo runner e pelo
    versionamento de configuracao."""
    return {d.key: get(session, d.key) for d in DEFINICOES}


def para_formulario(session: Session) -> list[dict]:
    """Definicoes + valor atual, do jeito que o dashboard monta o formulario.
    O valor de pct volta na unidade que o usuario digita (5, nao 0.05)."""
    saida = []
    for d in DEFINICOES:
        valor = get(session, d.key)
        if d.tipo == "pct":
            valor = round(valor * 100.0, 6)
        saida.append(
            {
                "key": d.key,
                "tipo": d.tipo,
                "rotulo": d.rotulo,
                "ajuda": d.ajuda,
                "grupo": d.grupo,
                "secao": secao_do_grupo(d.grupo),
                "valor": valor,
                "default": (d.default * 100.0 if d.tipo == "pct" else d.default),
            }
        )
    return saida
