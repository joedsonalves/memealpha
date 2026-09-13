"""Pesquisa via Claude Code (PRD.md secao 6): CLI local aberto com
--dangerously-skip-permissions, ferramentas LIGADAS (Agent-Reach + web) -
autorizado pelo usuario, mesmo padrao do SISYPHOS/ROLLOUTLOUD. Ao contrario
do CLAUDE-CONCIL (que desliga ferramentas de proposito porque so quer texto),
aqui a pesquisa de verdade na internet e o ponto todo.

Tres tarefas, todas OPT-IN e desligadas por padrao (ADR 025): pesquisa de
portfolio, caca de sniping e pesquisa de whitelist de lancamento. O usuario
liga/desliga e ajusta o intervalo pelo dashboard, ou dispara uma rodada
manual pelo botao - e le a resposta crua na propria tela.

**Nenhuma delas opera.** Desde o ADR 025 a pesquisa e consultiva: nao compra,
nao vende, nao mexe em posicao. Ela produz leitura para o humano decidir. A
whitelist de tokens no prompt de portfolio continua, mesmo sem poder de
ordem, porque limita o estrago de um resultado de busca malicioso.
"""

import json
import os
import shutil
import subprocess
import tempfile
import time

from sqlalchemy.orm import Session

from . import config, settings, token_filter
from .models import Position, ResearchRun, SnipeTarget, Token, utcnow


def find_cli() -> str | None:
    return shutil.which("claude")


def _decode(raw: bytes) -> str:
    """No Windows o `claude` as vezes escreve stdout na codepage do console
    (cp1252 aqui), nao UTF-8, mesmo respondendo em portugues com acento -
    decodificar direto como UTF-8 vira '?' pros acentos. Tenta UTF-8 estrito
    primeiro (o caso comum/correto); cai pra cp1252 so quando UTF-8 falha."""
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        try:
            return raw.decode("cp1252")
        except UnicodeDecodeError:
            return raw.decode("utf-8", "replace")


def _neutral_cwd() -> str:
    """Roda fora da arvore do projeto - senao o Claude Code descobre o
    CLAUDE.md do MemeAlpha e mistura instrucoes do repo com a tarefa de
    pesquisa (mesmo motivo do CLAUDE-CONCIL, ver claude_cli.py de la)."""
    path = os.path.join(tempfile.gettempdir(), "memealpha-research-run")
    os.makedirs(path, exist_ok=True)
    return path


# A API (via --json-schema) exige type:"object" no nivel superior - um
# array solto da erro 400 ("tools.N.custom.input_schema.type: Input should
# be 'object'"). Descoberto testando de verdade, nao documentado no --help.
# Por isso embrulha a lista dentro de {"items": [...]}.
PORTFOLIO_SCHEMA = {
    "type": "object",
    "properties": {
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "contract_address": {"type": "string"},
                    "chain": {"type": "string"},
                    "action": {"type": "string", "enum": ["buy", "sell", "hold"]},
                    "confidence": {"type": "number", "minimum": 0, "maximum": 1},
                    "justificativa": {"type": "string"},
                    "fontes": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["contract_address", "chain", "action", "confidence", "justificativa"],
            },
        },
    },
    "required": ["items"],
}

SNIPE_SCHEMA = {
    "type": "object",
    "properties": {
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "token_name": {"type": "string"},
                    "platform": {"type": "string"},
                    "already_launched": {
                        "type": "boolean",
                        "description": "true = o token ja esta negociando (mesmo que ha poucas horas); false = ainda NAO lancou, e uma expectativa de lancamento futuro",
                    },
                    "expected_launch_description": {"type": "string"},
                    "requirements": {"type": "string"},
                    "contract_address_if_known": {"type": ["string", "null"]},
                    "chain_if_known": {"type": ["string", "null"]},
                    "discovery_source": {"type": "string"},
                    "confidence": {"type": "number", "minimum": 0, "maximum": 1},
                },
                "required": ["token_name", "platform", "already_launched", "discovery_source", "confidence"],
            },
        },
    },
    "required": ["items"],
}


def run_claude_task(prompt: str, json_schema: dict, timeout: float = None, budget_usd: float | None = None) -> dict:
    """Uma chamada ao Claude Code local. Retorna
    {"status": "ok"|"erro", "raw": str|None, "parsed": list|None, "error_detail": str|None, "duration_seconds": float}
    Nunca levanta excecao - erro vira um resultado normal, pra nao derrubar
    o ciclo do runner (mesmo principio do Scam Gate)."""
    cli = find_cli()
    t0 = time.monotonic()
    if cli is None:
        return {"status": "erro", "raw": None, "parsed": None, "error_detail": "claude CLI nao encontrado no PATH", "duration_seconds": 0.0}

    args = [
        cli,
        "-p",
        "--output-format", "json",
        "--model", config.CLAUDE_MODEL,
        "--dangerously-skip-permissions",
        "--no-session-persistence",
        "--max-budget-usd", str(budget_usd if budget_usd is not None else config.CLAUDE_MAX_BUDGET_USD),
        "--json-schema", json.dumps(json_schema),
        "--append-system-prompt",
        (
            "Voce esta rodando como job automatizado do MemeAlpha, sem humano "
            "supervisionando esta chamada. Responda SOMENTE com o JSON pedido, "
            "nada de texto fora do schema. Nunca invente contract_address - "
            "so cite um endereco que voce genuinamente encontrou numa fonte "
            "(pesquisa, pagina, API); se nao souber o endereco, deixe null."
        ),
    ]

    try:
        proc = subprocess.run(
            args,
            cwd=_neutral_cwd(),
            input=prompt.encode("utf-8"),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout or config.CLAUDE_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired:
        return {"status": "erro", "raw": None, "parsed": None, "error_detail": f"timeout apos {timeout or config.CLAUDE_TIMEOUT_SECONDS}s", "duration_seconds": time.monotonic() - t0}
    except OSError as e:
        return {"status": "erro", "raw": None, "parsed": None, "error_detail": str(e), "duration_seconds": time.monotonic() - t0}

    duration = time.monotonic() - t0
    raw_stdout = _decode(proc.stdout or b"").strip()

    if proc.returncode != 0:
        err = _decode(proc.stderr or b"").strip()
        return {"status": "erro", "raw": raw_stdout, "parsed": None, "error_detail": f"exit {proc.returncode}: {err[:800]}", "duration_seconds": duration}

    try:
        envelope = json.loads(raw_stdout)
    except json.JSONDecodeError:
        return {"status": "erro", "raw": raw_stdout, "parsed": None, "error_detail": "saida nao e JSON valido", "duration_seconds": duration}

    if envelope.get("is_error") or envelope.get("subtype") != "success":
        return {"status": "erro", "raw": raw_stdout, "parsed": None, "error_detail": f"subtype={envelope.get('subtype')}", "duration_seconds": duration, "cost_usd": envelope.get("total_cost_usd")}

    result_text = envelope.get("result", "")
    try:
        parsed = json.loads(result_text)
    except (json.JSONDecodeError, TypeError):
        return {"status": "erro", "raw": raw_stdout, "parsed": None, "error_detail": "'result' nao e JSON valido apesar do --json-schema", "duration_seconds": duration}

    cost_usd = envelope.get("total_cost_usd")  # PRD.md RF11: logar custo desde o dia 1
    return {
        "status": "ok", "raw": raw_stdout, "parsed": parsed, "error_detail": None,
        "duration_seconds": duration, "cost_usd": cost_usd,
    }


CHAVE_DE_ATIVACAO = {
    "portfolio": "pesquisa_portfolio_ativa",
    "snipe_discovery": "pesquisa_sniping_ativa",
}


def should_run(session: Session, run_type: str) -> bool:
    """Automatica so roda se estiver LIGADA na configuracao. O botao de
    rodada manual do dashboard nao passa por aqui de proposito - manual e
    manual, mesmo com a automatica desligada."""
    chave = CHAVE_DE_ATIVACAO.get(run_type)
    if chave is None or not settings.get(session, chave):
        return False

    last = (
        session.query(ResearchRun)
        .filter_by(run_type=run_type)
        .order_by(ResearchRun.ts.desc())
        .first()
    )
    if last is None:
        return True
    intervalo_horas = settings.get(session, "pesquisa_intervalo_horas")
    return (utcnow() - last.ts).total_seconds() >= intervalo_horas * 3600


def radar_tokens(session: Session) -> list[Token]:
    """Whitelist do RF5: os tokens com posicao aberta hoje - e o que da pra
    chamar de 'radar' com o que existe."""
    token_ids = {
        p.token_id
        for p in session.query(Position).filter(Position.closed_at.is_(None)).all()
    }
    if not token_ids:
        return []
    return session.query(Token).filter(Token.id.in_(token_ids)).all()


def build_portfolio_research_prompt(tokens: list[Token]) -> str:
    lines = [
        "Voce e o analista de pesquisa do MemeAlpha, um bot de trade de memecoins que opera em banca ficticia.",
        "",
        "Abaixo esta a lista EXATA e COMPLETA de tokens que voce pode opinar. Nao mencione, nao sugira e nao",
        "avalie nenhum token fora desta lista - se voce achar algo interessante sobre outro token durante a",
        "pesquisa, ignore, nao faz parte desta rodada.",
        "",
    ]
    for t in tokens:
        lines.append(f"- {t.symbol or '(sem simbolo)'} | chain={t.chain} | contract_address={t.contract_address}")
    lines += [
        "",
        "Para cada token da lista, pesquise contexto atual (noticias, atividade social, sentimento) usando as",
        "ferramentas disponiveis (Agent-Reach para Twitter/Reddit/web, se instalado) e decida se o MemeAlpha",
        "deveria comprar mais (buy), vender a posicao (sell), ou nao mexer (hold).",
        "",
        "Isto e uma SEGUNDA OPINIAO para um humano ler - sua resposta nao executa ordem nenhuma. Escreva a",
        "justificativa como quem explica a um operador com pressa: o que voce achou, onde achou, e o que",
        "isso muda. Se nao encontrou nada relevante sobre um token, diga isso em vez de encher linguica.",
        "",
        "Responda em JSON, um item por token da lista, com contract_address EXATAMENTE como fornecido acima.",
    ]
    return "\n".join(lines)


def build_snipe_discovery_prompt() -> str:
    return "\n".join([
        "Voce e o cacador de sniping do MemeAlpha, um bot de trade de memecoins que opera em banca ficticia.",
        "Existem DOIS tipos de alvo, e voce precisa marcar cada candidato corretamente em 'already_launched':",
        "",
        "1. already_launched=false (\"Relampago\"): token que AINDA NAO lancou, com expectativa real de",
        "   lancamento (data/janela, mesmo que aproximada). E o alvo mais valioso - o bot vai tentar comprar",
        "   assim que lancar e vender quase no mesmo instante, pra pegar o pump inicial. So vale a pena se",
        "   houver alguma janela de tempo identificavel, nao \"algum dia\".",
        "2. already_launched=true (\"Sniping\"): token que ja esta negociando, mesmo que so ha poucas horas -",
        "   ainda e cedo, mas a janela de \"comprar no exato lancamento\" ja passou.",
        "",
        "Pesquise na internet (Twitter/X, plataformas de lancamento de memecoin, Reddit) por lancamentos com",
        "alto potencial usando as ferramentas disponiveis (Agent-Reach, se instalado, ou qualquer outra).",
        "",
        "Para cada candidato encontrado, descubra o que der: plataforma de lancamento, data/janela esperada,",
        "requisitos de participacao (allowlist, KYC, valor minimo, etc.), e o endereco de contrato SE ja",
        "existir e voce genuinamente encontrou (deixe null se nao souber - nunca invente).",
        "",
        "So inclua candidatos com potencial real (nao qualquer token novo) - confidence deve refletir isso.",
        "Responda em JSON conforme o schema.",
    ])


def _items(parsed) -> list:
    """--json-schema exige objeto no nivel superior (ver PORTFOLIO_SCHEMA);
    o resultado de verdade vem embrulhado em {"items": [...]}."""
    if isinstance(parsed, dict) and isinstance(parsed.get("items"), list):
        return parsed["items"]
    if isinstance(parsed, list):  # defensivo, caso o formato mude de novo
        return parsed
    return []


def run_portfolio_research(session: Session) -> ResearchRun:
    tokens = radar_tokens(session)
    prompt = build_portfolio_research_prompt(tokens)
    result = run_claude_task(prompt, PORTFOLIO_SCHEMA, budget_usd=settings.get(session, "pesquisa_teto_usd"))

    run = ResearchRun(
        run_type="portfolio",
        prompt_sent=prompt,
        raw_response=result["raw"],
        structured_output=_items(result["parsed"]) if result["status"] == "ok" else result["parsed"],
        status=result["status"],
        error_detail=result["error_detail"],
        duration_seconds=result["duration_seconds"],
        cost_usd=result.get("cost_usd"),
    )
    session.add(run)
    session.commit()
    return run


def run_snipe_discovery(session: Session) -> ResearchRun:
    prompt = build_snipe_discovery_prompt()
    result = run_claude_task(prompt, SNIPE_SCHEMA, budget_usd=settings.get(session, "pesquisa_teto_usd"))
    items = _items(result["parsed"]) if result["status"] == "ok" else []

    run = ResearchRun(
        run_type="snipe_discovery",
        prompt_sent=prompt,
        raw_response=result["raw"],
        structured_output=items if result["status"] == "ok" else result["parsed"],
        status=result["status"],
        error_detail=result["error_detail"],
        duration_seconds=result["duration_seconds"],
        cost_usd=result.get("cost_usd"),
    )
    session.add(run)
    session.commit()

    if result["status"] == "ok":
        for item in items:
            if not isinstance(item, dict):
                continue
            confidence = item.get("confidence")
            if confidence is None or confidence < config.SNIPE_MIN_CONFIDENCE:
                continue
            token_name = item.get("token_name")
            if not token_name:
                continue
            symbol_ok, _ = token_filter.is_probable_memecoin(token_name)
            if not symbol_ok:
                continue
            strategy = "relampago" if item.get("already_launched") is False else "sniping"
            session.add(
                SnipeTarget(
                    token_name=token_name,
                    platform=item.get("platform"),
                    strategy=strategy,
                    expected_launch_description=item.get("expected_launch_description"),
                    requirements=item.get("requirements"),
                    contract_address=item.get("contract_address_if_known"),
                    chain=item.get("chain_if_known"),
                    discovery_source=item.get("discovery_source"),
                    discovery_run_id=run.id,
                    confidence=confidence,
                )
            )
        session.commit()

    return run


# --- Pesquisa de whitelist de lancamento -----------------------------------
# Nao e sinal de trade: e reconhecimento de terreno. O objetivo e descobrir
# como se participa de um lancamento (allowlist, KYC, deposito minimo, se ha
# API/doc publica) pra decidir, com base em fato, se vale construir uma
# aplicacao/carteira propria pra operar no exato lancamento - ver ADR 025.

WHITELIST_SCHEMA = {
    "type": "object",
    "properties": {
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "pergunta": {"type": "string"},
                    "achado": {"type": "string"},
                    "fontes": {"type": "array", "items": {"type": "string"}},
                    "viabilidade_automacao": {
                        "type": "string",
                        "enum": ["alta", "media", "baixa", "desconhecida"],
                    },
                    "o_que_falta": {"type": "string"},
                },
                "required": ["pergunta", "achado", "fontes", "viabilidade_automacao"],
            },
        }
    },
    "required": ["items"],
}


def build_whitelist_research_prompt() -> str:
    return "\n".join([
        "Voce e o pesquisador de infraestrutura do MemeAlpha, um bot de trade de memecoins que hoje opera",
        "em banca ficticia. Esta tarefa NAO e sobre escolher token - e sobre entender as REGRAS DE ACESSO",
        "a lancamentos de memecoin, pra decidir se vale construir uma aplicacao propria que participe deles.",
        "",
        "Pesquise na internet (documentacao oficial, Twitter/X, Discord publico, Reddit, GitHub) e responda:",
        "",
        "1. Como funciona a whitelist/allowlist de lancamento de token na Robinhood Chain? Existe processo",
        "   publico, ou e por convite/sorteio? Quais os requisitos (KYC, deposito minimo, tempo de conta,",
        "   holding de algum ativo)?",
        "2. As mesmas perguntas para as plataformas de lancamento mais usadas hoje pelas memecoins que",
        "   aparecem no fomo.family (identifique quais sao antes de responder).",
        "3. Existe API publica, SDK, contrato documentado ou endpoint que permita a um programa participar do",
        "   lancamento sem interface grafica? Cite o link exato da documentacao quando existir.",
        "4. O que os Termos de Uso dessas plataformas dizem sobre automacao/bots? Seja literal: cite o trecho",
        "   e a fonte. Se proibirem, diga que proibem - nao suavize.",
        "5. O que, na pratica, seria preciso pra um programa comprar no exato momento do lancamento e vender",
        "   em seguida (carteira propria, RPC, gas, limite de rate, protecao anti-bot)?",
        "",
        "Regras da resposta: cite FONTE (URL) para cada achado. Onde nao achar informacao confiavel, diga",
        "'nao encontrei' e marque viabilidade_automacao='desconhecida' - nunca preencha com suposicao.",
        "Responda em JSON conforme o schema.",
    ])


def run_whitelist_research(session: Session) -> ResearchRun:
    prompt = build_whitelist_research_prompt()
    result = run_claude_task(prompt, WHITELIST_SCHEMA, budget_usd=settings.get(session, "pesquisa_teto_usd"))

    run = ResearchRun(
        run_type="whitelist",
        prompt_sent=prompt,
        raw_response=result["raw"],
        structured_output=_items(result["parsed"]) if result["status"] == "ok" else result["parsed"],
        status=result["status"],
        error_detail=result["error_detail"],
        duration_seconds=result["duration_seconds"],
        cost_usd=result.get("cost_usd"),
    )
    session.add(run)
    session.commit()
    return run


EXECUTORES = {
    "portfolio": run_portfolio_research,
    "snipe_discovery": run_snipe_discovery,
    "whitelist": run_whitelist_research,
}
