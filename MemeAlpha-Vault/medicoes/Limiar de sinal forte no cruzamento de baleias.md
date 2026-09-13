---
tags: [medicao]
---

# Qual é o limiar de "sinal forte" em cada categoria?

Desde o PRD v2 (ver [[../decisoes/ADR 008 - Duas categorias de sinal, Urgente e Cruzamento]]) isso
virou duas perguntas separadas:

- **Cruzamento:** o PRD já trava um ponto de partida (score ≥ +0.60 compra, ≤ −0.50 venda, mínimo
  de 4 carteiras com independência somada ≥ 3.0) — mas esses números são um chute inicial
  razoável, não um resultado medido.
- **Urgente:** que nível de "lucro comprovado" qualifica uma carteira como gatilho? Ainda não
  definido em número.

**Método:** os dois só se decidem de verdade depois de rodar a banca fictícia por um período e
comparar configurações diferentes contra o PnL simulado resultante, por categoria — não travar um
número agora por achismo. Ver [[Historico de pesquisa e sniping]] para onde esse histórico fica
registrado.

---

**Encerrada pelo [[../decisoes/ADR 025 - Banca unica, regra das baleias do top 30 e configuracao editavel|ADR 025]]:** a categoria Cruzamento (score ponderado com decay) deixou de existir. A pergunta equivalente na dinâmica nova é mais simples e está aberta: **quantas baleias do top N concordando é sinal de verdade, e não coincidência?** Começou em 2, editável no dashboard (`min_baleias`). Método: com trades suficientes, comparar o resultado por número de baleias do sinal — a informação está em `Position.signal_wallet_ids`.
