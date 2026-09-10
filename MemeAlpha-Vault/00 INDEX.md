\# MemeAlpha — Índice

Cérebro do projeto. Consultar antes de mexer, atualizar na mesma entrega que gerou o aprendizado.

## O que é o MemeAlpha

Bot de trade de memecoins que:
- trackeia baleias/traders de referência no [fomo.family](https://fomo.family/) e cruza quantos estão comprando vs. vendendo cada token;
- antes de qualquer sinal virar operação, checa concentração de holders no [bubblemaps.io](https://v2.bubblemaps.io/) para descartar scam/rug;
- roda pesquisa via Claude Code (elevado, `--dangerously-skip-permissions`) duas vezes por dia: uma sobre o estado das memecoins já trackeadas, outra caçando lançamentos novos para sniping;
- opera com banca fictícia enquanto o app está em desenvolvimento, registrando histórico e métricas de acerto.

## Mapa

- [[Arquitetura]] — como as peças se encaixam
- `decisoes/` — decisões e a alternativa recusada
- `regras/` — as poucas regras que governam tudo
- `armadilhas/` — o que já sabemos que quebra, abrir antes de mexer na área
- `medicoes/` — perguntas em aberto com método definido, ainda sem número
- `sessoes/` — histórico de sessões e deliberações (inclusive as do Conselho, quando acionado)

## Fora deste vault

- `PRD.md` (raiz do repo) — escopo e requisitos do produto
- `CLAUDE.md` (raiz do repo) — notas técnicas para sessões futuras
- Conselho de conselheiros (adaptado para cripto/finanças) vive em `CLAUDE-CONCIL/`, fora deste repo — é uma ferramenta de apoio ao desenvolvimento, não um componente do bot em runtime, e só é acionado quando solicitado explicitamente.
