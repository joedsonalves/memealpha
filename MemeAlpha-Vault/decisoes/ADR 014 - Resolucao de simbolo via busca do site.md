---
tags: [decisao]
---

# ADR 014 — Resolução de símbolo → contrato via busca do site

**Contexto:** monitorando o loop rodando, encontrei que só 3,4% dos `wallet_actions` capturados
estavam resolvendo pra um contrato (a maioria "ETH", já descartado pelo filtro de memecoin - ver
[[ADR 013 - Filtro de memecoin e amostragem do fundo do leaderboard]]). O motivo: eu só resolvia
símbolo → contrato usando os links `/tokens/` que já estavam por acaso na mesma página do perfil
(posições atuais + sidebar de trending) — a maioria dos símbolos do histórico de swaps não tem
link nenhum na página.

**Decisão:** o fomo.family tem uma busca de verdade (`input[placeholder="Search for tokens or
traders..."]`). `backend/fomo_client._search_token_on_page()` usa essa busca como fallback: seta o
valor via o setter nativo do `HTMLInputElement` + dispara `input` (setar `.value` direto ou usar
`type()` simples não funciona — testado manualmente antes de escrever isto), espera o dropdown
atualizar, e confere se sobrou exatamente **um** contrato com aquele símbolo exato.

**Verificado na prática:** buscar "STONK" troca a lista de `/tokens/` da página (29 → 25 links,
com STONK aparecendo como entrada nova) — não é só reaproveitar a sidebar de trending, é busca de
verdade. Resultado: taxa de resolução de um perfil de teste subiu de ~3% pra 52% (13 de 25 swaps).

**Risco aceito, igual ao resto do projeto:** se a busca devolver mais de um contrato distinto pro
mesmo símbolo (colisão de ticker — Robinhood Chain é permissionless), a função **não resolve** em
vez de arriscar. Alguns símbolos genuinamente não têm resultado na busca (ex.: "PURR" no teste) —
ficam sem sinal, o que é o comportamento seguro, não um bug.

**Custo:** cada símbolo não encontrado nos links já presentes na página custa ~1,5-2s de busca.
Cache em memória (`_symbol_search_cache`, válido durante a execução do processo) evita buscar o
mesmo símbolo duas vezes no mesmo ciclo — vários wallets costumam ter comprado o mesmo token em
alta. Efeito colateral: ciclos podem passar dos 600s configurados no primeiro ciclo (cache frio);
não é bug, só faz o loop rodar um pouco mais devagar que o nominal até o cache esquentar.
