# Arquitetura

Visão de alto nível — o desenho detalhado e as fronteiras de escopo estão no `PRD.md` da raiz.

## Como o bot decide (desde o [[decisoes/ADR 025 - Banca unica, regra das baleias do top 30 e configuracao editavel|ADR 025]])

1. **Tracking contínuo das baleias do topo (fomo.family)** — roda sozinho, o tempo todo, sem depender de sessão de chat aberta nem de LLM. Um processo com navegador próprio (cookies persistidos, janela fora da tela) lê o leaderboard e revisita os perfis do **top N** a cada poucos minutos. Quando **N baleias distintas** do topo compram o mesmo token dentro da janela, isso é o sinal — e é a estratégia inteira. A saída olha para as mesmas carteiras: quando a primeira delas vende, o bot vende.
2. **Checagem anti-scam (bubblemaps.io)** — antes de qualquer sinal virar operação (mesmo na banca fictícia), o token passa pelo bubblemaps para ver concentração de holders / carteiras conectadas.
3. **Pesquisa via Claude Code — consultiva, opt-in, nunca opera.** O app abre uma CLI elevada (`claude --dangerously-skip-permissions`) para três tarefas, todas **desligadas por padrão** e disparáveis também na mão, pelo botão do dashboard:
   - **Portfólio**: contexto atual dos tokens em posição aberta (o que se fala deles, notícias), via Agent-Reach.
   - **Caça de sniping**: lançamentos novos com potencial — plataforma, janela esperada, requisitos. Só **lista** candidatos; nada compra sozinho.
   - **Whitelist de lançamento**: como se participa de um lançamento (allowlist, KYC, se há API/documentação, o que os Termos de Uso dizem sobre automação), para decidir com base em fato se vale construir uma aplicação/carteira própria que opere no exato lançamento.

   A resposta de cada rodada — JSON estruturado, texto cru e prompt enviado — é lida na própria tela do dashboard. Nenhuma delas abre ou fecha posição.

## O que governa a estratégia

Os números não moram no código: vivem na tabela `settings` e são editados no dashboard (quantas baleias disparam a compra, top N, janela, stake, take-profit, intervalos de pesquisa). Valem no ciclo seguinte, sem reiniciar nada. Cada trade guarda a `config_version` de quando foi decidido — dá para responder "qual configuração gerou este resultado".

## Banca fictícia

Uma banca só, simulada, enquanto o app está em desenvolvimento (as 8 bancas por categoria × portfólio saíram no ADR 025). Todo sinal, decisão e resultado é logado para medir taxa de acerto e comparar configurações — ver `medicoes/`. Antes de mudar a dinâmica, arquivar: `python -m scripts.arquivar_run "nome"` congela banco + CSVs + config em `data/arquivo/`, fora do git.

## Ferramentas de apoio (fora do runtime do bot)

- **Agent-Reach** — dá ao Claude Code acesso a Twitter/Reddit/YouTube/GitHub/RSS/web search durante as pesquisas.
- **public-apis** (vendorizado como referência) — catálogo de APIs gratuitas, útil para achar fontes de dados de mercado/notícias além do fomo.family/bubblemaps.
- **Obscura** (candidato) — headless browser feito para agentes de IA; cotado caso o Playwright simples esbarre em fingerprinting/Cloudflare no fomo.family ou bubblemaps.
- **CLAUDE-CONCIL** — conselho de 5 personas + Presidente, adaptado para cripto/finanças, vive em repo próprio fora deste. Só roda quando solicitado explicitamente; nunca contaminado com o PRD desta ferramenta.
