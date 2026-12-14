@echo off
setlocal
cd /d "%~dp0"

echo ============================================
echo   Instalador - fishmusic do YouTube
echo ============================================
echo.

rem ---------- 1. Procurar o Python ----------
echo [1/6] Procurando o Python...
set "PY="
where py >nul 2>nul
if not errorlevel 1 set "PY=py -3"
if not defined PY (
    where python >nul 2>nul
    if not errorlevel 1 set "PY=python"
)
if not defined PY (
    echo.
    echo ERRO: Python nao encontrado.
    echo Baixe em https://www.python.org/downloads/ e instale marcando
    echo a opcao "Add python.exe to PATH". Depois rode este instalador de novo.
    echo.
    pause
    exit /b 1
)

%PY% -c "import tkinter" >nul 2>nul
if errorlevel 1 (
    echo.
    echo ERRO: este Python nao tem o Tkinter, necessario para a interface.
    echo Reinstale o Python pelo site python.org e mantenha marcada a opcao
    echo "tcl/tk and IDLE" na instalacao.
    echo.
    pause
    exit /b 1
)

rem ---------- 2. Ambiente virtual ----------
echo [2/6] Criando ambiente virtual...
%PY% -m venv venv
if errorlevel 1 (
    echo ERRO ao criar o ambiente virtual.
    pause
    exit /b 1
)

rem ---------- 3. Dependencias ----------
echo [3/6] Instalando yt-dlp...
venv\Scripts\python.exe -m pip install --upgrade pip >nul
venv\Scripts\python.exe -m pip install --upgrade -r requirements.txt
if errorlevel 1 (
    echo ERRO ao instalar as dependencias. Verifique sua conexao com a internet.
    pause
    exit /b 1
)

rem ---------- 4. ffmpeg ----------
echo [4/6] Verificando o ffmpeg...
where ffmpeg >nul 2>nul
if errorlevel 1 (
    where winget >nul 2>nul
    if errorlevel 1 (
        echo ffmpeg nao encontrado e o winget nao esta disponivel.
        echo Instale o ffmpeg manualmente: https://www.gyan.dev/ffmpeg/builds/
        echo e adicione a pasta bin ao PATH do Windows.
    ) else (
        echo Instalando o ffmpeg com o winget...
        winget install -e --id Gyan.FFmpeg --accept-source-agreements --accept-package-agreements
        echo.
        echo IMPORTANTE: se o ffmpeg foi instalado agora, saia e entre no Windows
        echo novamente, ou reinicie o PC, para ele ser reconhecido.
    )
) else (
    echo ffmpeg ja instalado.
)

rem ---------- 5. Deno ----------
echo [5/6] Verificando o Deno, necessario para o YouTube...
where deno >nul 2>nul
if errorlevel 1 (
    where winget >nul 2>nul
    if errorlevel 1 (
        echo Deno nao encontrado e o winget nao esta disponivel.
        echo Instale o Deno manualmente: https://docs.deno.com/runtime/getting_started/installation/
    ) else (
        echo Instalando o Deno com o winget...
        winget install -e --id DenoLand.Deno --accept-source-agreements --accept-package-agreements
        echo.
        echo IMPORTANTE: se o Deno foi instalado agora, saia e entre no Windows
        echo novamente, ou reinicie o PC, para ele ser reconhecido.
    )
) else (
    echo Deno ja instalado.
)

rem ---------- 6. Atalhos ----------
echo [6/6] Criando atalhos...
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0criar_atalho_windows.ps1"

echo.
echo ============================================
echo   Pronto!
echo   Abra "fishmusic" na Area de Trabalho
echo   ou no Menu Iniciar.
echo ============================================
echo.
pause
