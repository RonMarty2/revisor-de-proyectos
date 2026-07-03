#!/usr/bin/env bash
# ═══ Revisor de Proyectos — actualizar a la última versión ═══
cd "$(dirname "$0")"
git pull
if [ -d .venv ]; then
    . .venv/bin/activate
    pip install -e . -q
fi
echo "Listo. Ya puedes iniciar con ./iniciar.sh"
