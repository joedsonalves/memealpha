---
tags: [medicao]
---

# O limiar de confiança do Snipe Discovery (0.5) está calibrado certo?

Na primeira rodada real (ver [[../decisoes/ADR 019 - Primeira pesquisa real, dois bugs corrigidos]]),
os 3 candidatos encontrados vieram com confidence 0.35, 0.30 e 0.10 - todos abaixo do
`SNIPE_MIN_CONFIDENCE` (0.5) - então nenhum virou `SnipeTarget`.

**Método:** acompanhar várias rodadas (o histórico de `research_runs` já grava tudo, inclusive os
descartados por confiança baixa - não só os que viram `SnipeTarget`) antes de decidir se 0.5 é alto
demais (perdendo candidato razoável) ou se o modelo é naturalmente conservador nessa tarefa (e 0.5
está certo). Não ajustar por achismo depois de uma rodada só.
