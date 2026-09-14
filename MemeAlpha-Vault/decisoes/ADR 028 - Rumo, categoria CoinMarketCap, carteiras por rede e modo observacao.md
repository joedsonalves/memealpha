---
tags: [decisao]
---

# ADR 028 — Rumo: categoria CoinMarketCap, carteiras por rede, e o modo observação

Decisões tomadas em 14/09/2026 sobre para onde o bot vai. Uma delas já está implementada (modo
observação); as outras estão **registradas para serem construídas**, e este ADR existe para que a
sessão que as construir não recomece do zero.

## 1. Modo observação (implementado)

`backend/launchpad.py` registra token recém-lançado e acompanha o preço **sem comprar nada**.
Grava, no momento da descoberta, o retrato comportamental — bundlers, insiders, snipers, dev,
top 10, security score, liquidez — e depois reamostra o preço, guardando pico e série.

Existe para responder com dado duas perguntas que hoje são chute: **qual a taxa-base de sucesso**
de um lançamento (nascem ~1.400/dia na Robinhood Chain, quantos vão a algum lugar?) e **quais
métricas do minuto zero separam quem sobe de quem morre**. Só depois disso o ramo pode comprar.

## 2. Categoria CoinMarketCap — token listado é projeto com outra dinâmica

**A regra pedida:** token listado na CoinMarketCap sai da lógica de "ficar algumas horas
posicionado". Ele é segurado até **+1000%**; a partir daí entra um trailing de 50%.

**Ponto em aberto que precisa ser fechado antes de implementar:** o exemplo dado foi "de 1060%
cair para 1011% continua posicionado; cair para 1010% fecha". Isso descreve uma queda de **50
pontos percentuais** do ganho, não 50% do preço — a 1060% de lucro, 50 pontos equivalem a um
movimento de preço de apenas ~4,3%, o que em memecoin dispara quase imediatamente. A outra leitura
(vender quando o preço cair 50% do pico) colocaria o piso em ~+480%. São coisas muito diferentes e
a escolha muda o resultado; ver a pergunta aberta em
[[../medicoes/Trailing da categoria CoinMarketCap, pontos ou preco]].

**O que já se sabe que vai ser preciso:** uma fonte para "está listado na CoinMarketCap?" (a API da
CMC tem plano gratuito; a Mobula também traz `cexs` e listagens, a confirmar), e um campo por token
guardando essa condição, já que ela muda a estratégia inteira daquele trade.

## 3. Carteiras por rede (hoje unificada, na prática não será)

A banca única do [[ADR 025 - Banca unica, regra das baleias do top 30 e configuracao editavel]]
continua valendo **enquanto o bot só treina e coleta**. Mas no mundo real não existe saldo
unificado entre redes: cada uma tem o próprio saldo e o próprio token de gás, e ponte leva de
segundos a minutos (ver [[../medicoes/Carteira propria e em quantas redes fundear]]).

Então a banca vai virar **uma por rede**, e com isso aparece um problema novo: **como calcular a
stake** quando o capital está fatiado por rede. Perguntas a resolver quando chegar a hora:

- O percentual de stake é sobre a banca *daquela rede* ou sobre o patrimônio total?
- O que fazer quando o sinal é bom mas a rede dele está sem caixa — perde o trade, ou rebalanceia?
- Quanto capital parado por rede se justifica? Medido em 13/09: **91% do movimento de baleia está
  em robinhood + solana**, então provavelmente só essas duas precisam de saldo relevante.
- Rebalanceamento entre redes custa ponte e tempo; com que frequência compensa?

Fica registrado que **as decisões de hoje sobre stake são provisórias** e foram tomadas no contexto
de banca única.

## 4. Fonte nova a avaliar: gmgn.ai

`https://gmgn.ai/?chain=sol` — plataforma de análise de memecoin focada em Solana, conhecida por
rastreamento de carteira e rótulo de "smart money". Entra como **candidata** para a Fase 1 do plano
de launchpads (descobrir carteiras vencedoras), ao lado da Mobula, que já entrega
`smartTradersCount` e `proTradersCount` por token.

O que precisa ser verificado antes de depender dela: se expõe **quais** são os endereços (e não só
quantos), se tem API documentada ou só interface, e o que os termos dizem sobre automação — a mesma
checagem que a pesquisa de whitelist fez com pump.fun, que **proíbe** bots.

## O que NÃO muda por enquanto

Nada disto altera o bot que está rodando. A estratégia ativa continua sendo seguir baleia com banca
única, e as três mudanças acima entram como trabalho planejado — com o modo observação já
coletando a evidência que vai decidir a primeira delas.
