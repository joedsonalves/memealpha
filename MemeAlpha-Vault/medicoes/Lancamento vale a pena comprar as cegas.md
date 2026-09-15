---
tags: [medicao]
---

# Lançamento vale a pena comprar às cegas?

**Pergunta:** o modo observação existe para medir a taxa-base dos lançamentos e descobrir que
métrica do começo separa quem sobe de quem morre. Com amostra grande, comprar lançamento paga o
atrito?

**Resposta curta: não na mangueira bruta, e no máximo empata na lista curada.** E o critério que
discrimina de verdade chega tarde demais para servir de gatilho de compra.

## Medido em 15/09/2026

1.334 observações, 1.310 com resultado medível, caminho de preço por candles de 5 minutos.
Distribuição da amostra: 1.211 da Pons V2 (Robinhood), o resto espalhado — 91% de uma fábrica só.

### Taxa-base (n=1.310)

| múltiplo atingido | quantos | % |
|---|---|---|
| 1,5x | 76 | 5,8% |
| 2x | 48 | 3,7% |
| 3x | 22 | 1,7% |
| 5x | 4 | 0,3% |
| 10x | 2 | 0,2% |

Pico mediano **1,00x**. Onde estão hoje, mediana: **1,00x**.

### A curadoria do site vale alguma coisa? (mesma rede, fontes diferentes)

| fonte | rede | n | pico mediano | ≥1,5x | ≥2x |
|---|---|---|---|---|---|
| fábrica | robinhood | 1.110 | 1,00x | 4,7% | 3,2% |
| curada | robinhood | 114 | 1,05x | 10,5% | 4,4% |
| curada | bnb | 22 | 1,10x | 18,2% | 13,6% |
| curada | solana | 17 | 1,43x | 47,1% | 23,5% |

**Vale**: na mesma rede, a lista curada dobra a taxa. Mas o n das redes que parecem melhores
ainda é ridículo (17 e 22).

### Retorno esperado por trade, com atrito de 4,7%

Regra simulada: compra na descoberta, vende no alvo se tocar, senão fica até o último preço lido.

| fonte/rede | alvo 1,3x | alvo 1,5x | alvo 2x |
|---|---|---|---|
| fábrica/robinhood (n=721) | −14,2% | −13,7% | −12,8% |
| curada/robinhood (n=64) | −1,5% | −3,9% | −2,0% |
| curada/solana (n=17) | +5,6% | +10,3% | +10,4% |
| curada/bnb (n=17) | +0,9% | +5,4% | +13,7% |

A mangueira bruta perde 13-14% por trade em qualquer alvo — não é questão de afinar o gatilho, é
perda estrutural. A curada da Robinhood empata. As duas linhas positivas têm n=17.

### O que separa quem fez 2x (n=48) de quem não fez (n=777)

Comparando só observações com o retrato dos 30 minutos nos dois grupos:

| métrica aos 30min | subiu | não subiu |
|---|---|---|
| holders | 73,5 | **2** |
| top 10 % do supply | 24,3% | **100%** |
| volume 1h | $28 | $0 |
| liquidez | $4.298 | $4.256 |

Não é um critério sutil: **o que não sobe é token que ninguém comprou**. Meia hora depois de
nascer, o lançamento mediano da Pons V2 tem 2 holders, o supply inteiro em 10 carteiras e volume
zero. Nasceu morto. Liquidez é idêntica nos dois grupos — ela vem da fábrica, não de interesse.

### O problema do critério: ele chega depois da festa

Dos 76 que fizeram ≥1,5x, o pico aconteceu em:

| | |
|---|---|
| mediana | **20 minutos** |
| antes de 30min | 43 de 76 (57%) |
| antes de 1h | 48 de 76 (63%) |

O retrato que discrimina é o dos 30 minutos, e em 57% dos casos aos 30 minutos **o topo já passou**.
"Comprar quando tiver holders" é uma regra que compra o fim do movimento. Ou o critério vem de
algo visível nos primeiros minutos, ou a categoria não fecha.

## O que isso decide

- Comprar lançamento da fábrica às cegas está **descartado por medição**, não por opinião.
- A lista curada é a única pista viva, e a amostra dela nas redes promissoras (Solana, BNB) precisa
  crescer muito — hoje são 17 observações cada, contra 1.211 da fábrica. A coleta já dá prioridade
  à lista curada; ela é pequena porque essas listas trocam de item devagar.
- A pergunta seguinte, se a categoria for retomada: **existe sinal de vida nos primeiros 5-10
  minutos** (compradores distintos, volume) que antecipe o que aos 30 minutos já é tarde?

Relacionado: [[Quanto sobe depois que o bot entra]] — a mesma família de erro, medir o alvo de
venda quando o problema é o instante da compra.
