---
tags: [medicao]
---

# Existe sinal de vida nos primeiros minutos? (critério de entrada do lançamento)

**Pergunta:** a medição de 15/09 mostrou que o critério que discrimina — holders aos 30 minutos —
chega tarde demais: dos 76 lançamentos que fizeram ≥1,5x, o pico mediano foi aos **20 minutos** e
57% já tinham topado antes dos 30. Ou o gatilho de compra vem de algo visível nos primeiros
minutos, ou a categoria não fecha. Esta nota é a tentativa de responder isso com dado.

**Estado em 15/09/2026: respondida em parte, e a parte que falta depende de coleta nova.** O que
está medido já muda o desenho; o limiar ainda não dá para fixar.

## 1. O dado que eu já coletava responde a janela ERRADA

Primeiro olhei o que já existia: o campo `compradores_15min` do retrato dos 30 minutos, em 789
observações descobertas com menos de 1h de vida.

| métrica aos 30min | subiu (≥2x, n=40) | morreu (≤1,1x, n=672) |
|---|---|---|
| **compradores_15min** | **0** | **0** |
| compradores_1h | 0 | 0 |
| volume_1h | $5,60 | $0 |
| holders | 35 | 2 |
| top 10 % do supply | 30,3% | 100% |
| liquidez | $4.264 | $4.252 |

Mediana zero nos dois grupos não é resultado, é defeito de instrumento. **`buyers15min` e
`volume1hUSD` da Mobula são janelas relativas ao INSTANTE DA CONSULTA.** Perguntados aos 30 minutos
de vida, eles descrevem os minutos **15 a 30** — depois do pico mediano dos vencedores. Eu vinha
guardando isso com um nome que promete outra coisa ("compradores nos primeiros 15min").

É o mesmo padrão de falha das outras quatro vezes: número bonito, com cara de medida, respondendo
outra pergunta.

## 2. O que responde: vela de 1 minuto desde o nascimento

Uma chamada de candles `1m` com `desde_ms` = nascimento do contrato dá o caminho inteiro com
resolução de minuto — e aí a diferença é grosseira.

### O FLYBRAIN nos primeiros minutos (o caso que motivou a categoria)

| minuto | preço | x da 1ª vela | volume |
|---|---|---|---|
| 0 | 0,0000218684 | 1,00x | **$2.910** |
| 3 | 0,0000655756 | 3,00x | $12.956 |
| 5 | 0,0000976882 | 4,47x | $13.628 |
| 10 | 0,0001503752 | 6,88x | $19.450 |
| 22 | 0,0002524423 | **11,54x** | $15.123 |

Retrato dos 5 primeiros minutos: **$36.796 de volume, 3,82x, e nenhum minuto sem negociação.**

Ele **não** era distinguível pelas métricas comportamentais: bundlers em 39% (a norma do
launchpad), insiders 4,6%, top 10 em 21%, dev em 0%. O que o separava era **gente negociando desde
o minuto zero**.

### O outro lado, no mesmo instrumento

Leituras que couberam antes da cota acabar:

| grupo | token | volume nos 5 primeiros min | x no minuto 5 | pico final |
|---|---|---|---|---|
| subiu | RICH | $10.312 | 2,10x | 2,22x |
| subiu | E91 | $5.893 | 1,49x | 2,31x |
| subiu | 0xdd74d965 | $6.646 | 2,44x | 2,43x |
| morreu | 0x6555cada | **$3** | 1,00x | 1,00x |

Três ordens de grandeza entre os grupos. **Não é um critério sutil** — é a diferença entre "alguém
comprou" e "ninguém apareceu".

## 3. O que falta, e por quê

**A amostra retroativa não fechou: a cota da Mobula (plano grátis) é consumida pelo runner, e o
estudo parou em n=1 por grupo.** Ele parou em vez de inventar — foi a primeira vez que o conserto
do limite de taxa provou valor no lugar onde o erro nasceria.

Para fixar um limiar de volume nos 5 primeiros minutos é preciso amostra dos dois lados. Por isso a
coleta passou a ser **feita ao vivo**, no próprio ciclo de observação:

- **Retrato precoce aos 5 minutos** (`observacao_sinais_minutos`), gravado em
  `LaunchObservation.sinais_iniciais`: volume em 1/3/5 minutos, quantos minutos ficaram mudos, e
  quanto o preço andou — tudo contado **desde o nascimento**, uma chamada por observação.
- `"sem_nascimento"` e `"sem_candle"` são gravados como coisas **diferentes** de volume zero.
- `python -m scripts.status` mostra quantas observações já têm o retrato com velas.
- `python -m scripts.estudo_primeiros_minutos` faz a comparação (e a versão retroativa, quando a
  cota permitir).

**Só vale a partir do próximo restart do runner** — o processo em execução tem o código antigo.

## 3b. A segunda armadilha do mesmo instrumento: a vela esparsa

A primeira coleta ao vivo gravou 15 retratos e eles pareciam certos — até eu olhar `n_velas`:
**1, 1, 1, 2, 2, 2, 2, 2, 2, 2, 2, 2, 3, 4, 5, 10** para tokens que já tinham 30 minutos de vida.

**A Mobula devolve só os minutos que TIVERAM negociação, não uma vela por minuto.** Isso quebrava
as duas contas de uma vez:

- `velas[:5]` não é "os cinco primeiros minutos" — num token parado, essas cinco velas podem cobrir
  meia hora. O volume vinha somando minutos 17 e 31 como se fossem os cinco primeiros.
- **"minutos mudos" dava sempre zero**, e não podia dar outra coisa: minuto sem negociação não vira
  vela, então não havia o que contar. Justamente a métrica que eu apontei como a mais barata para
  separar vivo de morto.

Corrigido recortando as janelas pelo **carimbo de tempo** de cada vela em relação ao nascimento, e
contando minuto negociado como minuto distinto com volume > 0. Os 18 retratos da conta velha foram
apagados, e cada retrato agora guarda as **velas cruas** — sem elas, um conserto de conta como este
exigiria gastar cota de novo.

É a sexta vez que este projeto leva o mesmo golpe: **fonte devolvendo resposta plausível em vez de
erro**. Aqui não houve nem erro nem ausência — houve um formato (vela esparsa) que eu li como se
fosse outro (vela por minuto).

## 4. O que já dá para decidir

- O gatilho de entrada da categoria de lançamento deve ser **volume nos primeiros minutos**, não
  holders nem métrica comportamental. Bundling, insiders e top 10 não separaram o FLYBRAIN do
  cemitério; volume no minuto zero separou.
- Um corte por **"minutos mudos"** é ainda mais barato e provavelmente equivalente: o lançamento
  que morre não tem negociação nenhuma, e o FLYBRAIN não teve um só minuto vazio.
- **O limiar em dólar continua indefinido.** Os vencedores lidos ficaram entre $5,9 mil e $36,8 mil
  em 5 minutos, e o morto em $3 — qualquer corte entre $100 e $5.000 separaria essa amostra, o que
  é o mesmo que dizer que ela é pequena demais para escolher um.

Ver [[Lancamento vale a pena comprar as cegas]],
[[Alvo de venda do lancamento - 3000% e trailing sobre o excedente]] e
[[../decisoes/ADR 032 - Categoria de compra de lancamento, patamar de 3000% e devolucao do excedente]].
