---
tags: [decisao]
---

# ADR 032 — Categoria "lançamento": compra o token recém-nascido, segura até +3000%, depois devolve metade do excedente

**Decisão (15/09/2026):** existe agora uma **segunda categoria que compra**. Ela entra em token
recém-lançado, com **stake fixo e pequeno em dólar**, e a saída é a regra que o usuário vinha
enunciando desde sessões anteriores sem que ela estivesse escrita em lugar nenhum:

> segura sem nenhuma saída até **+3000%**; a partir daí, tolera devolver **50% do que foi ganho
> acima dos 3000%**.

Piso = `patamar + (ganho_do_pico − patamar) × (1 − devolução)`. Com os defaults: pico em +5000%
fecha em +4000%; pico em +10000% fecha em +6500%.

Ela **nasce desligada** (`lancamento_comprar` = não). Ligar é decisão do usuário, no dashboard.

## Prioridade do projeto (15/09/2026)

O usuário registrou, com estas palavras, que **esta é a categoria de maior valor do MemeAlpha**.
Isso contraria o que os números isolados sugeririam — a estratégia de baleia é a que opera e a de
lançamento nunca comprou nada —, e o motivo é o tamanho da cauda: entrando cedo, o FLYBRAIN dava
190x em uma hora e fez +380.000% de ATH, enquanto o bot atrás de baleia tem pico mediano de +30%
desde a entrada.

Consequência prática: quando houver escolha de onde gastar esforço, ela vem primeiro. E o caminho
crítico dela é **um número só** — o limiar de volume dos primeiros minutos (ver
`../medicoes/Sinal de vida nos primeiros minutos do lancamento.md`). Todo o resto (saída, stake,
filtros, tetos) já está implementado e desligado.

## Por que não é a categoria de projeto listado (ADR 029)

Foi essa a confusão que motivou o registro. São duas regras parecidas de forma e opostas de
efeito:

| | projeto listado (ADR 029) | lançamento (esta) |
|---|---|---|
| quem entra | token com rank de mercado / em CEX | token de minutos de vida |
| porta de entrada | o mesmo sinal de baleia | descoberta do lançamento |
| patamar | +1000% | +3000% |
| depois do patamar | recuo de **50 pontos** | devolve **50% do excedente** |
| folga em preço no pico de 51x | −0,9% | −19,6% |

O **FLYBRAIN fez +380.000% de ATH sem nunca entrar em CoinMarketCap** — é exatamente o bicho que
a regra dos 3000% mira, e é exatamente o que o recuo de 50 pontos do ADR 029 fecharia no primeiro
solavanco. Por isso o recuo em pontos ficou onde estava e aqui a devolução é proporcional: quanto
maior o movimento, mais folga o trade ganha.

## O que está medido contra ela (e foi implementado mesmo assim)

De **909 lançamentos observados com pico medido, o maior foi 15,21x** e **nenhum chegou aos 31x**
do patamar. Ou seja: com a amostra de hoje, a regra nunca teria vendido — e, sem stop-loss e sem
time-stop, **a posição que não alcança o patamar não tem saída nenhuma**.

Isso está implementado assim de propósito, porque é a regra como foi enunciada, e porque a amostra
que produz esse número é a enviesada pela Pons V2 (91% dela), a fábrica que quase nunca produz
token que alguém queira comprar — ver `medicoes/Alvo de venda do lancamento - 3000% e trailing
sobre o excedente.md`. A auditoria de coerência levanta isso como **erro** assim que a categoria é
ligada, em vez de esconder.

**A alternativa recusada:** esperar a amostra boa antes de escrever o código. Recusada pelo
usuário com um motivo prático — *"tenho receio que numa próxima sessão você esqueça novamente"*.
Código que existe e tem bug é corrigível; regra que só existe na conversa se perde. O preço aceito
é que a primeira versão vai ter defeito.

## Como ficou, em peças

- **`backend/lancamento.py`** — candidatos, compra e a regra de saída. É o único lugar onde a
  regra dos 3000% vive.
- **`backend/simulation.py`** — ganhou `categoria` e `size_usd_fixo`. A **banca continua sendo uma
  só** (ADR 025): as duas categorias dividem o mesmo caixa. Banca por categoria é o desenho do
  ADR 030 e continua não feito.
- **`backend/runner.py`** — `check_exits` agora tem **três regimes** que não se misturam (token
  comum, projeto listado, lançamento), e a compra de lançamento roda logo depois da observação,
  que é quem registra os tokens novos do ciclo.
- **Configuração** — dois grupos novos no dashboard, "Compra (lançamento)" e "Venda (lançamento)".
  Nenhum parâmetro é compartilhado com a estratégia de baleia: stake, tetos, stop-loss e time-stop
  são exclusivos.
- **Preço** vem da **Mobula**, não do fomo.family: token de minutos de vida muitas vezes ainda não
  existe na página do site, e foi pela Mobula que ele foi descoberto.

## Testado assim

- `python -m scripts.cenarios_banca` ganhou o cenário 8, que compra dois lançamentos num banco
  temporário e passa o preço por dois caminhos: o bicho raro (sobe a 51x, volta a 41x → vende em
  +3980%, $1 vira $40,59) e o caso de 999 em 1000 (sobe 20% e morre → **segue aberta**, que é o
  buraco desta regra, mostrado em vez de escondido).
- O caminho de compra inteiro (filtros → Mobula → Scam Gate → entrada) foi rodado contra uma
  **cópia** do banco de produção, com a categoria ligada só na cópia: 7 candidatos, 3 comprados a
  $1 cada, todos com 14-15 minutos de vida e veredito SUSPECT por falta de histórico. O banco de
  produção não foi tocado e a categoria segue desligada nele.

## Decisões menores que ficaram tomadas aqui

1. **Stake fixo em dólar, não % da banca.** A tese é bilhete de loteria: muitas entradas pequenas
   e iguais. O default é $1, e o atrito nesse tamanho é de **11%** (gás nas duas pernas + DEX) —
   a auditoria avisa.
2. **A checagem anti-scam sempre roda e sempre fica registrada**, porque é regra do vault. O que é
   configurável é só se um `BLOCKED` impede a compra (`lancamento_scam_gate_bloqueia`, ligado). Na
   prática, lançamento com menos de 6h cai em `INSUFFICIENT_HISTORY` → `SUSPECT`, que não bloqueia;
   e quando o histórico existe, o top 10 de um token recém-nascido concentra ~100% do supply, o que
   é como a fábrica emite, não sinal de fraude.
3. **Posição aberta bloqueia entrada em qualquer categoria.** A regra do vault fala em "a carteira
   simulada já está posicionada naquele token", não em "posicionada por esta estratégia" — com duas
   categorias comprando a mesma banca, filtrar por categoria compraria o mesmo token duas vezes.
4. **Filtro de fonte default = `curada`.** Medido na mesma rede: a lista curada do site dobra a
   taxa de ≥1,5x (4,6% → 14,4%). O efeito colateral é que, com idade máxima de 30 minutos, hoje
   quase não há candidato — a lista curada troca de item devagar.

## O que ainda falta (sabido, não esquecido)

- **O que fecha os 99,9% que não chegam ao patamar.** Três caminhos na nota de medição: nada
  fecha (e o stake tem que ser minúsculo), stop/time-stop só desta categoria, ou patamar menor.
- **Critério de entrada de verdade.** Hoje a entrada é "é novo, veio da fonte certa" — não há
  critério que separe vencedor de cemitério, porque o único que discrimina (holders aos 30min)
  chega depois do pico em 57% dos casos.
- **O gate de validação (PRD.md §10) não cobre a categoria nova.** Ele roda sobre
  `simulation.CATEGORIA` (baleias); uma sequência ruim de lançamentos não desliga a categoria
  sozinha.
- **Latência.** O candidato é visto no ciclo do runner (300s). Para uma categoria que corta em 30
  minutos de vida, isso é uma fatia grande do prazo.

Ver [[ADR 029 - Categoria projeto listado, recuo contado em pontos]],
[[ADR 030 - Configuracao por categoria, desenho antes de precisar]],
[[ADR 025 - Banca unica, regra das baleias do top 30 e configuracao editavel]] e
[[../medicoes/Alvo de venda do lancamento - 3000% e trailing sobre o excedente]].
