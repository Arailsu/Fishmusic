@echo off
setlocal
cd /d "%~dp0"

rem ============================================================
rem  Gera o executavel e o instalador do Windows.
rem  Requisitos: Python 3.9+ (com Tkinter) e, opcionalmente,
rem  Inno Setup 6 (https://jrsoftware.org/isinfo.php) para o instalador.
rem  Resultado: _build\dist\fishmusic  e  _build\installer\*.exe
rem ============================================================

set "VERSAO=1.0.0"
if not "%~1"=="" set "VERSAO=%~1"

set "PY="
where py >nul 2>nul
if not errorlevel 1 set "PY=py -3"
if not defined PY (
    where python >nul 2>nul
    if not errorlevel 1 set "PY=python"
)
if not defined PY goto :sem_python

echo [1/5] Preparando ambiente de build...
%PY% -m venv _build\venv
if errorlevel 1 goto :erro
_build\venv\Scripts\python.exe -m pip install --upgrade pip pyinstaller >nul
if errorlevel 1 goto :erro

echo [2/5] Baixando yt-dlp, ffmpeg e Deno...
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0packaging\baixar_binarios.ps1"
if errorlevel 1 goto :erro

echo [3/5] Gerando o executavel com PyInstaller...
if exist _build\dist rmdir /s /q _build\dist
_build\venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --windowed --name fishmusic --icon assets\fishmusic.ico --add-data "assets;assets" --distpath _build\dist --workpath _build\pyi fishmusic.py
if errorlevel 1 goto :erro

echo [4/5] Copiando yt-dlp, ffmpeg e Deno para o programa...
xcopy /E /I /Y /Q _build\bin _build\dist\fishmusic\bin >nul
if errorlevel 1 goto :erro

echo [5/5] Gerando o instalador...
set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if exist "%ISCC%" goto :compilar
set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if exist "%ISCC%" goto :compilar
goto :sem_inno

:compilar
"%ISCC%" /DAppVersion=%VERSAO% packaging\instalador.iss
if errorlevel 1 goto :erro
echo.
echo Pronto! Instalador em: _build\installer
echo Versao portatil em:    _build\dist\fishmusic
pause
exit /b 0

:sem_inno
echo.
echo Inno Setup nao encontrado, entao o instalador nao foi gerado.
echo O programa ja funciona em: _build\dist\fishmusic\fishmusic.exe
echo Para gerar o instalador, instale o Inno Setup 6 e rode este arquivo de novo.
pause
exit /b 0

:sem_python
echo Python nao encontrado. Instale em https://www.python.org/downloads/
pause
exit /b 1

:erro
echo.
echo ERRO durante o build. Veja as mensagens acima.
pause
exit /b 1
