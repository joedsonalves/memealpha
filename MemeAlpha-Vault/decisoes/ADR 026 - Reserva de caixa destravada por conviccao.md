---
tags: [decisao]
---

# ADR 026 — Reserva de caixa, destravada por convicção

**Contexto:** duas travas de risco pedidas depois do [[ADR 025 - Banca unica, regra das baleias do top 30 e configuracao editavel]]:
reserva de caixa ("nunca usar os últimos X% da banca, pra sempre sobrar bala pra um sinal forte") e
stake escalonado por convicção ("2 baleias entra com 1x, 3+ entra com 2x").

**A tensão que apareceu ao implementar:** as duas frases acima se contradizem. Se a reserva **nunca**
é usada, ela não é bala para um sinal forte — é caixa morto, e o sinal forte chega e encontra a
mesma banca vazia. A reserva só cumpre o propósito declarado se existir alguma condição que a
destrave.

**Decisão:** quem destrava a reserva é a **convicção**. Sinal normal enxerga só o caixa acima do
piso; sinal convicto (N+ baleias no mesmo token) enxerga o caixa inteiro. As duas funcionalidades
viraram uma coisa só — que é o que a intenção original já pedia, sem que estivesse escrito assim.

Configurável: `reserva_liberada_na_conviccao` desligado volta a reserva a ser um piso duro que nada
atravessa. Fica como opção porque "nunca gastar os últimos 20%" é uma política defensável — só não
é a que a frase original descrevia.

## Como o tamanho da entrada é calculado agora

```
convicto   = n_baleias >= conviccao_min_baleias
disponivel = caixa inteiro (se convicto e reserva liberada)
             caixa - (banca_inicial * reserva_caixa_pct) (caso contrário)
mult       = stake_multiplicador_conviccao se convicto, senão 1

entrada = min( disponivel * stake_pct * mult,
               stake_teto_usd * mult,
               liquidez_do_pool * 1%,
               disponivel )
```

Três detalhes deliberados:

1. **O multiplicador vale para a % E para o teto.** Dobrar a fatia e deixar o teto cortar a metade
   extra de volta não dobraria nada — com 5% de $10.000 e teto de $500, os dois batem no mesmo
   número, e o multiplicador seria decorativo.
2. **O limite de liquidez NÃO é multiplicado.** Convicção é opinião; liquidez de pool é fato. Uma
   ordem grande demais para o pool não seria executável no mundo real, e o slippage modelado
   viraria ficção.
3. **A reserva é uma fatia da banca INICIAL, não do caixa atual.** Reservar um percentual do que
   sobra nunca chega a zero — a cada compra o piso desce junto, e a trava não trava nada. Com piso
   fixo dá para dizer a frase que interessa: "os últimos $2.000 não entram em trade nenhum".

## Valores iniciais (CHUTE INICIAL, editáveis no dashboard)

| | |
|---|---|
| `reserva_caixa_pct` | 20% → $2.000 de $10.000 |
| `conviccao_min_baleias` | 3 |
| `stake_multiplicador_conviccao` | 2x |

Com isso: 2 baleias e caixa cheio entra com $400; 3 baleias entra com $1.000 (5% × 2 sobre o caixa
inteiro, teto $500 × 2). Com o caixa em $2.000, sinal normal não compra nada e sinal convicto ainda
entra com $200.

**Nota sobre `conviccao_min_baleias`:** ele precisa ser maior que `min_baleias`, senão todo sinal é
convicto e o multiplicador vira só um stake maior com nome bonito. O backend **avisa** e não
bloqueia (`_avisos_de_config` em `backend/api.py`) — travar a configuração do usuário na marra é
pior do que deixar ele ver o efeito. Hoje isso é relevante porque `min_baleias=2` e três baleias no
mesmo token **nunca** foram observadas em 3 dias (ver
[[../medicoes/Quantas baleias do topo concordam de verdade]]) — ou seja, o caminho convicto
provavelmente vai ficar adormecido até a coleta densa provar o contrário. Está ligado assim de
propósito: é a hipótese sendo testada, não um número já validado.
