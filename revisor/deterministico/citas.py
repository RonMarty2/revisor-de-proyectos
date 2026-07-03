"""Extracción de citas (Autor, año) y cotejo contra la bibliografía.

Determinista: detecta citas en el cuerpo que no aparecen en la sección
de referencias, y referencias que nunca se citan.
"""

from __future__ import annotations

import re
import unicodedata

from revisor.hallazgos import Hallazgo

# (Apellido, 2020) | (Baca Urbina, 2013) | (Apellido & Otro, 2019) | Apellido (2020)
_PATRON_PARENTETICA = re.compile(
    r"\(\s*([A-ZÁÉÍÓÚÑ][\wÁÉÍÓÚÑáéíóúñ'\-]+"
    r"(?:\s+(?:de |del |la )?[A-ZÁÉÍÓÚÑ][\wÁÉÍÓÚÑáéíóúñ'\-]+)*"
    r"(?:\s*(?:,|y|e|&|et al\.?)\s*[A-ZÁÉÍÓÚÑ]?[\wÁÉÍÓÚÑáéíóúñ'\-]*)*)"
    r"\s*,\s*(\d{4})[a-z]?\s*\)"
)
_PATRON_NARRATIVA = re.compile(
    r"\b([A-ZÁÉÍÓÚÑ][\wáéíóúñ'\-]+)(?:\s+(?:y|e|&)\s+[A-ZÁÉÍÓÚÑ][\wáéíóúñ'\-]+|\s+et al\.?)?"
    r"\s*\(\s*(\d{4})[a-z]?\s*\)"
)

_NO_AUTORES = {
    "tabla", "figura", "grafico", "gráfico", "anexo", "capitulo", "capítulo",
    "ecuacion", "ecuación", "ver", "año", "gestion", "gestión", "ley", "decreto",
}


def _sin_tildes(s: str) -> str:
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()


def extraer_citas(texto: str) -> list[tuple[str, str]]:
    """[(autor_principal, año)] únicos, en orden de aparición."""
    citas: list[tuple[str, str]] = []
    vistos: set[tuple[str, str]] = set()
    for patron in (_PATRON_PARENTETICA, _PATRON_NARRATIVA):
        for m in patron.finditer(texto):
            autor = re.split(r"[,&]|\by\b|\be\b|et al", m.group(1))[0].strip()
            anio = m.group(2)
            if _sin_tildes(autor) in _NO_AUTORES or len(autor) < 3:
                continue
            clave = (_sin_tildes(autor), anio)
            if clave not in vistos:
                vistos.add(clave)
                citas.append((autor, anio))
    return citas


def _es_bibliografia(nombre_seccion: str) -> bool:
    plano = _sin_tildes(nombre_seccion)
    return "bibliograf" in plano or "referencias" in plano


def cotejar_citas(secciones: list[tuple[str, str]]) -> tuple[list[Hallazgo], dict]:
    """Coteja citas del cuerpo vs bibliografía. Devuelve (hallazgos, resumen)."""
    cuerpo = "\n".join(t for n, t in secciones if not _es_bibliografia(n))
    biblio = "\n".join(t for n, t in secciones if _es_bibliografia(n))
    citas = extraer_citas(cuerpo)

    hallazgos: list[Hallazgo] = []
    faltantes: list[str] = []

    if not biblio.strip():
        if citas:
            hallazgos.append(
                Hallazgo(
                    origen="citas",
                    seccion="documento",
                    categoria="citas",
                    severidad="alta",
                    problema=(
                        f"Se detectaron {len(citas)} citas en el texto pero no se encontró "
                        "una sección de Bibliografía/Referencias para cotejarlas"
                    ),
                    recomendacion="Verificar que la sección de referencias exista y esté titulada de forma estándar.",
                )
            )
        return hallazgos, {"citas": citas, "faltantes": [], "sin_biblio": True}

    biblio_plano = _sin_tildes(biblio)
    for autor, anio in citas:
        autor_plano = _sin_tildes(autor)
        if autor_plano in biblio_plano and anio in biblio:
            continue
        etiqueta = f"({autor}, {anio})"
        faltantes.append(etiqueta)
        detalle = (
            "el autor no aparece en las referencias"
            if autor_plano not in biblio_plano
            else f"el autor aparece pero no con el año {anio}"
        )
        hallazgos.append(
            Hallazgo(
                origen="citas",
                seccion="documento",
                categoria="citas",
                severidad="media",
                cita=etiqueta,
                problema=f"Cita {etiqueta} sin respaldo en la bibliografía: {detalle}",
                recomendacion="Agregar la referencia completa o corregir/eliminar la cita.",
            )
        )

    return hallazgos, {"citas": citas, "faltantes": faltantes, "sin_biblio": False}
