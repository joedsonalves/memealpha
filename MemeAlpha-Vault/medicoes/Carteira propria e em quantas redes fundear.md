---
tags: [medicao]
---

# Carteira própria: em quantas redes fundear, e ela resolve o que

Pergunta em aberto, levantada em 13/09/2026: criar uma carteira própria para o bot operar sozinho —
pensada primeiro para sniping, depois para "abrigar todas as redes das memecoins". Registro aqui o
que já está **decidido por dado** e o que continua em aberto, para a decisão futura não recomeçar
do zero.

## O que já não é mais dúvida

**1. "Carteira crosschain" não é algo a construir — é como carteira funciona.** Uma seed BIP-39
deriva chaves para todas as redes. O que não existe é **saldo unificado**: cada rede tem seu
próprio saldo e seu próprio token de gas. Ponte entre redes leva de segundos a minutos — para
sniping, uma eternidade.

**2. Duas chaves cobrem 100% do que este bot vê.** Medido sobre as ações coletadas na Run 1:

| rede | compras de baleia | tokens vistos | curva |
|---|---|---|---|
| robinhood | 575 | 34 | EVM (secp256k1) |
| solana | 369 | 61 | ed25519 |
| bnb | 80 | 11 | EVM |
| base | 42 | 11 | EVM |
| ethereum | 6 | 5 | EVM |

Robinhood, BNB, Base e Ethereum são EVM: **o mesmo endereço vale nas quatro**. Solana precisa de um
segundo endereço, derivável da mesma seed. E **91% do movimento está em robinhood + solana** — se
fundear só duas redes, são essas.

> **Atualização 15/09/2026 — ethereum saiu, polygon entrou.** Decisão do usuário: o gás da L1
> inviabiliza o trade nesta banca, e a rede respondia por 6 das 1.702 ações coletadas. Polygon tomou
> o lugar dela nos dois mapas de `networkId` (`launchpad.py`, `fomo_client.py`), no
> `mobula.CHAIN_IDS` e no link de explorer do dashboard. Como polygon também é EVM, isso **não muda
> a conta das duas chaves** — continua sendo uma EVM + uma Solana. Falta confirmar se o fomo.family
> serve polygon: o mapa traduz o que o site manda, não adiciona rede.

**3. A velocidade não vem da carteira.** Assinar leva microssegundos. O que manda, em ordem de
impacto: (a) o dinheiro já estar na rede certa; (b) RPC dedicado em vez de público — é onde mora a
maior parte da latência; (c) transação pré-montada com nonce pré-calculado; (d) priority fee / tip;
(e) mempool privado contra front-running.

**4. Sniping no bloco do lançamento é jogo adversarial contra infra co-localizada.** Python +
Playwright + RPC público chega por último, de forma consistente. A vantagem plausível do MemeAlpha
nunca foi velocidade bruta — é o sinal das baleias. Comprar 30s depois da baleia é disputa
ganhável; disputar o bloco zero, não.

## O que a pesquisa de whitelist respondeu (13/09/2026, rodada `whitelist`, $0,58)

Rodada via Claude Code com busca na web; os achados estão em `research_runs` com as URLs de fonte.
**São resultado de pesquisa, não fato verificado por mim** — os dois pontos decisivos abaixo (a
cláusula de ToS e os números de taxa anti-sniper) merecem conferência na fonte antes de virar
decisão de projeto. Dito isso, o quadro é consistente entre fontes independentes:

**1. A whitelist que eu imaginava não existe — e o launchpad também não.** A Robinhood Chain (L2
sobre Arbitrum) removeu o whitelist de *acesso à rede*: qualquer um transaciona. Mas não há
launchpad de memecoin nativo documentado nela. O único fluxo de emissão documentado é o dos Stock
Tokens, e esse sim é fechado: *"Only Authorised Participants (at issuance, the only Authorised
Participant is BBVI) may subscribe for Stock Tokens directly from RHJ"*. Terceiros não lançam nada
ali. Existe ainda um blocklist por endereço checado nas duas pontas de cada transferência. Só há
endpoint de **leitura** para terceiros (`GET api.robinhood.com/rhj/assets`).

**2. Os tokens nascem em outro lugar.** O fomo.family é app de trading social multichain, não
launchpad — ele agrega tokens que nascem em pump.fun, LetsBonk/BONK.fun, Bags.fm, Believe
(Launchcoin), Zora, Four.meme. Para **comprar** um lançamento nenhuma delas exige KYC ou depósito
mínimo: basta carteira com saldo. Ou seja, a barreira nunca foi de acesso.

**3. API oficial é exceção.** pump.fun não tem API própria — o buraco é preenchido pela PumpPortal,
de terceiros, que cobra 0,5% por trade. Bags.fm tem API oficial e SDK documentados
(`docs.bags.fm`). Believe e LetsBonk, nada encontrado.

**4. pump.fun proíbe bots no ToS** (seção 21(h)): proíbe *"use any deep linking, web crawlers, bots,
spiders or other automatic devices, programs, scripts, algorithms or methods"* para acessar ou
monitorar a plataforma sem autorização — com uma ressalva ambígua de *"as we may permit from time
to time"*, sem lista pública de quem está autorizado. Automatizar compra via PumpPortal conflita
com essa cláusula.

**5. O achado que muda a premissa: o sniping instantâneo é penalizado por desenho, não só por
competição.** As plataformas embutiram anti-sniper na própria bonding curve. LetsBonk decai a taxa
de ~80% para ~5% ao longo de ~30 segundos — quem compra no primeiro segundo paga até **80% de
taxa**, subsidiando quem chega depois. Believe cobra taxas muito altas nos primeiros instantes,
caindo conforme o market cap sobe. Nenhuma plataforma oferece canal legítimo e documentado para
sniping automatizado no instante do lançamento; o desenho econômico foi construído para tornar isso
caro.

**Consequência direta:** "comprar no segundo zero e vender em seguida" não é uma corrida de
latência que se ganha com RPC melhor — é uma operação que a taxa torna negativa por construção. Um
projeto de sniping precisa começar por **medir a taxa efetiva por janela de tempo em cada
plataforma** e achar a janela onde a taxa já caiu mas o preço ainda não subiu. Essa é a pergunta
real, e é diferente da que eu estava fazendo.

## O que continua em aberto (e o método para fechar)

- **A curva de taxa por janela de tempo, em cada launchpad.** É a pergunta que substituiu a da
  whitelist. Método: para uma amostra de lançamentos, registrar taxa efetiva e preço em t+1s,
  t+5s, t+15s, t+30s, t+60s. A janela útil (taxa já baixa, preço ainda não estourado), se existir,
  é onde um sniper faz sentido. Se não existir, o projeto morre com evidência.
- **Quanto capital parado por rede.** Pré-fundear é o preço de estar pronto; medir quanto vale a
  pena depende de quantos sinais por rede realmente aparecem. O dado para isso já é coletado.
- **Se o ToS de cada plataforma permite.** pump.fun proíbe (achado acima). Falta o texto literal de
  LetsBonk, Believe, Bags.fm e Zora — a pesquisa não encontrou. Bags.fm tem API oficial, o que
  sugere permissão por aquele canal, mas sem cláusula localizada. Isso não é detalhe jurídico
  distante: define em qual plataforma dá para operar sem estar quebrando a regra da casa.
- **Latência real do caminho todo.** Medir em **modo seco** — montar e assinar a transação sem
  enviar — antes de arriscar qualquer valor. Se o caminho inteiro levar segundos, sniping está
  descartado por evidência, não por opinião.

## Decisões de escopo tomadas nesta conversa

- **Sniping de lançamento virou projeto à parte**, em outra pasta, fora deste repositório. O
  MemeAlpha continua sendo o bot de seguir baleia. O que fica aqui do assunto: a pesquisa de
  whitelist (consultiva) e a lista de candidatos — reconhecimento de terreno, não execução.
- **Se um dia houver carteira real:** chave em keystore cifrado local (mesmo esquema do
  `backend/secrets_crypto.py`), modo seco primeiro, depois valores pequenos. E nada disso acontece
  sem autorização explícita — ver [[../regras/Banca ficticia ate autorizacao explicita]].

Ver [[../decisoes/ADR 025 - Banca unica, regra das baleias do top 30 e configuracao editavel]] para
a pesquisa de whitelist, e [[../decisoes/ADR 026 - Reserva de caixa destravada por conviccao]].
