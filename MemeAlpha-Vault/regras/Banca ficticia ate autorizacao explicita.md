---
tags: [regra]
---

# Banca fictícia até autorização explícita

O app opera com dinheiro simulado (banca fictícia) durante todo o desenvolvimento. Nenhuma
execução de compra/venda real, nenhuma conexão de carteira com fundos reais, entra em cena sem
pedido explícito do usuário — não é uma decisão que o bot ou uma sessão de desenvolvimento toma
sozinha.

**Por quê:** o app está em fase inicial, sujeito a muitos erros; o dinheiro real só entra depois
que a taxa de acerto simulada (ver `medicoes/`) justificar o risco.

**Como aplicar:** qualquer código que assine ou envie uma transação on-chain real é fora de escopo
até essa autorização existir. Toda a lógica de trade escreve no ledger simulado, nunca em uma
carteira de verdade.
