---
tags: [decisao]
---

# ADR 023 — O login do fomo.family abre sozinho quando a sessão vence

**Contexto:** o fluxo de login desenhado no [[ADR 010 - Sessao do fomo.family via login manual e Chrome fora da tela]]
funciona, mas custava caro de usar: quando a sessão vencia, o bot só escrevia
`session_dead` no log/dashboard e parava o ciclo; reparar exigia abrir o README, copiar um comando
de Chrome com `--user-data-dir`, logar, fechar a janela e **depois** colar um segundo comando
(`python -c` com Playwright) pra salvar o `storage_state`. Dois comandos copiados na mão pra uma
coisa que acontece de tempos em tempos, sozinha, sem avisar.

**Decisão:** o próprio bot abre a janela de login. `backend/session_login.py` centraliza isso e é
chamado de três lugares: do runner (quando o ciclo detecta sessão vencida), do dashboard (botão
**FAZER LOGIN** dentro do próprio banner de alerta `session_dead`) e do `start.bat` (quando ainda
não existe sessão nenhuma). Também dá pra chamar direto: `python -m backend.session_login`.

**O que NÃO mudou:** quem digita a senha continua sendo o usuário, numa janela de Chrome de
verdade. A alternativa recusada 1 do ADR 010 (automatizar o OAuth do Google via Playwright)
continua recusada, pelos dois motivos originais — o Google bloqueia navegador com
`--enable-automation`, e preencher credencial em formulário é regra própria que não se quebra.
Mudou só a ergonomia em volta.

**Como o fim do login é detectado** (ordem, com fallback — está no docstring do módulo):

1. O Chrome real sobe com `--remote-debugging-port` e o bot conecta por CDP (`connect_over_cdp`
   **não** liga `--enable-automation` nem mexe em `navigator.webdriver` — pro Google continua sendo
   um Chrome normal, que é o ponto do ADR 010). Daí dá pra olhar a aba do fomo.family a cada 2s
   até ela ficar logada, salvar o `storage_state` cifrado e fechar a janela sozinho.
2. Se o CDP não conectar (porta 9333 ocupada, Chrome já rodando com esse perfil), cai no plano B:
   "faça o login e feche a janela" — depois que o processo do Chrome sai, o perfil destrava e a
   sessão é lida dele via `launch_persistent_context` (o mesmo que o `python -c` do README fazia,
   só que automático).

**Alternativa recusada — janela de login controlada pelo Playwright do começo ao fim.** Seria o
código mais curto (um `launch_persistent_context` visível, esperando ficar logado), mas é
exatamente o navegador que o Google marca como inseguro no OAuth. Abrir o Chrome como subprocesso
normal e só *observar* por CDP mantém o fluxo de login idêntico ao de um usuário comum.

**Detalhes que valem lembrar:**

- **Lock entre processos** (`~/.memealpha/login_window.lock`): runner e dashboard são processos
  separados e os dois podem detectar sessão vencida. O lock é por timestamp, não por pid — se
  ninguém concluiu o fluxo dentro de `LOGIN_WINDOW_TIMEOUT_SECONDS` (10 min), ele expira. Uma
  janela extra incomoda menos do que travar pra sempre num lock órfão.
- **Sessão vencida deixou de parar o bot em silêncio**: o alerta `session_dead` só sobe agora se o
  login *não* for concluído. Quando é concluído, o ciclo segue na hora.
- **Custo**: a checagem de sessão virou um launch de navegador próprio por ciclo (`session_is_alive`),
  em vez do probe reaproveitando o contexto do ciclo. ~6s a cada 10 min — aceito em troca de o
  fluxo de login ficar isolado num módulo só dele.
- `cryptography` entrou no `pyproject.toml` e na checagem do `start.bat` — era dependência real
  desde o ADR 021 (sessão cifrada) e estava faltando nas duas listas.

## Dois bugs reais que apareceram testando isto de ponta a ponta

**1. O site tinha passado a responder em português.** A sessão estava viva e o bot dizia
`session_dead` — o `is_logged_in` procura "Alerts"/"Leaderboard" e o Chrome pt-BR recebia
"Alertas"/"Ranking". Isso derrubava o parser inteiro, não só o login (leaderboard vazio, snapshot
todo `None`). Corrigido pinando `locale="en-US"` + `Accept-Language` em todo contexto do bot, e
deixando o `is_logged_in` bilíngue (a janela de login é o Chrome do usuário, no idioma dele).
Virou armadilha própria: [[../armadilhas/O site vem no idioma do navegador]]. Sem essa correção a
"simplificação" teria ficado pior que o problema — janela de login abrindo a cada ciclo por cima
de uma sessão perfeitamente boa.

**2. Cookie sozinho não reloga.** O token de sessão do fomo.family (Privy) mora no
**localStorage**, e um contexto conectado por CDP volta com `origins: []` — o Playwright só
rastreia origens de contexto criado por ele. O primeiro teste de ponta a ponta salvou 52 cookies e
zero origens: login "bem-sucedido", sessão nascendo morta. `session_login._with_local_storage()`
completa o estado lendo o `window.localStorage` da própria página antes de salvar.
