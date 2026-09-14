---
tags: [medicao]
---

# Quanto sobe depois que o bot entra

**Pergunta:** o take-profit está em +3000% por chute. Faz sentido? Deveria subir, como se cogitou?

**Resposta curta: não, e a pergunta estava errada.** Nenhum token chegou perto de +3000% a partir do
ponto de entrada do bot — e nem a +200%. O alvo de venda não é o problema; o **ponto de compra** é.

## Medido em 13/09/2026

37 tokens da Robinhood Chain, candles de 5 minutos via Mobula. Marco zero = **primeira compra de
baleia do top 50 acima de $500 que o bot observou** naquele token (a melhor aproximação disponível
do instante em que ele entraria). 19 tokens tinham entrada identificável na janela de candles.

| | |
|---|---|
| Subida mediana até o pico | **1,30x (+30%)** |
| p25 / p75 | 1,15x / 1,39x |
| Melhor caso dos 19 | 2,05x (+105%) |
| Tempo até o pico (mediana) | **7,1h** |
| Onde o token está hoje (mediana) | **0,78x da entrada** |

| alvo de take-profit | quantos dos 19 chegariam |
|---|---|
| +50% | 3 (16%) |
| +100% | 1 (5%) |
| +200% | **0** |
| +3000% | **0** |

## O que isso quer dizer

O bot entra **perto do topo local**. O token sobe ~30%, leva ~7h para chegar lá, e depois cai — a
mediana está 22% abaixo do ponto de entrada hoje. Isso explica a Run 1 sem precisar de azar: 14
perdas em 15 saídas é o resultado esperado de entrar tarde num ativo que já subiu.

**Não medir "do lançamento ao ATH" para isto.** Num launchpad de bonding curve o preço em t=0 é
quase zero — o FLYBRAIN foi de $0,0000126 para $0,261, ou 20.688x, e a mediana dos 36 tokens é
~1.000x. Esses números são reais e completamente inúteis para calibrar venda: exigem comprar no
primeiro segundo, coisa que este bot não faz e, pelo [[Carteira propria e em quantas redes fundear|que
já sabemos sobre taxa anti-sniper]], provavelmente não compensaria fazer.

## O que fazer com isso (decisão do usuário, não aplicada)

1. **Take-profit entre +30% e +50%**, não 3000%. Em +30% captura-se cerca de metade dos casos.
   É remendo, não solução.
2. **Encurtar `janela_sinal_horas`** — está em 6h, tempo suficiente para o movimento acontecer antes
   de o bot ver. É o experimento com maior chance de mudar o resultado: 1h, ou 30min.
3. **Ligar `time_stop_horas` em 8-12h.** Depois do pico mediano em 7h, o que ia subir já subiu;
   segurar só acumula a queda até 0,78x.

## Ressalvas

- **n=19** é indicativo, não conclusivo.
- **A entrada real é pior que a medida.** Usei a *primeira* compra de baleia; o sinal exige **duas**,
  o que acontece depois e mais caro. O 1,30x é otimista.
- Só entram no estudo tokens cuja entrada caiu dentro da janela de candles buscada (~83h com
  `period=5m`, `amount=1000`), o que enviesa para o regime recente.
- Refazer com `python -m scripts.estudo_ath` depois de acumular mais trades — e, idealmente,
  medindo do instante do **sinal completo** em vez da primeira compra.
