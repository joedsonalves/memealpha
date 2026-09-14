---
tags: [decisao]
---

# ADR 030 — Configuração por categoria: o desenho, antes de precisar dele

**Contexto:** a pergunta foi "por que as configurações das outras categorias não estão no
dashboard?". A resposta honesta é que **duas das três não compram nada**, então não existe o que
configurar — criar um campo "stake do lançamento" hoje seria um botão que não liga em lugar nenhum,
o que é pior do que não ter.

## O que existe hoje, e por que a confusão é legítima

| | compra? | entrada | tamanho | saída |
|---|---|---|---|---|
| **Sinal de baleia** | sim | `Compra (sinal de baleia)` | `Stake (sinal de baleia)` | `Venda (token comum)` |
| **Projeto listado** | sim, pela mesma porta | *compartilha* | *compartilha* | `Projeto listado` |
| **Lançamento** | **não** | — | — | — |

O projeto listado **não é uma categoria separada**: é um desvio de saída sobre o mesmo trade. Entra
pelo sinal de baleia, com o mesmo stake, e só troca a regra de venda. O lançamento tem só o grupo
`Observação de lançamentos (não compra)`, que controla coleta — quantos por ciclo, de quanto em
quanto tempo reamostrar, por quantos dias — e não operação.

Os rótulos dos grupos passaram a nomear a estratégia à qual pertencem, justamente para isso não
precisar ser perguntado de novo.

## O desenho para quando houver mais de uma categoria operando

**Decidido agora, implementado quando a segunda categoria comprar.** Fica escrito porque é barato
desenhar antes e caro retroajustar depois.

**1. Dois tipos de parâmetro, não um.**

- **Compartilhado com sobrescrita por categoria**: stake %, teto, mínimo, reserva, trailing,
  carência, take-profit. Existe um valor global e, opcionalmente, um valor por categoria. Sem
  sobrescrita, a categoria usa o global — assim não se duplicam 33 campos por categoria no
  formulário.
- **Exclusivo da categoria**: `min_baleias` só faz sentido para o sinal de baleia; um eventual
  "bundlers máximo" só faz sentido para lançamento. Esses não têm valor global.

**2. Mecanismo:** a tabela `settings` ganha uma coluna `categoria` (nula = global). A busca é
`(chave, categoria)` e, não achando, cai em `(chave, NULL)`. A assinatura vira
`settings.get(session, chave, categoria=None)` — as chamadas existentes continuam funcionando sem
mudança, que é o que permite migrar aos poucos.

**3. No dashboard:** um seletor de categoria no topo do formulário. Mostra o valor efetivo e marca
quais estão sobrescritos, com um botão para voltar ao global. Campos exclusivos só aparecem na
categoria deles.

**4. A checagem de coerência passa a rodar por categoria.** `backend/coerencia.py` hoje olha um
conjunto só; com categorias, cada uma tem o seu — e aparece um tipo novo de incoerência: duas
categorias disputando o mesmo caixa.

## A interação que precisa ser resolvida junto

O [[ADR 028 - Rumo, categoria CoinMarketCap, carteiras por rede e modo observacao]] já registra que
a banca vai virar **uma por rede**. Somando as duas coisas, aparece uma matriz categoria × rede, e
ela explode rápido: 3 categorias × 4 redes = 12 bancas, o mesmo erro do
[[ADR 025 - Banca unica, regra das baleias do top 30 e configuracao editavel|desenho antigo]] que
picotava 15 trades em 8 bancas e não respondia nada.

**Proposta a confirmar quando chegar a hora:** uma banca por **categoria** (é onde a comparação de
desempenho interessa), e dentro dela um saldo por rede, que é uma restrição operacional e não uma
unidade de medida. Assim se responde "a estratégia de lançamento ganha dinheiro?" sem precisar
somar quatro bancas antes.

## Enquanto isso

Nada disso entra agora. O lançamento está em observação justamente para descobrir se merece virar
categoria operante — e se os números disserem que não, metade deste ADR nunca precisa ser
construída.
