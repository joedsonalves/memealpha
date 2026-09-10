---
tags: [regra]
---

# Checar posição existente antes de entrar numa coin

Antes de qualquer sinal (Urgente ou Cruzamento) virar uma nova ordem simulada, o bot confere se a
carteira simulada já está posicionada naquele token (por endereço de contrato — ver
[[Nunca identificar token por ticker, so por endereco de contrato]]). Essa checagem roda **antes**
do Scam Gate, por ser mais barata e rápida.

**Por quê:** evita duplicar entrada numa posição já aberta e evita gastar tempo de checagem
anti-scam num token cuja resposta já seria "não compra, já temos".

**Como aplicar:** o resultado dessa checagem não é só "bloqueado/permitido" — pode virar "ignorar",
"reforçar posição" ou "reduzir posição", dependendo de como cada categoria for configurada. Ver
`PRD.md` §3.
