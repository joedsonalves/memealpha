"""Leitura de explorer Blockscout (comecando pela Robinhood Chain).

Por que passa pelo navegador e nao por `urllib`: a instancia responde **403**
para requisicao que nao vem de um navegador de verdade - inclusive para o
`APIRequestContext` do Playwright, que nao usa a stack de rede do browser.
Navegar na URL da API com `page.goto` e ler o corpo funciona. E a mesma
familia de problema do fomo.family, ver
MemeAlpha-Vault/armadilhas/Fingerprint e Cloudflare podem bloquear o headless.md

Dado on-chain e publico: ler explorer nao esbarra em termo de uso de
plataforma, ao contrario de automatizar a interface de um launchpad.
"""

import json
import time

from playwright.sync_api import BrowserContext, Page

ROBINHOOD = "https://robinhoodchain.blockscout.com"


class Explorer:
    """Uma aba reaproveitada para varias chamadas - abrir uma por requisicao
    custa segundos que viram minutos numa varredura de dezenas de tokens."""

    def __init__(self, ctx: BrowserContext, base_url: str = ROBINHOOD, pausa_segundos: float = 3.0):
        self.base_url = base_url.rstrip("/")
        self.pausa_segundos = pausa_segundos
        self._page: Page = ctx.new_page()
        self._ultima_chamada: float | None = None

    def get(self, path: str, tentativas: int = 3) -> dict | None:
        """JSON da API, ou **None quando nao deu pra ler** (403, timeout, HTML
        de erro).

        `None` significa "nao sei", NUNCA "nao tem" - quem chama precisa
        distinguir os dois. Confundir isso faz um relatorio dizer "deploy
        direto" para um token cujo dado simplesmente nao foi lido, que e o
        tipo de erro que passa despercebido porque parece resposta.

        O explorer limita requisicao seguida: por isso a pausa entre chamadas
        e a repeticao com espera crescente.
        """
        for tentativa in range(tentativas):
            if self._ultima_chamada is not None:
                espera = self.pausa_segundos - (time.monotonic() - self._ultima_chamada)
                if espera > 0:
                    time.sleep(espera)
            self._ultima_chamada = time.monotonic()
            try:
                self._page.goto(self.base_url + path, wait_until="domcontentloaded", timeout=30000)
                self._page.wait_for_timeout(300)
                dados = json.loads(self._page.inner_text("body"))
                if not isinstance(dados, dict):
                    return {"items": dados}
                # corpo com tudo nulo = resposta falsa do limite de taxa;
                # tenta de novo em vez de devolver como se fosse dado.
                if dados and all(v is None for v in dados.values()):
                    raise ValueError("corpo vazio (provavel limite de taxa)")
                return dados
            except Exception:
                time.sleep(2 * (tentativa + 1))  # provavel limite de taxa - espera crescente
        return None

    def close(self) -> None:
        try:
            self._page.close()
        except Exception:
            pass

    # --- consultas de alto nivel ---

    def origem_do_contrato(self, address: str) -> dict:
        """Como o contrato nasceu: quem fez o deploy, por qual transacao, e -
        o que interessa - se foi via FABRICA (launchpad) ou deploy direto.

        Retorna {nome_contrato, criador, tx, fabrica, fabrica_nome, metodo,
        criado_em}, com None no que nao der pra descobrir.
        """
        dados = self.get(f"/api/v2/addresses/{address}")

        # Sob limite de taxa o explorer responde HTTP 200 com TODOS os campos
        # nulos, em vez de devolver erro. Aceitar isso como resposta valida faz
        # o relatorio dizer "sem transacao de criacao" para um token que tem -
        # aconteceu, com 15 dos 37 tokens da primeira varredura. `hash` vazio
        # e a assinatura dessa resposta falsa.
        if dados is None or not dados.get("hash"):
            return {"erro": "explorer nao respondeu (ou respondeu vazio)", "nome_contrato": None,
                    "criador": None, "tx": None, "fabrica": None, "fabrica_nome": None,
                    "metodo": None, "criado_em": None}

        tx_hash = dados.get("creation_transaction_hash") or dados.get("creation_tx_hash")
        saida = {
            "erro": None,
            "nome_contrato": dados.get("name"),
            "criador": dados.get("creator_address_hash"),
            "tx": tx_hash,
            "fabrica": None,
            "fabrica_nome": None,
            "metodo": None,
            "criado_em": None,
        }
        if not tx_hash:
            return saida

        tx = self.get(f"/api/v2/transactions/{tx_hash}") or {}
        # o explorer devolve `to` ora como objeto {hash, name}, ora como
        # string com o endereco - depende da versao/rota. Aceita os dois.
        destino = tx.get("to")
        if isinstance(destino, str):
            destino = {"hash": destino}
        elif not isinstance(destino, dict):
            destino = {}

        # `to` nulo = deploy direto; `to` sendo contrato = criado por fabrica
        if destino.get("hash"):
            saida["fabrica"] = destino["hash"]
            saida["fabrica_nome"] = destino.get("name")
        saida["metodo"] = tx.get("method")
        saida["criado_em"] = tx.get("timestamp")
        return saida
