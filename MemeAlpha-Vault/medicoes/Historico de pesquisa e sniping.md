---
tags: [medicao]
---

# Onde fica o histórico de pesquisa e de caça de sniping

O usuário pediu logs/histórico para: (1) medir grau de assertividade do tracking de baleias na
banca fictícia, e (2) comparar quais fontes renderam os melhores achados de sniping, para otimizar
a busca com o tempo.

**Método:** ainda não implementado — vai virar tabela(s) no storage do bot (ex.: SQLite) com, no
mínimo, timestamp, fonte, sinal gerado, decisão tomada, resultado simulado. Este arquivo é o
lembrete de que a métrica de "melhor configuração" e "melhor fonte" depende desse histórico
existir antes de poder ser respondida — ver `PRD.md` para o desenho de dados.
