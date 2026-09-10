# Arquitetura

Visão de alto nível — o desenho detalhado e as fronteiras de escopo estão no `PRD.md` da raiz.

## As três fontes de sinal

1. **Tracking contínuo de baleias (fomo.family)** — roda sozinho, o tempo todo, sem depender de sessão de chat aberta nem de LLM. Um processo com navegador headless próprio (cookies persistidos localmente) lê o leaderboard e as páginas de token, cruza quantos traders de referência estão comprando vs. vendendo cada memecoin, e gera o sinal bruto (compra forte / venda forte / neutro).
2. **Checagem anti-scam (bubblemaps.io)** — antes de qualquer sinal virar operação (mesmo na banca fictícia), o token passa pelo bubblemaps para ver concentração de holders / carteiras conectadas.
3. **Pesquisa via Claude Code (2x/dia, duas tarefas distintas)** — o próprio app abre uma CLI elevada (`claude --dangerously-skip-permissions`, mesmo padrão do SISYPHOS/ROLLOUTLOUD) para:
   - **Research de portfólio**: analisar o estado atual das memecoins já trackeadas (o que as baleias estão fazendo, contexto de mercado, notícias) usando o Agent-Reach para varrer Twitter/Reddit/etc.
   - **Caça de sniping**: procurar lançamentos novos de memecoins com alto potencial — data de lançamento, plataforma, requisitos de participação — e configurar o sinal de compra sniper.

O trade normal de tracking de baleia roda sem intervenção da LLM por padrão, mas pode ser analisado pela LLM (a pesquisa 2x/dia é justamente essa análise periódica).

## Banca fictícia

Todo o dinheiro é simulado enquanto o app está em desenvolvimento. Todo sinal, decisão e resultado é logado (histórico de trades simulados + histórico de caça de sniping) para medir taxa de acerto e comparar configurações — ver `medicoes/`.

## Ferramentas de apoio (fora do runtime do bot)

- **Agent-Reach** — dá ao Claude Code acesso a Twitter/Reddit/YouTube/GitHub/RSS/web search durante as pesquisas 2x/dia.
- **public-apis** (vendorizado como referência) — catálogo de APIs gratuitas, útil para achar fontes de dados de mercado/notícias além do fomo.family/bubblemaps.
- **Obscura** (candidato) — headless browser feito para agentes de IA; cotado caso o Playwright simples esbarre em fingerprinting/Cloudflare no fomo.family ou bubblemaps.
- **CLAUDE-CONCIL** — conselho de 5 personas + Presidente, adaptado para cripto/finanças, vive em repo próprio fora deste. Só roda quando solicitado explicitamente; nunca contaminado com o PRD desta ferramenta.
