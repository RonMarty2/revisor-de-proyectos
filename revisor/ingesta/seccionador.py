"""Parte el texto del documento en secciones por títulos de capítulo.

El modelo chico nunca ve el documento entero: cada pasada recibe una
sección. Los patrones de corte son configurables (config.yaml).
"""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path


def _patron_cortes(cortes: list[str]) -> re.Pattern:
    # Título de sección: línea que EMPIEZA con uno de los patrones,
    # opcionalmente numerada ("1. INTRODUCCIÓN") y con cola corta
    # ("CAPÍTULO I: MARCO REFERENCIAL").
    alternativas = "|".join(f"(?:{c})" for c in cortes)
    return re.compile(
        rf"^[ \t]*(?:\d+\.?\s*)?({alternativas})\b[^\n]{{0,80}}$",
        re.IGNORECASE | re.MULTILINE,
    )


def _nombre_archivo(titulo: str) -> str:
    limpio = re.sub(r"[^\wÁÉÍÓÚÑáéíóúñ ]", "", titulo).strip()
    limpio = re.sub(r"\s+", "_", limpio)
    return limpio[:60] or "seccion"


def seccionar(texto: str, cortes: list[str]) -> list[tuple[str, str]]:
    """Devuelve [(titulo, contenido)] en orden de aparición.

    Lo anterior al primer corte queda como "preliminares". Se ignoran
    los cortes que aparecen en el índice (secciones de <400 caracteres
    seguidas de otro corte se fusionan con la detección real más adelante,
    por eso solo tomamos la ÚLTIMA aparición de cada título repetido).
    """
    patron = _patron_cortes(cortes)
    apariciones = list(patron.finditer(texto))

    # Un mismo título suele aparecer en el índice y luego en el cuerpo:
    # nos quedamos con la última aparición de cada título. La clave de
    # duplicado es el núcleo del título (grupo 1: "CAPÍTULO I"), sin tildes
    # ni la cola ("...: MARCO REFERENCIAL" o los puntos del índice).
    ultimas: dict[str, re.Match] = {}
    for m in apariciones:
        nucleo = re.sub(r"\s+", " ", m.group(1).strip().upper())
        clave = unicodedata.normalize("NFKD", nucleo).encode("ascii", "ignore").decode()
        ultimas[clave] = m
    marcas = sorted(ultimas.values(), key=lambda m: m.start())

    if not marcas:
        return [("documento completo", texto)]

    secciones: list[tuple[str, str]] = []
    if texto[: marcas[0].start()].strip():
        secciones.append(("preliminares", texto[: marcas[0].start()]))
    for i, m in enumerate(marcas):
        fin = marcas[i + 1].start() if i + 1 < len(marcas) else len(texto)
        titulo = re.sub(r"\s+", " ", m.group(0).strip())
        secciones.append((titulo, texto[m.start():fin]))
    return secciones


def escribir_secciones(secciones: list[tuple[str, str]], destino: Path) -> list[Path]:
    destino.mkdir(parents=True, exist_ok=True)
    for viejo in destino.glob("*.txt"):
        viejo.unlink()
    rutas = []
    for n, (titulo, contenido) in enumerate(secciones):
        ruta = destino / f"{n:02d}_{_nombre_archivo(titulo)}.txt"
        ruta.write_text(contenido, encoding="utf-8")
        rutas.append(ruta)
    return rutas
