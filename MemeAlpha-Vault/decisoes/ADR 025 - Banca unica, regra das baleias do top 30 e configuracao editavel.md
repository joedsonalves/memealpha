---
tags: [decisao]
---

# ADR 025 — Banca única, regra das baleias do top N, e configuração editável no dashboard

**Contexto:** depois da Run 1 ([[../medicoes/Run 1 - resultado das categorias A-B]]) ficou claro
que o desenho estava burocrático demais para o que ele entregava: 5 categorias × 2 portfólios = 8
bancas isoladas, 15 trades fechados no total. Dividir uma amostra já minúscula por 8 não responde
pergunta nenhuma — só produz oito ruídos. Somado a isso, o usuário não tinha onde ligar, desligar
ou ajustar nada sem editar código, e a pesquisa por IA rodava sozinha sem ele nunca ver a resposta.

**Decisão:** uma estratégia, uma banca, tudo configurável pela tela.

## 1. Uma banca só

As 8 `FictitiousWallet` viraram uma (`category="baleias"`, `portfolio="A"`). As colunas
`category`/`portfolio` continuam no schema para o histórico arquivado continuar legível, mas nada
novo usa. Saíram junto: portfólios A/B, comparação A vs B, e as categorias urgente, emergentes,
cruzamento, sniping e relâmpago.

**Alternativa recusada — manter A/B só para a pesquisa por IA.** O portfólio B existia para medir
"a LLM ajudou ou atrapalhou". Como a pesquisa virou consultiva (item 4), não há mais o que comparar
— B seria uma banca vazia mantida por nostalgia.

## 2. A regra nova

**Compra:** N baleias distintas do **top X do leaderboard** compraram o mesmo token dentro da
janela. Contar carteira distinta é a regra inteira — sem score ponderado, sem decay exponencial,
sem classificação por seguidores. Valores iniciais: N=2, X=30, janela de 6h.

**Venda:** quando as baleias que originaram a posição começam a sair. Quem disparou a entrada fica
gravado em `Position.signal_wallet_ids`, e a saída olha **só para essas carteiras**. Por decisão do
usuário, basta a **primeira** vender. Além disso, take-profit em +3000%.

**Sem stop-loss e sem time-stop por padrão.** Os dois continuam existindo como campos
configuráveis, zerados. A tese: seguir a baleia para dentro e para fora é a estratégia; um stop
percentual arbitrário corta a posição antes de a tese se resolver. Na Run 1, 12 das 15 saídas foram
stop-loss e o stop médio estourou o limiar em ~3 pontos (checagem só uma vez por ciclo).

**Alternativa recusada — esperar todas as baleias venderem.** Máxima convicção, mas sem stop-loss
isso pode segurar uma queda de 90% porque uma baleia esqueceu a posição na carteira.

## 3. O que a regra nova exigiu do resto

- **Rank persistido** (`Wallet.leaderboard_rank`, vindo do [[ADR 024 - Bug do leaderboard, o PnL era lido do handle da carteira]]) —
  sem ele não existe "top 30".
- **Coleta invertida:** a amostragem metade-topo/metade-fundo do [[ADR 009 - Categoria Emergentes, carteira habil com poucos seguidores]]
  saiu com a categoria Emergentes. Agora o bot revisita **só o topo**, e com muito mais frequência
  (30 perfis por ciclo, revisita a cada 20 min). Sinal de baleia envelhece rápido; ler o fundo do
  ranking a cada ciclo era gastar tempo onde o sinal não mora.
- **Teto de posições abertas** (padrão 20): sem stop-loss e com sinal mais frequente, sem isso a
  banca vira 50 posições minúsculas presas para sempre.

## 4. A pesquisa por IA virou consultiva e opt-in

As três pesquisas (portfólio, caça de sniping, e a nova de **whitelist de lançamento**) vêm
**desligadas**. O usuário liga, ajusta o intervalo e o teto de custo no dashboard, ou dispara uma
rodada manual no botão — e lê a resposta na própria tela (JSON estruturado, resposta crua e prompt
enviado). **Nenhuma delas opera:** não compra, não vende, não mexe em posição. `check_snipe_triggers`
e `execute_relampago_flip` foram removidos.

A whitelist é reconhecimento de terreno: como se participa de um lançamento (allowlist, KYC, se há
API/documentação, o que os Termos de Uso dizem sobre automação), para decidir **com base em fato**
se vale construir uma aplicação/carteira própria que opere no exato lançamento. Note que construir
isso com dinheiro real esbarra em [[../regras/Banca ficticia ate autorizacao explicita]] — pesquisar
é livre, operar exige autorização explícita.

## 5. Configuração editável em runtime

`backend/settings.py` + tabela `settings`: cada parâmetro tem UMA definição (tipo, default, rótulo,
ajuda, grupo), e disso sai a leitura tipada no backend, o formulário do dashboard e a validação.
Adicionar um botão novo de configuração é acrescentar uma linha na lista — não há lista de campos
duplicada no HTML.

Regra de uso: ler sempre no momento do uso (`settings.get(session, ...)`), nunca cachear em
variável de módulo — o usuário muda o número no meio de um ciclo e a intenção é que valha no
ciclo seguinte. O `config_versioning` passou a fotografar as settings, então continua dando para
responder "qual configuração gerou este trade".

## 6. Migração

`scripts/migrar_para_banca_unica.py`: fecha as 48 posições abertas a preço atual **na contabilidade
antiga** (cada venda credita a banca da própria categoria, para a Run 1 fechar com resultado real),
arquiva o banco inteiro, e só então zera trades/posições/baselines/bancas/gates.

**O que nunca é apagado:** tokens, snapshots de preço, carteiras, ações de baleia, checagens do
Scam Gate, pesquisas e alvos de sniping. Esse é o dado coletado — 10 mil snapshots e 9,4 mil ações
de baleia — e é o que permite testar a regra nova contra o passado em vez de esperar mais três dias.

## O custo da coleta, medido (e o gargalo que apareceu)

Ler 30 perfis por ciclo só faz sentido se um ciclo couber em alguns minutos. Não cabia: com o
código como estava, **um único perfil levava minutos** (5 perfis em 30 minutos, medido no primeiro
ciclo real).

A causa não era a rede do site — era o Playwright. Cada `link.get_attribute()` e
`link.inner_text()` é um round-trip de CDP, e o código percorria assim **todos** os links de token
da página, para **cada** símbolo a resolver: centenas de idas e vindas por perfil. O leaderboard
tinha o mesmo padrão, duas chamadas por linha × 100 linhas.

A correção é um `page.evaluate()` que traz a lista inteira de uma vez (`_links_de_token`, e o
equivalente no leaderboard). Medido depois: **leaderboard 10s, perfil ~30s**. Um ciclo de 30
perfis fica em ~15 min, que é o que torna `perfil_idade_minutos = 20` honesto — antes, a
configuração prometia um frescor que a coleta não conseguia entregar.

O que ainda pesa: ~1,2s por símbolo novo na busca do site, e a maioria dos símbolos não resolve.
Resolver por ticker a partir da nossa própria tabela `tokens` seria rápido e está **proibido** pela
regra [[../regras/Nunca identificar token por ticker, so por endereco de contrato]] — colisão de
ticker é real na Robinhood Chain, e a busca do site pelo menos checa unicidade antes de aceitar.

## Limitação conhecida que a regra nova herda

A venda por "a baleia saiu" depende de enxergar a venda dela, e `WalletAction` deduplica por
(carteira, símbolo, ação, valor) porque o site não expõe o horário do swap no texto que o Playwright
lê. Se a baleia vender duas vezes o mesmo valor exato no mesmo token, a segunda linha não entra — e
uma saída pode passar despercebida. Sub-contar venda é o lado errado do trade-off aqui; está
anotado no `signal_engine` de propósito, não esquecido. Resolver isso de verdade é o mesmo trabalho
pendente de sempre: conseguir o timestamp real do swap.
