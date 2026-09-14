@echo off
chcp 65001 >nul
setlocal EnableDelayedExpansion
title MemeAlpha

cd /d "%~dp0"

set "API_PORT=8420"
REM Pausa ENTRE ciclos (o ciclo em si leva alguns minutos lendo os perfis do
REM top N). Sinal de baleia envelhece rapido - pausa curta mantem o sinal fresco.
set "LOOP_SECONDS=300"

echo.
echo  ========================================
echo    MemeAlpha
echo  ========================================
echo.

REM --- Pre-requisitos -----------------------------------------------------

where python >nul 2>nul
if errorlevel 1 (
    echo  [ERRO] "python" nao encontrado no PATH.
    echo.
    pause
    exit /b 1
)

python -c "import playwright, sqlalchemy, fastapi, uvicorn, cryptography" >nul 2>nul
if errorlevel 1 (
    echo  [AVISO] Dependencias nao instaladas. Rodando "pip install"...
    python -m pip install playwright sqlalchemy fastapi uvicorn cryptography
    python -m playwright install chromium
    echo.
)

if not exist "%USERPROFILE%\.memealpha\secrets\fomo_storage_state.enc" (
    echo  Sessao do fomo.family ainda nao configurada - vou abrir o Chrome
    echo  pra voce logar. Faca o login na janela que abrir.
    echo.
    python -m backend.session_login
    if errorlevel 1 (
        echo.
        echo  [AVISO] Login nao concluido. O bot sobe assim mesmo e abre a
        echo          janela de login de novo no proximo ciclo.
        echo.
        pause
    )
)

REM --- Porta ----------------------------------------------------------------

netstat -ano | findstr /r /c:":%API_PORT% .*LISTENING" >nul 2>nul
if not errorlevel 1 (
    echo  [AVISO] A porta %API_PORT% ja esta em uso - o dashboard pode ja
    echo          estar rodando em outra janela.
    echo.
)

REM --- Onde paramos ---------------------------------------------------------
REM Mostra banca, posicoes e quanto ja foi coletado para as categorias novas,
REM pra retomar depois de dias (ou de queda de luz) sem reconstruir contexto.

python -m scripts.status
echo.

REM --- Sobe o loop e o dashboard ---------------------------------------------

echo  Loop de trading -^> pausa de %LOOP_SECONDS%s entre ciclos (janela separada)
echo  A coleta e a observacao de lancamentos retomam sozinhas.
start "MemeAlpha - Runner" cmd /k "cd /d "%~dp0" && python -m backend.runner --loop %LOOP_SECONDS%"

timeout /t 3 /nobreak >nul

echo  Dashboard        -^> http://localhost:%API_PORT%
start "MemeAlpha - Dashboard" cmd /k "cd /d "%~dp0" && python -m backend.api"

timeout /t 4 /nobreak >nul
start "" "http://localhost:%API_PORT%"

echo.
echo  Pronto. O loop e o dashboard abriram em janelas separadas.
echo  Para parar: feche as duas janelas, ou Ctrl+C em cada uma.
echo  O kill switch do dashboard so pausa compras novas - pra parar de
echo  coletar dado tambem, feche a janela do Runner.
echo  A estrategia (baleias, stake, take-profit) se ajusta no proprio
echo  dashboard, no painel de Configuracao - vale no ciclo seguinte.
echo.
timeout /t 6 /nobreak >nul
exit /b 0
