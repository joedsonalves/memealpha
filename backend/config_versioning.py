"""Versionamento de config (PRD.md secao 8, item 7 do raio-X do ADR 021):
sem isto "qual foi a melhor configuracao" nunca e respondivel com rigor - os
pesos/thresholds vivem em config.py mas nao ficavam rastreados no banco, e
nenhum Trade sabia sob qual configuracao foi decidido.

v1 pragmatico: nao ha UI de edicao (o "Replay Deck" do PRD.md secao 9 fica
pra depois) - a fonte da verdade continua sendo config.py. O que este modulo
faz e tirar uma "foto" dos parametros relevantes a cada ciclo do runner e
gravar uma ConfigVersion NOVA so quando essa foto muda de verdade (hash
diferente da ultima), pra cada Trade poder carregar o config_version_id de
quando foi decidido.
"""

import hashlib
import json

from sqlalchemy.orm import Session

from . import config
from .models import ConfigVersion, utcnow

# So os parametros que afetam decisao de sinal/execucao - nao inclui coisas
# como caminhos de arquivo, porta da API, etc. Se um numero aqui muda, uma
# ConfigVersion nova precisa nascer pra manter a rastreabilidade retroativa.
SNAPSHOT_FIELDS = [
    "URGENTE_MIN_FOLLOWERS",
    "EMERGENTE_MAX_FOLLOWERS",
    "CATEGORIA_MIN_TRADES",
    "CATEGORIA_MIN_PNL_USD",
    "CRUZAMENTO_MIN_LIQUIDITY_USD",
    "CRUZAMENTO_MIN_WALLETS",
    "CRUZAMENTO_MIN_INDEPENDENCE_SUM",
    "CRUZAMENTO_SCORE_BUY_THRESHOLD",
    "CRUZAMENTO_SCORE_SELL_THRESHOLD",
    "CRUZAMENTO_DECAY_TAU_MINUTES",
    "CRUZAMENTO_STOP_LOSS_PCT",
    "CRUZAMENTO_TAKE_PROFIT_PCT",
    "CRUZAMENTO_TIME_STOP_HOURS",
    "CRUZAMENTO_MAX_POSITION_PCT_OF_BANKROLL",
    "URGENTE_TAKE_PROFIT_PCT_DEFAULT",
    "URGENTE_MAX_POSITION_PCT_OF_BANKROLL",
    "URGENTE_STOP_LOSS_PCT",
    "EMERGENTE_TAKE_PROFIT_PCT_DEFAULT",
    "EMERGENTE_MAX_POSITION_PCT_OF_BANKROLL",
    "EMERGENTE_STOP_LOSS_PCT",
    "MAX_POSITION_PCT_OF_POOL_LIQUIDITY",
    "SIMULATED_FEE_PCT",
    "MAX_MEMECOIN_MARKET_CAP_USD",
    "SNIPE_MAX_POSITION_PCT_OF_BANKROLL",
    "SNIPE_MIN_CONFIDENCE",
    "SNIPE_TARGET_MAX_AGE_HOURS",
    "RELAMPAGO_MAX_POSITION_PCT_OF_BANKROLL",
    "RELAMPAGO_MAX_HOLD_SECONDS",
    "RELAMPAGO_TAKE_PROFIT_PCT",
    "RELAMPAGO_STOP_LOSS_PCT",
    "SCAM_GATE_MIN_TOKEN_AGE_HOURS",
    "SCAM_GATE_TOP10_SUSPECT_PCT",
    "SCAM_GATE_TOP10_BLOCKED_PCT",
    "CONTRACT_CHECK_SELL_TAX_SUSPECT_PCT",
]


def _snapshot() -> dict:
    return {field: getattr(config, field) for field in SNAPSHOT_FIELDS}


def _hash(snapshot: dict) -> str:
    canonical = json.dumps(snapshot, sort_keys=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def get_or_create_active_version(session: Session) -> ConfigVersion:
    """Chamada uma vez por ciclo do runner. So grava linha nova se os
    parametros realmente mudaram desde a ultima - reaplicar o mesmo config
    todo ciclo nao deve inflar a tabela."""
    snapshot = _snapshot()
    snapshot_hash = _hash(snapshot)

    latest = session.query(ConfigVersion).order_by(ConfigVersion.id.desc()).first()
    if latest is not None and latest.snapshot_hash == snapshot_hash:
        return latest

    name = f"v{(latest.id if latest else 0) + 1}"
    version = ConfigVersion(
        name=name,
        snapshot_hash=snapshot_hash,
        snapshot_json=snapshot,
        active_from=utcnow(),
    )
    session.add(version)
    session.commit()
    return version
