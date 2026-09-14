"""Segredos cifrados em repouso (PRD.md RF7: "Segredos em ~/.memealpha/secrets/,
fora da arvore do projeto, cifrados em repouso"). Antes disso a sessao do
fomo.family (cookies) ficava em texto puro no disco - corrigido aqui.

A chave em si fica em disco tambem (~/.memealpha/secrets/session.key) - isso
e uma limitacao inerente de cifrar localmente sem um KMS externo: protege
contra exposicao casual do arquivo (copia de backup, outro processo lendo
por engano), nao contra alguem com acesso total a conta do usuario. Melhor
que texto puro, não e sigilo perfeito - documentado, nao vendido como mais
forte do que e.
"""

import json
import os
import stat

from cryptography.fernet import Fernet

from . import config

KEY_PATH = os.path.join(config.MEMEALPHA_HOME, "secrets", "session.key")
ENCRYPTED_STATE_PATH = os.path.join(config.MEMEALPHA_HOME, "secrets", "fomo_storage_state.enc")
# caminho antigo, texto puro - migrado automaticamente se encontrado
LEGACY_PLAINTEXT_PATH = config.STORAGE_STATE_PATH


def _get_or_create_key() -> bytes:
    os.makedirs(os.path.dirname(KEY_PATH), exist_ok=True)
    if os.path.exists(KEY_PATH):
        with open(KEY_PATH, "rb") as f:
            return f.read()
    key = Fernet.generate_key()
    with open(KEY_PATH, "wb") as f:
        f.write(key)
    try:
        os.chmod(KEY_PATH, stat.S_IRUSR | stat.S_IWUSR)  # so o dono le/escreve - melhor esforco no Windows
    except OSError:
        pass
    return key


def save_storage_state(state: dict) -> None:
    fernet = Fernet(_get_or_create_key())
    payload = json.dumps(state).encode("utf-8")
    os.makedirs(os.path.dirname(ENCRYPTED_STATE_PATH), exist_ok=True)
    with open(ENCRYPTED_STATE_PATH, "wb") as f:
        f.write(fernet.encrypt(payload))


def load_storage_state() -> dict | None:
    """None se nao houver sessao salva ainda (nem cifrada, nem a antiga em
    texto puro) - quem chama trata isso como 'precisa logar'."""
    if os.path.exists(ENCRYPTED_STATE_PATH):
        fernet = Fernet(_get_or_create_key())
        with open(ENCRYPTED_STATE_PATH, "rb") as f:
            return json.loads(fernet.decrypt(f.read()))

    if os.path.exists(LEGACY_PLAINTEXT_PATH):
        # migracao automatica, uma vez so: le o texto puro antigo, salva
        # cifrado, apaga o original - proxima chamada ja usa o caminho cifrado.
        with open(LEGACY_PLAINTEXT_PATH, encoding="utf-8") as f:
            state = json.load(f)
        save_storage_state(state)
        os.remove(LEGACY_PLAINTEXT_PATH)
        return state

    return None


# --- Segredos avulsos (chaves de API) -------------------------------------
# Mesma chave Fernet da sessao. Guardado em ~/.memealpha/secrets/<nome>.enc,
# fora da arvore do projeto e fora do git - nenhuma chave de API entra em
# arquivo versionado, nem em log.

def _secret_path(nome: str) -> str:
    return os.path.join(config.MEMEALPHA_HOME, "secrets", f"{nome}.enc")


def save_secret(nome: str, valor: str) -> None:
    fernet = Fernet(_get_or_create_key())
    caminho = _secret_path(nome)
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with open(caminho, "wb") as f:
        f.write(fernet.encrypt(valor.encode("utf-8")))
    try:
        os.chmod(caminho, stat.S_IRUSR | stat.S_IWUSR)
    except OSError:
        pass


def load_secret(nome: str) -> str | None:
    """None quando o segredo nao foi configurado - quem chama trata isso como
    'essa fonte de dado esta indisponivel', nunca como erro fatal."""
    caminho = _secret_path(nome)
    if not os.path.exists(caminho):
        return None
    try:
        fernet = Fernet(_get_or_create_key())
        with open(caminho, "rb") as f:
            return fernet.decrypt(f.read()).decode("utf-8")
    except Exception:
        return None
