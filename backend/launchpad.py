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

from datetime import datetime, timezone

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
