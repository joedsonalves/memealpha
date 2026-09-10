---
tags: [regra]
---

# O Conselho (CLAUDE-CONCIL) só roda quando o usuário pedir

O conselho adaptado para cripto/finanças é uma ferramenta de apoio ao *desenvolvimento* do bot, não
um componente do bot em produção. Ele não é acionado automaticamente por nenhuma rotina do
MemeAlpha.

**Por quê:** é uma ferramenta pesada (várias chamadas de LLM) e de uso deliberado — o usuário quer
decidir quando gastar esse ciclo, não que vire uma dependência silenciosa.

**Como aplicar:** nunca chamar o conselho a partir de um agendador, hook ou pipeline automático do
MemeAlpha. Ele vive fora deste repositório e é invocado manualmente.
