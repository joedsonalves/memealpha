---
tags: [medicao]
---

# Trailing da categoria CoinMarketCap: 50% de pontos, ou 50% de preço?

> **RESPONDIDA em 14/09/2026: pontos** (Leitura A), com as consequências aritméticas abaixo
> apresentadas antes da escolha. Implementada no [[../decisoes/ADR 029 - Categoria projeto listado, recuo contado em pontos]],
> com patamar e pontos editáveis no dashboard. O resto da nota fica como registro do que foi
> pesado — se a regra fechar posições cedo demais, é aqui que está a alternativa.

**Pergunta em aberto, levantada em 14/09/2026.** A regra pedida para token listado na CoinMarketCap
é: segura até **+1000%**, e a partir daí um **trailing de 50%**. O exemplo dado foi:

> "se atingir 1060% mas cair para 1011% ainda estaremos posicionados, mas se de 1060 cair para 1010
> então atingiu 50% de down e fecha posição"

As duas leituras possíveis dão resultados muito diferentes:

## Leitura A — 50 pontos percentuais do ganho

Fecha quando o ganho cai 50 **pontos** abaixo do pico: pico em +1060% → piso em +1010%. É o que o
exemplo descreve literalmente (1060 − 1011 = 49, continua; 1060 − 1010 = 50, fecha).

**Consequência aritmética:** a +1060% o preço é 11,60x a entrada; a +1010% é 11,10x. A diferença é
uma queda de preço de **4,3%**. Em memecoin, 4,3% é ruído de minutos — na prática a posição fecharia
quase imediatamente depois de cruzar o gatilho. E o efeito piora quanto maior o ganho: a +5000%, 50
pontos são uma queda de preço de menos de 1%.

## Leitura B — 50% do preço a partir do pico

Fecha quando o preço cai pela metade em relação ao maior valor visto: pico de 11,60x → piso em
5,80x, ou seja **+480%**. É como o trailing já implementado para a estratégia principal funciona
(`trailing_stop_pct`), e é o significado usual de "trailing de 50%".

**Consequência:** devolve metade do ganho antes de sair. Protege pouco, mas deixa correr — que é a
intenção declarada para essa categoria ("projeto sólido, não é para ficar poucas horas").

## Como decidir

Não é questão de opinião: dá para medir. Quando houver tokens listados na CMC no histórico
coletado, rodar as duas regras sobre a série de preço de cada um e comparar resultado e tempo em
posição. O mesmo método usado para a carência do trailing
([[../decisoes/ADR 027 - O sinal ignorava que a baleia ja tinha vendido|ver o backtest do FLYBRAIN]]),
onde a diferença entre carência 0h e 7h foi de 0,5x para 111x.

Uma terceira possibilidade, que talvez seja o que a intenção original quer dizer: **trailing sobre
o ganho acima do patamar** — pico +1060% tem 60 pontos acima dos 1000%, e 50% disso põe o piso em
+1030%. Também é medível junto.

Ver [[../decisoes/ADR 028 - Rumo, categoria CoinMarketCap, carteiras por rede e modo observacao]].
