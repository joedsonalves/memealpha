---
tags: [medicao]
---

# Alvo de venda do lançamento: segurar até +3000%, depois trailing sobre o excedente

**Registrado em 15/09/2026**, a pedido do usuário, que a tinha dito em sessões anteriores e notou
que ela não estava escrita em lugar nenhum. Estava certo: não estava. O que existia eram três
fragmentos soltos, nenhum deles ligado à categoria de lançamento (ver "De onde isso veio" abaixo).

> **Implementada em 15/09/2026**, ver [[../decisoes/ADR 032 - Categoria de compra de lancamento, patamar de 3000% e devolucao do excedente]].
> A categoria existe no código, nasce desligada, e as perguntas abertas desta nota continuam abertas.

## A regra, como o usuário a enunciou

Comprar o lançamento e **segurar sem nenhuma saída até +3000%**. A partir daí, trailing que tolera
devolver **50% do que foi ganho acima dos 3000%**. O caso que a inspirou é o FLYBRAIN.

Aritmética dela, para não restar dúvida sobre o que "50%" significa aqui:

| pico | excedente acima de +3000% | devolve 50% | fecha em | queda de PREÇO desde o pico |
|---|---|---|---|---|
| +3500% (36x) | 500 pontos | 250 | +3250% (33,5x) | −6,9% |
| +5000% (51x) | 2000 pontos | 1000 | +4000% (41x) | −19,6% |
| +10000% (101x) | 7000 pontos | 3500 | +6500% (66x) | −34,7% |
| +27200% (273x, FLYBRAIN em t+60min) | 24200 pontos | 12100 | +15100% (152x) | −44,3% |

**Isto é uma terceira leitura**, diferente das duas que já apareceram no projeto — e é justamente o
tipo de ambiguidade que já custou uma discussão inteira aqui:

- **50 pontos fixos** (o que está implementado no ADR 029): pico em +1060% fecha em +1010%, que em
  preço é −4,3% e aperta conforme o ganho cresce.
- **50% do preço a partir do pico**: pico em +1060% fecha em +480%.
- **50% do excedente acima do patamar** (esta): o piso acompanha o ganho, e a folga em preço
  *cresce* com o tamanho do movimento — 6,9% num 36x, 44% num 273x.

## O que a medição diz sobre ela

De **909 lançamentos observados com pico medido**, o maior pico foi **15,21x (+1421%)** e
**nenhum chegou a 31x (+3000%)**:

| alvo | quantos | % |
|---|---|---|
| ≥2x | 52 | 5,7% |
| ≥3x | 24 | 2,6% |
| ≥5x | 5 | 0,55% |
| ≥10x | 2 | 0,22% |
| **≥31x (+3000%)** | **0** | **0,00%** |

Consequência direta: **do jeito que está enunciada, a regra nunca venderia**. O trailing só liga
depois do patamar, e o patamar não foi atingido uma única vez na amostra. Para 99,9% dos casos a
regra não diz nada sobre quando sair — e é o mesmo risco já registrado no ADR 029 ("a categoria
nunca vende no prejuízo").

Isso **não invalida a tese**, porque a amostra é justamente a que o commit `f55ee0b` mostrou estar
torta: 91% dela vinha da Pons V2, a fábrica que quase nunca produz token que alguém queira comprar.
O FLYBRAIN, que fez 190x entrando 1h depois do lançamento, nem sequer está nessa amostra — ele foi
descoberto pelas baleias, 40h depois de nascer. Medir a regra exige antes uma amostra vinda de onde
os vencedores nascem.

## A pergunta que falta responder antes de ligar isso

**O que fecha os outros 99,9%?** Três caminhos possíveis, nenhum decidido:

1. **Nada fecha** — aceitar que a posição de lançamento vai a zero na maioria das vezes, e que o
   ganho vem do 1-em-mil. Com 5% da banca por entrada isso quebra rápido; exige stake muito menor
   para a categoria (é exatamente o que o ADR 030 desenhou: parâmetro exclusivo por categoria).
2. **Stop-loss ou time-stop só desta categoria** — corta o que morreu e segura o que anda. Precisa
   saber quanto tempo dar: o lançamento mediano da Pons V2 tem 1,4 hora de negociação e depois
   simplesmente para de existir.
3. **Patamar menor** — +900% já teria capturado 2 dos 909, +400% capturaria 5. É a mesma pergunta
   que o usuário levantou em 14/09 ao pedir o estudo de ATH: "hoje eu coloquei em 3000 mas posso
   decidir aumentar com base no que encontrarmos" — e nunca foi respondida com dado.

## De onde isso veio (os três fragmentos que existiam)

- **O número 3000** nasceu do critério de venda da estratégia de baleia: *"o critério é se as 3
  baleias venderem ou a cripto já estiver com 3000% de lucro, então realizar"*. Ele sobrevive hoje
  como o **default de `take_profit_pct` (30.0 = +3000%)** em `backend/settings.py`, no grupo "Venda
  (token comum)" — e está **desligado** (valor 0.0) desde a auditoria de coerência, que mostrou o
  take-profit anulando o trailing.
- **O formato "segura até o patamar, depois trailing"** foi dito para a categoria CoinMarketCap:
  *"hold até atingir 1000%, quando atingir 1000% então a partir daí adicionamos trailing-stop de
  50%"*, com o exemplo de 1060 → 1010. Virou o ADR 029, com o recuo contado em **pontos**.
- **O pedido de calibrar o número com dado** apareceu no pedido do estudo de ATH das fábricas da
  Robinhood Chain: *"pra termos um parâmetro futuramente de venda que hoje eu coloquei em 3000"*.

Nenhum dos três estava ligado à **compra de lançamento** — e o usuário corrigiu, em 15/09, a
leitura de que esta regra seria a junção deles: **não é**. A categoria de lançamento é outra
história, e o FLYBRAIN é a prova: ele fez **+380.000% de ATH sem nunca entrar em CoinMarketCap**,
então a regra de projeto listado não o alcançaria, e o patamar de 3000% existe justamente para
pegar um bicho desses. Os três fragmentos explicam de onde vieram os números; não explicam a
categoria.

Ver [[Lancamento vale a pena comprar as cegas]], [[Quanto sobe depois que o bot entra]],
[[../decisoes/ADR 029 - Categoria projeto listado, recuo contado em pontos]] e
[[../decisoes/ADR 030 - Configuracao por categoria, desenho antes de precisar]].
