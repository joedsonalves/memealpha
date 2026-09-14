---
tags: [decisao]
---

# ADR 029 — Categoria "projeto listado": segura até o patamar, depois recuo em pontos

**Decisão:** token que é projeto listado (tem rank de mercado e/ou está em exchange centralizada)
sai da lógica de curto prazo. Ele é **segurado sem trailing, sem take-profit e sem time-stop** até
atingir o patamar (+1000% por padrão). Depois do patamar, fecha quando o **ganho recuar 50 pontos
percentuais** abaixo do pico.

Tudo configurável no dashboard, grupo "Projeto listado": patamar, pontos de recuo, se a categoria
está ativa, e se a saída da baleia é ignorada.

## O recuo é em PONTOS, e isso foi escolha consciente

Pico em +1060% com 50 pontos fecha em +1010%. Medido: em preço isso é uma queda de **4,3%** — e o
efeito se aperta conforme o ganho cresce, porque 50 pontos viram fatia cada vez menor do preço:

| pico | fecha em | preço | queda de preço |
|---|---|---|---|
| +1060% | +1010% | 11,10x | −4,3% |
| +5000% | +4950% | 50,50x | **−0,98%** |

A alternativa (50% **do preço** a partir do pico) poria o piso em +480% no primeiro caso. As duas
leituras foram apresentadas com a aritmética, e a escolha pelos pontos foi do usuário. Está
registrado aqui porque, se um dia a categoria fechar posições cedo demais, **esta é a primeira
coisa a revisitar** — e o campo já é editável, não precisa mexer em código.

## Como o bot sabe que o token é listado

`launchpad.eh_projeto_listado()` usa a Mobula: token com `rank` de mercado e/ou `cexs` não vazio.
A distinção é limpa:

| token | rank | exchanges |
|---|---|---|
| LINK | 17 | 5 |
| SOL | 6 | 5 |
| FLYBRAIN (memecoin de 4 dias) | — | 0 |

**Ressalva:** isto é a base agregada da Mobula, **não a CoinMarketCap literalmente**. Correlaciona
fortemente, mas quem quiser o veredito exato da CMC precisa da API deles, que pede chave própria.
O resultado fica em cache no token e só revalida a cada 24h — listagem muda de mês em mês.

## A saída da baleia é ignorada nesta categoria (por padrão)

Se a tese é o projeto e não a baleia, a venda dela não deveria fechar a posição. Fica como
`listado_ignora_saida_de_baleia`, ligado por padrão e desligável — porque é uma inferência sobre a
intenção, não algo que foi dito explicitamente.

## Risco conhecido

A categoria nunca vende no prejuízo: sem stop-loss e sem time-stop, um token listado que caia 90%
fica em carteira indefinidamente, porque só o patamar de +1000% destrava qualquer proteção. É
coerente com "projeto sólido, segura", mas é preciso saber que é isso que está escrito. Se
incomodar, o caminho é ligar um stop-loss só para esta categoria - hoje ele não existe separado.

Ver [[ADR 028 - Rumo, categoria CoinMarketCap, carteiras por rede e modo observacao]] e
[[../medicoes/Trailing da categoria CoinMarketCap, pontos ou preco]].
