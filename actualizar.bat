@echo off
REM ═══ Revisor de Proyectos — actualizar a la ultima version ═══
cd /d "%~dp0"

where git >nul 2>nul
if errorlevel 1 (
    echo No se encontro Git. Instalalo desde https://git-scm.com/download/win
    pause
    exit /b 1
)

echo Descargando la ultima version...
git pull

if exist .venv (
    call .venv\Scripts\activate.bat
    pip install -e . -q
)

echo.
echo Listo. Ya puedes iniciar con iniciar.bat
pause
