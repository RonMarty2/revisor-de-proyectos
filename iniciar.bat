@echo off
REM ═══ Revisor de Proyectos — iniciar (doble clic) ═══
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
    echo No se encontro Python. Instalalo desde https://www.python.org/downloads/
    echo IMPORTANTE: marca la casilla "Add Python to PATH" al instalar.
    pause
    exit /b 1
)

if not exist .venv (
    echo Primera vez: creando entorno e instalando dependencias...
    python -m venv .venv
    call .venv\Scripts\activate.bat
    python -m pip install --upgrade pip -q
    pip install -e . -q
) else (
    call .venv\Scripts\activate.bat
)

echo.
echo  Revisor de Proyectos: se abrira el navegador en unos segundos.
echo  Deja esta ventana abierta mientras uses el programa.
echo.
revisor web
pause
