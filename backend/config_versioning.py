"""Versionamento de config (PRD.md secao 8, item 7 do raio-X do ADR 021):
sem isto "qual foi a melhor configuracao" nunca e respondivel com rigor - os
pesos/thresholds vivem em config.py mas nao ficavam rastreados no banco, e
nenhum Trade sabia sob qual configuracao foi decidido.

v1 pragmatico: nao ha UI de edicao (o "Replay Deck" do PRD.md secao 9 fica
pra depois) - a fonte da verdade sao as settings de runtime + config.py. O que este modulo
faz e tirar uma "foto" dos parametros relevantes a cada ciclo do runner e
gravar uma ConfigVersion NOVA so quando essa foto muda de verdade (hash
diferente da ultima), pra cada Trade poder carregar o config_version_id de
quando foi decidido.
"""

import hashlib
import json

from sqlalchemy.orm import Session

from . import config, settings
from .models import ConfigVersion, utcnow

# Os parametros de decisao vivem em `settings` (tabela, editavel pelo
# dashboard) desde a virada para banca unica - ADR 025. O que sobrou no
# config.py e fotografado junto porque tambem muda o resultado do trade.
CONSTANTES_DE_DECISAO = [
    "MAX_POSITION_PCT_OF_POOL_LIQUIDITY",
    "SIMULATED_FEE_PCT",
    "MAX_MEMECOIN_MARKET_CAP_USD",
    "SCAM_GATE_MIN_TOKEN_AGE_HOURS",
    "SCAM_GATE_TOP10_SUSPECT_PCT",
    "SCAM_GATE_TOP10_BLOCKED_PCT",
    "CONTRACT_CHECK_SELL_TAX_SUSPECT_PCT",
]


def _snapshot(session: Session) -> dict:
    foto = {campo: getattr(config, campo) for campo in CONSTANTES_DE_DECISAO}
    foto.update(settings.todos(session))
    return foto


def _hash(snapshot: dict) -> str:
    canonical = json.dumps(snapshot, sort_keys=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def get_or_create_active_version(session: Session) -> ConfigVersion:
    """Chamada uma vez por ciclo do runner. So grava linha nova se os
    parametros realmente mudaram desde a ultima - reaplicar o mesmo config
    todo ciclo nao deve inflar a tabela."""
    snapshot = _snapshot(session)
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
