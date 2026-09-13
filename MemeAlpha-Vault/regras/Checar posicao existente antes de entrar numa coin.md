---
tags: [regra]
---

# Checar posição existente antes de entrar numa coin

Antes de qualquer sinal virar uma nova ordem simulada, o bot confere se a
carteira simulada já está posicionada naquele token (por endereço de contrato — ver
[[Nunca identificar token por ticker, so por endereco de contrato]]). Essa checagem roda **antes**
do Scam Gate, por ser mais barata e rápida.

**Por quê:** evita duplicar entrada numa posição já aberta e evita gastar tempo de checagem
anti-scam num token cuja resposta já seria "não compra, já temos".

**Como aplicar:** hoje a checagem é binária — token com posição aberta é ignorado
(`simulation.tem_posicao_aberta`). "Reforçar" e "reduzir" continuam previstos no `PRD.md` §3 e o
código de compra já sabe somar numa posição existente, mas nada chama isso ainda.
