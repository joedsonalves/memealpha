---
tags: [medicao]
---

# O leaderboard visível pode não conter carteiras Emergentes de verdade

Depois de mudar a amostragem do perfil pra pegar metade do topo e metade do fundo do leaderboard
(top 150) por ciclo — ver [[../decisoes/ADR 013 - Filtro de memecoin e amostragem do fundo do leaderboard]] —
as carteiras do fundo (rank ~90-100) ainda tinham milhares de seguidores (6.9K-21K), bem acima do
limiar de 500 da categoria Emergentes (`EMERGENTE_MAX_FOLLOWERS`).

**Hipótese:** estar no top 150 de PnL absoluto do fomo.family já é, por si só, um nível de
visibilidade que praticamente garante milhares de seguidores — ou seja, o leaderboard pode
simplesmente não ser a fonte certa pra achar carteiras "hábeis mas ainda não seguidas".

**Método pra resolver:** precisa de outra fonte de descoberta — candidatas: lista de
compradores/vendedores de um token específico (nas páginas de token, "buyers"/"sellers" — pode
conter carteiras pequenas que nunca aparecem no leaderboard geral), listas de membros de clã, ou
uma amostra de carteiras vistas nas transações de tokens em alta que ainda não estão no leaderboard
top 150. Ainda não implementado - ver `PRD.md` §2.2.

---

**Encerrada pelo [[../decisoes/ADR 025 - Banca unica, regra das baleias do top 30 e configuracao editavel|ADR 025]]:** a categoria Emergentes saiu junto com as cinco categorias. O bot agora olha só o topo do ranking, de propósito. Se um dia a tese da carteira pequena e habilidosa voltar, esta nota explica por que ela nunca chegou a ser testada.
