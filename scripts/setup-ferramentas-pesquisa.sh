#!/bin/sh
# Instala/atualiza as ferramentas de pesquisa que o Claude Code usa nas duas
# rodadas diarias (research de portfolio e caca de sniping - ver PRD.md secao 2.3).
# Nao versionadas: vendor/ e o pacote agent-reach ficam fora do git (.gitignore).
set -e

echo "== Agent-Reach (acesso a redes sociais/web para o Claude Code) =="
pip install --quiet https://github.com/Panniantong/agent-reach/archive/main.zip
agent-reach install --env=auto
# pip install sozinho NAO basta - o Claude Code so descobre a ferramenta com
# a Skill registrada (~/.claude/skills/agent-reach). Sem isso, claude_research.py
# roda sem pesquisar nada (achado real, ver ADR 019).
agent-reach skill --install
agent-reach doctor

echo
echo "== public-apis (referencia de fontes de dados, vendorizado em vendor/) =="
mkdir -p vendor
if [ -d vendor/public-apis ]; then
    git -C vendor/public-apis pull --ff-only
else
    git clone --depth 1 https://github.com/public-apis/public-apis.git vendor/public-apis
fi

echo
echo "Pronto. Twitter/Reddit/etc precisam de cookie proprio - rode 'agent-reach doctor'"
echo "e siga as instrucoes de cada canal quando for usa-lo de verdade."
