"""Login no fomo.family: uma janela, nada pra copiar e colar.

Antes disto o login era um passo manual de duas etapas - abrir o Chrome na
mao com --user-data-dir e depois rodar um `python -c` pra salvar o
storage_state (passo 2 do README antigo). A decisao de fundo do ADR 010
continua valendo: quem digita a senha e o usuario, numa janela de Chrome de
verdade, porque o Google bloqueia OAuth em navegador com --enable-automation.
O que muda aqui e so a ergonomia - o proprio bot abre esse Chrome quando a
sessao vence, espera o login e salva a sessao cifrada sozinho.

Como o fim do login e detectado, em ordem:

1. O Chrome real e aberto com --remote-debugging-port e o bot conecta por CDP
   (connect_over_cdp nao liga --enable-automation nem mexe em
   navigator.webdriver - pro Google continua sendo um Chrome normal). Ai da
   pra observar a pagina ate ela ficar logada, salvar a sessao e fechar a
   janela sozinho.
2. Se o CDP nao conectar (porta ocupada, Chrome ja rodando com esse perfil),
   cai no plano B: o usuario fecha a janela quando terminar e a sessao e lida
   do proprio perfil depois que o Chrome sai.
"""

import os
import shutil
import subprocess
import time

from playwright.sync_api import Browser, sync_playwright

from . import alerts, config, fomo_client, secrets_crypto

_CHROME_CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
]


def find_chrome() -> str | None:
    for path in _CHROME_CANDIDATES:
        if os.path.exists(path):
            return path
    for name in ("chrome", "google-chrome", "chromium"):
        found = shutil.which(name)
        if found:
            return found
    return None


def session_is_alive() -> bool:
    """Abre o fomo.family com a sessao salva e ve se ela ainda vale. Qualquer
    erro (sem sessao, site fora, timeout) conta como 'nao esta logada' - o
    pior que acontece e abrir a janela de login a toa."""
    if secrets_crypto.load_storage_state() is None:
        return False
    try:
        with fomo_client.browser_context() as ctx:
            page = ctx.new_page()
            page.goto(f"{config.FOMO_BASE_URL}/", wait_until="networkidle", timeout=30000)
            page.wait_for_timeout(1500)
            return fomo_client.is_logged_in(page)
    except Exception:
        return False


# --- Lock entre processos ---------------------------------------------------
# O runner e o dashboard sao processos separados e os dois podem querer abrir
# a janela de login. O lock e por timestamp, nao por pid: se ninguem concluiu
# o fluxo dentro do timeout, ele e considerado velho e outra tentativa pode
# abrir - uma janela extra incomoda menos do que ficar travado pra sempre por
# um lock orfao de um processo que morreu.


def login_window_is_open() -> bool:
    try:
        age = time.time() - os.path.getmtime(config.LOGIN_LOCK_PATH)
    except OSError:
        return False
    return age < config.LOGIN_WINDOW_TIMEOUT_SECONDS


def _write_lock() -> None:
    os.makedirs(os.path.dirname(config.LOGIN_LOCK_PATH), exist_ok=True)
    with open(config.LOGIN_LOCK_PATH, "w") as f:
        f.write(str(os.getpid()))


def _clear_lock() -> None:
    try:
        os.remove(config.LOGIN_LOCK_PATH)
    except OSError:
        pass


# --- Fluxo de login ---------------------------------------------------------


def login_interactively(log=print, timeout_seconds: int | None = None) -> tuple[bool, str]:
    """Abre a janela de login e so volta quando a sessao estiver salva, o
    usuario fechar a janela, ou o tempo acabar. Retorna (ok, detalhe)."""
    timeout = timeout_seconds or config.LOGIN_WINDOW_TIMEOUT_SECONDS

    if login_window_is_open():
        return False, "Ja tem uma janela de login aberta - conclua o login nela."

    chrome = find_chrome()
    if chrome is None:
        return False, (
            "Google Chrome nao encontrado. O login precisa do Chrome de verdade "
            "instalado (o Chromium do Playwright nao serve - ver ADR 010)."
        )

    os.makedirs(config.BROWSER_PROFILE_DIR, exist_ok=True)
    _write_lock()
    log("Abrindo o Chrome pro login no fomo.family...")
    alerts.notify_windows("MemeAlpha - login", "Abri o Chrome pra voce logar no fomo.family.")

    proc = subprocess.Popen(
        [
            chrome,
            f"--user-data-dir={config.BROWSER_PROFILE_DIR}",
            f"--remote-debugging-port={config.LOGIN_CDP_PORT}",
            "--no-first-run",
            "--no-default-browser-check",
            f"--window-position={config.LOGIN_WINDOW_POSITION[0]},{config.LOGIN_WINDOW_POSITION[1]}",
            f"--window-size={config.LOGIN_WINDOW_SIZE[0]},{config.LOGIN_WINDOW_SIZE[1]}",
            f"{config.FOMO_BASE_URL}/",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    deadline = time.monotonic() + timeout

    try:
        watched = _watch_over_cdp(proc, deadline, log)
        if watched is True:
            log("Login concluido - sessao salva (cifrada em ~/.memealpha/secrets/).")
            return True, "Sessao salva."

        if watched is None:
            # plano B: sem CDP nao da pra ver a pagina, entao o sinal de
            # "terminei" e o usuario fechar a janela.
            log("Faca o login e FECHE a janela do Chrome - eu salvo a sessao em seguida.")
            while proc.poll() is None and time.monotonic() < deadline:
                time.sleep(2)

        if proc.poll() is None:
            return False, (
                "Tempo esgotado esperando o login. A janela continua aberta - "
                "termine o login e rode `python -m backend.session_login` de novo."
            )

        # Janela fechada: pode ser desistencia, ou login concluido rapido
        # demais pro poll do CDP pegar. Ler o perfil resolve os dois casos.
        if _harvest_from_profile(log):
            log("Login concluido - sessao salva (cifrada em ~/.memealpha/secrets/).")
            return True, "Sessao salva."

        return False, (
            "A janela foi fechada sem sessao logada. Se o Chrome ja estava aberto "
            "nesse perfil, feche todas as janelas dele e tente de novo."
        )
    finally:
        _clear_lock()


def _watch_over_cdp(proc: subprocess.Popen, deadline: float, log) -> bool | None:
    """True = sessao salva; False = janela fechada (ou tempo esgotado) antes
    de ver login; None = CDP indisponivel, chama o plano B."""
    with sync_playwright() as p:
        browser = _connect_cdp(p, min(deadline, time.monotonic() + 20))
        if browser is None:
            return None

        log("Faca o login na janela que abriu - eu fecho ela sozinho quando terminar.")
        try:
            while time.monotonic() < deadline:
                if proc.poll() is not None:
                    return False
                state = _logged_in_state(browser)
                if state is not None:
                    secrets_crypto.save_storage_state(state)
                    _close_browser(browser, proc)
                    return True
                time.sleep(2)
            return False
        finally:
            try:
                browser.close()
            except Exception:
                pass


def _connect_cdp(playwright, deadline: float) -> Browser | None:
    endpoint = f"http://127.0.0.1:{config.LOGIN_CDP_PORT}"
    while time.monotonic() < deadline:
        try:
            return playwright.chromium.connect_over_cdp(endpoint)
        except Exception:
            time.sleep(1)
    return None


def _logged_in_state(browser: Browser) -> dict | None:
    """storage_state do contexto se alguma aba do fomo.family ja estiver
    logada, senao None. Abas de terceiros (a tela do Google, por exemplo)
    sao ignoradas."""
    for ctx in browser.contexts:
        for page in ctx.pages:
            if not page.url.startswith(config.FOMO_BASE_URL):
                continue
            try:
                if fomo_client.is_logged_in(page):
                    return _with_local_storage(ctx.storage_state(), page)
            except Exception:
                continue  # pagina navegando no meio da leitura
    return None


def _with_local_storage(state: dict, page) -> dict:
    """Completa o storage_state com o localStorage da pagina.

    Cookie sozinho NAO reloga: o token de sessao do fomo.family (Privy) vive
    no localStorage, e um contexto conectado por CDP volta com
    `origins: []` - o Playwright so rastreia origens de contexto que ele
    mesmo criou. Sem isto o login "funciona", salva, e a sessao nasce morta
    (pego rodando o fluxo de ponta a ponta, nao em teoria).
    """
    if state.get("origins"):
        return state
    try:
        origin = page.evaluate("() => window.location.origin")
        items = page.evaluate(
            "() => Object.entries(window.localStorage).map(([name, value]) => ({name, value}))"
        )
    except Exception:
        return state
    if items:
        state["origins"] = [{"origin": origin, "localStorage": items}]
    return state


def _close_browser(browser: Browser, proc: subprocess.Popen) -> None:
    """Fecha a janela pelo proprio Chrome (pra ele encerrar limpo e nao
    reclamar de shutdown incorreto na proxima vez); mata so se travar."""
    try:
        browser.close()
    except Exception:
        pass
    for _ in range(10):
        if proc.poll() is not None:
            return
        time.sleep(0.5)
    try:
        proc.terminate()
    except Exception:
        pass


def _harvest_from_profile(log) -> bool:
    """Le a sessao direto do perfil do Chrome, com ele ja fechado (o perfil
    fica travado enquanto o Chrome roda). Janela fora da tela, como o resto
    do bot - ver ADR 010."""
    try:
        with sync_playwright() as p:
            ctx = p.chromium.launch_persistent_context(
                config.BROWSER_PROFILE_DIR,
                channel="chrome",
                headless=False,
                args=[
                    f"--window-position={config.BROWSER_OFFSCREEN_POSITION[0]},"
                    f"{config.BROWSER_OFFSCREEN_POSITION[1]}",
                ],
                viewport=config.BROWSER_VIEWPORT,
                locale="en-US",  # mesmo motivo do fomo_client.browser_context
                extra_http_headers={"Accept-Language": "en-US,en;q=0.9"},
            )
            try:
                page = ctx.pages[0] if ctx.pages else ctx.new_page()
                page.goto(f"{config.FOMO_BASE_URL}/", wait_until="networkidle", timeout=30000)
                page.wait_for_timeout(1500)
                if not fomo_client.is_logged_in(page):
                    return False
                secrets_crypto.save_storage_state(_with_local_storage(ctx.storage_state(), page))
                return True
            finally:
                ctx.close()
    except Exception as exc:
        log(f"Nao consegui ler a sessao do perfil do Chrome: {exc}")
        return False


def ensure_session(log=print) -> bool:
    """Checa a sessao e, se estiver vencida, abre a janela de login. E o que
    o runner, o dashboard e o start.bat chamam."""
    if session_is_alive():
        return True
    log("Sessao do fomo.family vencida ou inexistente.")
    ok, detail = login_interactively(log=log)
    if not ok:
        log(f"Login nao concluido: {detail}")
    return ok


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Login no fomo.family (abre a janela quando preciso).")
    parser.add_argument("--force", action="store_true", help="abre a janela mesmo se a sessao atual ainda valer")
    args = parser.parse_args()

    if args.force:
        ok, detail = login_interactively()
        print(detail)
    else:
        ok = ensure_session()
        if ok:
            print("Sessao do fomo.family OK.")
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
