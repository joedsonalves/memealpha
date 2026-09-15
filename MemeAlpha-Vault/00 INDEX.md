\# MemeAlpha — Índice

Cérebro do projeto. Consultar antes de mexer, atualizar na mesma entrega que gerou o aprendizado.

## O que é o MemeAlpha

Bot de trade de memecoins que:
- trackeia baleias/traders de referência no [fomo.family](https://fomo.family/) e cruza quantos estão comprando vs. vendendo cada token;
- antes de qualquer sinal virar operação, checa concentração de holders no [bubblemaps.io](https://v2.bubblemaps.io/) para descartar scam/rug;
- roda pesquisa via Claude Code (elevado, `--dangerously-skip-permissions`) duas vezes por dia: uma sobre o estado das memecoins já trackeadas, outra caçando lançamentos novos para sniping;
- opera com banca fictícia enquanto o app está em desenvolvimento, registrando histórico e métricas de acerto.

## Prioridade atual (15/09/2026)

**A categoria de compra de lançamento** — decisão do usuário. Ela existe em código e está
desligada; falta um número para ligá-la: o limiar de volume dos primeiros minutos que separa
vencedor de cemitério. A coleta desse dado já roda em toda observação nova (retrato precoce aos 5
minutos), e começa a valer no próximo restart do runner.

- a regra da categoria: [[decisoes/ADR 032 - Categoria de compra de lancamento, patamar de 3000% e devolucao do excedente]]
- o que falta medir: [[medicoes/Sinal de vida nos primeiros minutos do lancamento]]
- de onde veio o número 3000: [[medicoes/Alvo de venda do lancamento - 3000% e trailing sobre o excedente]]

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
