---
tags: [decisao]
---

# ADR 027 — O sinal ignorava que a baleia já tinha vendido

**Contexto:** primeiro dia da dinâmica nova, três trades. O segundo chamou atenção: comprou AI às
19:37 e vendeu às 20:11, 34 minutos depois, com −$4,05. Parecia azar. Não era.

## O que aconteceu, minuto a minuto (token AI, horário UTC)

| hora | evento |
|---|---|
| 15:27 | bot **observa** @notanicecat69 comprando $9.685 |
| 19:24 | bot **observa** @notanicecat69 vendendo — **duas vezes** ($996 e $1.974) |
| 19:34 | bot observa @picadura comprando $999 |
| **19:37** | **bot COMPRA**, motivo: "2 baleias compraram em 6h: @notanicecat69, @picadura" |
| 20:10 | bot observa @notanicecat69 vendendo de novo |
| 20:11 | bot **VENDE** por "baleia do sinal vendeu" — prejuízo |

O bot comprou atrás de uma carteira que, **pelos seus próprios dados, já estava vendendo havia 13
minutos**. O `candidatos_de_compra` filtrava `action == "buy"` e nunca perguntava o que a carteira
fez *depois* daquela compra.

**A causa raiz é a janela.** Com `janela_sinal_horas = 6`, uma compra das 15:27 continua "válida"
às 19:37. Numa carteira que entra e sai várias vezes por dia, uma compra de quatro horas atrás não
diz nada sobre onde ela está agora.

## Decisão

**1. Só conta a baleia se a última ação observada dela NAQUELE token for uma compra**
(`exigir_baleia_ainda_dentro`, ligado por padrão). Olha o histórico inteiro da carteira no token, e
não só a janela do sinal — uma venda dez minutos antes da janela continua significando que ela está
saindo.

Replay do trade da AI com a regra nova: @notanicecat69 sai da contagem, sobra uma baleia, **o trade
não acontece**. O trade de KNOTS, no mesmo dia, continua acontecendo — as duas baleias dele estavam
dentro. A correção pega o caso ruim sem matar o bom.

**2. Compra de baleia abaixo de um valor mínimo não conta** (`compra_minima_baleia_usd`, $500).
Investigando o KNOTS apareceram "compras" de @pointfarmcap de **$3,46, $4,49, $2,55** — poeira, não
convicção. Medido sobre as compras coletadas do top 50: **47 abaixo de $10 e 41 entre $10 e $100,
de 444 no total** (20% é ruído). Filtrar em $500 reduz os tokens candidatos de 34 para 30 — barato
pelo que remove.

**Alternativa recusada — usar saldo líquido (somar compras menos vendas) em vez da última ação.**
Seria mais preciso em teoria: dá para a baleia vender parte e continuar dentro, e a regra da última
ação a descarta. Mas o histórico observado é incompleto por construção (o site só mostra os swaps
recentes, e o bot só vê o que leu), então o "líquido" seria calculado sobre dados truncados e
pareceria mais preciso do que é. Última ação é grosseiro, honesto e explicável em uma frase.

## A lição, que é maior que este bug

Nenhum dos dois problemas levantou exceção. O trade apareceu no dashboard com motivo escrito,
número bonito e tudo no lugar — e estava errado. É a mesma família do
[[ADR 024 - Bug do leaderboard, o PnL era lido do handle da carteira]] (PnL lido do handle) e da
[[../armadilhas/O site vem no idioma do navegador]]: **o sistema falha em silêncio, devolvendo dado
plausível.** O que pegou este foi o usuário olhar uma operação específica e perguntar "por que essa
compra e venda quase no mesmo instante?".

Vale como método: quando um trade parecer estranho, reconstruir a linha do tempo das ações de baleia
daquele token antes de culpar o mercado.

## Efeito colateral a observar

Exigir "ainda dentro" torna o sinal mais raro, e ele já era raro. Se depois de alguns dias o bot
quase não operar, os candidatos a afrouxar são, nesta ordem: reduzir `janela_sinal_horas` (o
problema real é compra velha, não a exigência), e só então reconsiderar a trava. Ver
[[../medicoes/Quantas baleias do topo concordam de verdade]].
