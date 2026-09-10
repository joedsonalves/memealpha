#!/bin/sh
# Injetado no contexto no inicio de cada sessao pelo hook SessionStart.
#
# Nao despeja o vault inteiro: um despejo grande so afoga o resto do contexto. O que entra sao as
# regras que governam tudo, as armadilhas pelo nome, as decisoes pelo nome, e a contagem por
# pasta — o suficiente para saber QUE existe nota sobre a area que vai ser tocada, e qual abrir.
# Abrir continua sendo trabalho.
VAULT="$(dirname "$0")/../MemeAlpha-Vault"

[ -d "$VAULT" ] || exit 0

echo "=== CEREBRO DO PROJETO (MemeAlpha-Vault) ==="
echo "Regra: consultar antes de mexer, atualizar na mesma entrega."
echo "Abra a nota inteira antes de tocar a area dela; aqui vai so o mapa."
echo

echo "--- Regras que governam tudo ---"
ls "$VAULT/regras" 2>/dev/null | sed 's/\.md$//' | sed 's/^/  - /'
echo

echo "--- Armadilhas (abrir a que couber ANTES de mexer) ---"
ls "$VAULT/armadilhas" 2>/dev/null | sed 's/\.md$//' | sed 's/^/  - /'
echo

echo "--- Decisoes (a alternativa recusada esta escrita) ---"
ls "$VAULT/decisoes" 2>/dev/null | sed 's/\.md$//' | sed 's/^/  - /'
echo

echo "--- Perguntas abertas com metodo, sem numero ---"
ls "$VAULT/medicoes" 2>/dev/null | sed 's/\.md$//' | sed 's/^/  - /'
echo

echo "--- Notas por pasta ---"
for d in regras decisoes armadilhas medicoes sessoes; do
    n=$(ls "$VAULT/$d" 2>/dev/null | wc -l)
    printf '  %-12s %s notas\n' "$d" "$n"
done
echo

echo "Indice: MemeAlpha-Vault/00 INDEX.md   Desenho: PRD.md   Regras: CLAUDE.md"
echo "Commits: portugues, primeira pessoa, um por atualizacao, SEM trailer de ferramenta."
