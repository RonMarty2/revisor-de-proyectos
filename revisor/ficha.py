"""Ficha de hechos: afirmaciones textuales extraídas por P2-P6, compiladas
para que P7 busque contradicciones SIN ver el documento entero.

El docente puede editarla (agregar/quitar líneas) antes de correr P7.
"""

from __future__ import annotations

import json
from pathlib import Path

import yaml

from revisor.proyecto import Proyecto


def compilar_ficha(proyecto: Proyecto) -> list[dict]:
    """Junta las líneas 'ficha' de todas las salidas de pasadas cacheadas."""
    lineas: list[dict] = []
    vistas: set[str] = set()
    for ruta in sorted(proyecto.ruta_pasadas.glob("P*__*.json")):
        datos = json.loads(ruta.read_text(encoding="utf-8"))
        pasada = ruta.name.split("__")[0]
        for linea in datos.get("salida", {}).get("ficha", []):
            texto = str(linea).strip()
            if texto and texto not in vistas:
                vistas.add(texto)
                lineas.append({"texto": texto, "origen": pasada, "seccion": datos.get("seccion", "")})
    return lineas


def guardar_ficha(proyecto: Proyecto, lineas: list[dict]) -> None:
    proyecto.ruta_ficha.write_text(
        yaml.safe_dump(lineas, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )


def cargar_ficha(proyecto: Proyecto) -> list[dict]:
    if not proyecto.ruta_ficha.exists():
        return []
    return yaml.safe_load(proyecto.ruta_ficha.read_text(encoding="utf-8")) or []


def ficha_como_texto(lineas: list[dict]) -> str:
    """Formato que consume el prompt P7."""
    return "\n".join(f"- [{l.get('origen', '?')}] {l['texto']}" for l in lineas)
