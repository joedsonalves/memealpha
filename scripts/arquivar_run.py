"""Congela o estado atual do banco numa pasta de arquivo.

Existe pra que nenhuma mudanca de dinamica apague dado coletado. O que sai
daqui e consultavel anos depois sem precisar deste codigo: uma copia do
banco SQLite, um CSV por tabela (abre no Excel) e a configuracao vigente.

Uso:
    python -m scripts.arquivar_run "nome da run"
"""

import csv
import datetime
import json
import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend import config, settings  # noqa: E402
from backend.db import get_session  # noqa: E402


def arquivar(nome: str) -> str:
    destino = os.path.join(config.DATA_DIR, "arquivo", nome)
    os.makedirs(destino, exist_ok=True)

    # backup API em vez de copiar o arquivo: aguenta o runner escrevendo no
    # meio da copia sem gerar um banco pela metade.
    origem = sqlite3.connect(config.DB_PATH)
    copia = sqlite3.connect(os.path.join(destino, "memealpha.db"))
    with copia:
        origem.backup(copia)
    copia.close()

    origem.row_factory = sqlite3.Row
    tabelas = [
        r[0]
        for r in origem.execute(
            "select name from sqlite_master where type='table' and name not like 'sqlite_%'"
        )
    ]
    resumo = {}
    for tabela in tabelas:
        linhas = origem.execute(f"select * from {tabela}").fetchall()
        resumo[tabela] = len(linhas)
        if not linhas:
            continue
        # utf-8-sig: sem o BOM o Excel do Windows abre acentuacao errada
        with open(os.path.join(destino, f"{tabela}.csv"), "w", newline="", encoding="utf-8-sig") as f:
            escritor = csv.writer(f)
            escritor.writerow(linhas[0].keys())
            for linha in linhas:
                escritor.writerow(list(linha))
    origem.close()

    session = get_session()
    try:
        foto = {chave.upper(): valor for chave, valor in settings.todos(session).items()}
    finally:
        session.close()
    foto.update({c: getattr(config, c) for c in dir(config) if c.isupper() and not c.startswith("_")})
    with open(os.path.join(destino, "config_vigente.json"), "w", encoding="utf-8") as f:
        json.dump(foto, f, indent=2, ensure_ascii=False, default=str)

    with open(os.path.join(destino, "LEIA-ME.txt"), "w", encoding="utf-8") as f:
        f.write(
            f"Arquivo da run '{nome}', congelado em {datetime.datetime.now():%Y-%m-%d %H:%M}.\n\n"
            "memealpha.db        - copia integral do banco (abrir com qualquer cliente SQLite)\n"
            "*.csv               - uma tabela por arquivo, UTF-8 com BOM (abre direto no Excel)\n"
            "config_vigente.json - settings de runtime + constantes que geraram estes numeros\n\n"
            "Linhas por tabela neste arquivo:\n"
            + "\n".join(f"  {t:<20} {n}" for t, n in sorted(resumo.items(), key=lambda kv: -kv[1]))
            + "\n"
        )
    return destino


def main() -> None:
    nome = sys.argv[1] if len(sys.argv) > 1 else datetime.datetime.now().strftime("%Y-%m-%d %H%M")
    destino = arquivar(nome)
    print(f"Arquivado em: {destino}")


if __name__ == "__main__":
    main()
