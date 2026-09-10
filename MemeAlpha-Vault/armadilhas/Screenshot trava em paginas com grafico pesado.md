---
tags: [armadilha]
---

# Screenshot trava em páginas com gráfico pesado

Durante a pesquisa deste projeto, `Page.captureScreenshot` deu timeout (30s) na página de token do
fomo.family — provavelmente o canvas/WebGL do gráfico de preço mantém o renderer ocupado.
Extração de texto (`get_page_text`) funcionou normalmente na mesma página.

**Como aplicar:** para scraping automatizado, preferir extrair dados via texto/DOM ou (melhor
ainda) engenharia reversa da API que a página consome, em vez de depender de screenshot. Se for
necessário capturar algo visualmente, esperar mais e ter timeout alto, ou aceitar que pode falhar.
