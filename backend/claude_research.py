"""Pesquisa via Claude Code (PRD.md secao 6): CLI local aberto com
--dangerously-skip-permissions, ferramentas LIGADAS (Agent-Reach + web) -
autorizado pelo usuario, mesmo padrao do SISYPHOS/ROLLOUTLOUD. Ao contrario
do CLAUDE-CONCIL (que desliga ferramentas de proposito porque so quer texto),
aqui a pesquisa de verdade na internet e o ponto todo.

Duas tarefas, 2x/dia cada (RESEARCH_INTERVAL_HOURS): research de portfolio
(RF5) e snipe discovery (RF6). Nunca executa ordem direta - sempre devolve
JSON estruturado que o runner interpreta, e sempre com whitelist de tokens
pra fechar o vetor de prompt injection via resultado de busca malicioso.
"""

import json
import os
import shutil
import subprocess
import tempfile
import time

from sqlalchemy.orm import Session

from . import config, token_filter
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


def run_claude_task(prompt: str, json_schema: dict, timeout: float = None) -> dict:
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
        "--max-budget-usd", str(config.CLAUDE_MAX_BUDGET_USD),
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


def should_run(session: Session, run_type: str) -> bool:
    last = (
        session.query(ResearchRun)
        .filter_by(run_type=run_type)
        .order_by(ResearchRun.ts.desc())
        .first()
    )
    if last is None:
        return True
    return (utcnow() - last.ts).total_seconds() >= config.RESEARCH_INTERVAL_HOURS * 3600


def radar_tokens(session: Session) -> list[Token]:
    """Whitelist do RF5: tokens com posicao aberta em QUALQUER categoria/
    portfolio A - e o que da pra chamar de 'radar' com o que existe hoje."""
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
        "deveria comprar mais (buy), vender a posicao (sell), ou nao mexer (hold) - do ponto de vista de uma",
        "segunda opiniao que roda em paralelo ao sinal puro de whale-tracking, nao substituindo-o.",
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
    result = run_claude_task(prompt, PORTFOLIO_SCHEMA)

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
    result = run_claude_task(prompt, SNIPE_SCHEMA)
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
