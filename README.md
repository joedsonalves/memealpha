# MemeAlpha

Bot de trade de memecoins que segue as baleias do topo do [fomo.family](https://fomo.family/):
quando N delas compram o mesmo token, ele compra; quando uma delas sai, ele sai. Com checagem
anti-scam antes de cada entrada e pesquisa por IA (consultiva) via Claude Code — tudo sobre banca
fictícia enquanto o app está em desenvolvimento.

Veja `PRD.md` para o desenho completo, `CLAUDE.md` para convenções e notas técnicas, e
`MemeAlpha-Vault/` (Obsidian) para a memória do projeto — decisões, regras, armadilhas e perguntas
em aberto.

Repositório privado.

## Como rodar

### 1. Dependências (uma vez só)

```
pip install playwright sqlalchemy fastapi uvicorn cryptography
python -m playwright install chromium
```

### 2. Login no fomo.family

Não tem comando pra copiar: **o bot abre a janela de login sozinho** quando precisa — na primeira
vez (`start.bat`) e sempre que a sessão vencer (o runner detecta no ciclo e abre; o dashboard
mostra o botão **FAZER LOGIN** no banner de alerta). Se quiser disparar na mão:

```
python -m backend.session_login            # loga se a sessão estiver vencida
python -m backend.session_login --force    # abre a janela mesmo com sessão válida (trocar de conta)
```

Abre um Chrome de verdade, num perfil só do bot (`~/.memealpha/browser-profile`, nunca o seu
Chrome do dia a dia). Clique em **Login → Continue with Google** e escolha a conta normalmente —
quem digita a senha é você, o bot só observa a página até ficar logada, salva a sessão e fecha a
janela (ver `MemeAlpha-Vault/decisoes/ADR 010` e `ADR 023`). Se ele avisar pra você fechar a
janela quando terminar, é o plano B — feche mesmo, a sessão é lida do perfil logo depois.

A sessão fica **cifrada em repouso** (`~/.memealpha/secrets/fomo_storage_state.enc`, nunca texto
puro — ver `backend/secrets_crypto.py`).

### 3. Rodar

**Opção rápida — Windows:** dê dois cliques em `start.bat`. Confere dependências (instala se
faltar), abre a janela de login se ainda não houver sessão, **imprime onde o projeto parou** (banca,
posições, quanto já foi coletado e qual o próximo passo) e sobe o loop de trading e o dashboard cada
um na sua janela, abrindo o navegador sozinho.

A coleta e a observação de lançamentos **retomam sozinhas** ao reiniciar — nada precisa ser
religado à mão depois de uma parada.

**Opção manual:**

```
python -m scripts.status              # onde paramos: banca, posicoes, coleta e proximo passo
python -m scripts.auditar_config      # as configuracoes juntas fazem sentido?
python -m scripts.padroes_lancamentos # o que os lancamentos que subiram tinham em comum
python -m scripts.cenarios_banca      # exercita a banca em cenarios extremos (banco temporario)
python -m scripts.arquivar_run "nome"  # congela banco + CSVs + config em data/arquivo/
python -m backend.session_login       # checa a sessao do fomo.family e loga se preciso
python -m backend.runner              # um ciclo e sai (bom pra testar)
python -m backend.runner --loop 600   # loop continuo, ~10 min entre ciclos
python -m backend.report              # ve o estado atual em texto (bancas, posicoes, ultimos trades)
python -m backend.api                 # dashboard visual em http://localhost:8420
```

O dashboard (`backend/api.py` + `backend/static/index.html`) roda em paralelo ao runner - os dois
só leem/escrevem o mesmo `data/memealpha.db`, nenhum depende do outro pra subir. Ele atualiza
sozinho a cada poucos segundos. É por ele que você **muda a estratégia**: o painel de configuração
edita quantas baleias disparam a compra, o tamanho da entrada, o take-profit, o intervalo das
pesquisas — e vale no ciclo seguinte, sem reiniciar nada. Tem também o **kill switch**, que pausa
toda compra nova sem matar o runner (as saídas continuam rodando).

O banco (`data/memealpha.db`, SQLite) e os segredos (`~/.memealpha/`) não são versionados — cada
máquina que rodar o bot monta o próprio estado. Apagar `data/memealpha.db` zera a banca fictícia e
o histórico; não afeta a sessão logada.

## A estratégia em uma tela

| | |
|---|---|
| **Compra** | N baleias distintas do top X compraram o mesmo token na janela (padrão: 2 baleias, top 30, 6h) |
| **Só conta se** | a compra da baleia for acima do mínimo (padrão $500) **e** a última ação dela naquele token ainda for uma compra — não se entra atrás de quem já está vendendo |
| **Venda** | quando a primeira das baleias que originaram a posição vender — ou no take-profit (padrão +3000%) |
| **Sem** | stop-loss e time-stop vêm desligados (existem como campos, zerados) |
| **Entrada** | % do caixa utilizável com teto em US$, limitada ainda a 1% da liquidez do pool |
| **Reserva** | uma fatia da banca que os sinais normais não gastam — só um sinal convicto a destrava |
| **Convicção** | a partir de N baleias no mesmo sinal, a entrada é multiplicada (padrão: 3 baleias, 2x) |
| **Antes de comprar** | filtro de memecoin, posição já aberta, teto de posições, e o Scam Gate |

Tudo isso são campos no dashboard, não constantes no código — ver
`MemeAlpha-Vault/decisoes/ADR 025` e `ADR 026`.

### Kill switch

Botão no **canto superior direito** do dashboard, ao lado do seletor de tema. Verde (`● OPERANDO`)
significa operando; clicar liga o kill switch e ele fica vermelho e piscando. Com ele ligado o bot
**continua coletando e mostrando sinais, mas não compra** — as saídas continuam funcionando. Dá pra
ligar sem o dashboard também: crie o arquivo `data/kill_switch.flag` (qualquer conteúdo).

## Pesquisa por IA

Três pesquisas via Claude Code, **todas desligadas por padrão e todas consultivas** (não compram
nem vendem): portfólio, caça de sniping e whitelist de lançamento. Ligue no dashboard ou dispare
uma rodada manual no botão — a resposta aparece na própria tela, incluindo o texto cru e o prompt
enviado.

## Arquivar uma run

```
python -m scripts.arquivar_run "nome da run"
```

Congela o banco inteiro em `data/arquivo/<nome>/`: cópia SQLite, um CSV por tabela e a configuração
vigente. Rode antes de mudar a dinâmica — é o que permite comparar depois. (`data/` não é
versionado, então a pasta de arquivo também não: não apague.)

### Limitações conhecidas

Ver `MemeAlpha-Vault/decisoes/` para a lista completa e atualizada — hoje inclui: SQLite em vez de
Postgres, e o timestamp real do swap da baleia, que o site não expõe no texto lido pelo Playwright
(o bot usa o momento em que leu o perfil, o que atrasa o sinal e pode fazer uma segunda venda
idêntica passar despercebida).
