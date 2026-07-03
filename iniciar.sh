#!/usr/bin/env bash
# ═══ Revisor de Proyectos — iniciar ═══
cd "$(dirname "$0")"

if ! command -v python3 &>/dev/null; then
    echo "No se encontró Python 3. Instálalo con tu gestor de paquetes."
    exit 1
fi

if [ ! -d .venv ]; then
    echo "Primera vez: creando entorno e instalando dependencias…"
    python3 -m venv .venv
    . .venv/bin/activate
    pip install --upgrade pip -q
    pip install -e . -q
else
    . .venv/bin/activate
fi

echo
echo " Revisor de Proyectos: se abrirá el navegador en unos segundos."
echo " Deja esta terminal abierta mientras uses el programa."
echo
revisor web
