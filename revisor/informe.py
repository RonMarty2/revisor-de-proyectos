"""Informe final: P8 redacta en el tono del docente usando SOLO los hallazgos
aceptados; se agrega un anexo determinista con la tabla completa de hallazgos
y los resultados numéricos, para trazabilidad."""

from __future__ import annotations

from datetime import date

from revisor.calculo.verificador import Check
from revisor.hallazgos import Hallazgo

_ORDEN_SEVERIDAD = {"critica": 0, "alta": 1, "media": 2, "baja": 3}
_NOMBRE_SEVERIDAD = {"critica": "CRÍTICA", "alta": "ALTA", "media": "MEDIA", "baja": "BAJA"}


def ordenar(hallazgos: list[Hallazgo]) -> list[Hallazgo]:
    return sorted(hallazgos, key=lambda h: (_ORDEN_SEVERIDAD.get(h.severidad, 9), h.seccion))


def hallazgos_a_texto(hallazgos: list[Hallazgo]) -> str:
    """Compilado que se pega dentro del prompt P8."""
    lineas = []
    for h in ordenar(hallazgos):
        linea = f"[{_NOMBRE_SEVERIDAD.get(h.severidad, '?')}] ({h.seccion}) {h.problema}"
        if h.cita:
            linea += f' | cita: "{h.cita[:200]}"'
        if h.recomendacion:
            linea += f" | corrección: {h.recomendacion}"
        if h.pregunta_tribunal:
            linea += f" | pregunta de tribunal: {h.pregunta_tribunal}"
        lineas.append(linea)
    return "\n".join(lineas)


def anexo_markdown(hallazgos: list[Hallazgo], checks: list[Check]) -> str:
    partes = ["\n\n---\n\n## Anexo: detalle de hallazgos (trazabilidad)\n"]
    partes.append("| Severidad | Sección | Origen | Problema |")
    partes.append("|---|---|---|---|")
    for h in ordenar(hallazgos):
        problema = h.problema.replace("|", "/").replace("\n", " ")
        partes.append(
            f"| {_NOMBRE_SEVERIDAD.get(h.severidad, '?')} | {h.seccion} | {h.origen} | {problema} |"
        )
    utiles = [c for c in checks if c.estado != "SIN_DATOS"]
    if utiles:
        partes.append("\n### Verificación numérica (Python, determinista)\n")
        for c in utiles:
            partes.append(f"- **{c.nombre}** [{c.estado}]: {c.detalle}")
    return "\n".join(partes)


def encabezado(nombre_proyecto: str, estudiante: str) -> str:
    return (
        f"# Informe de revisión — {nombre_proyecto}\n\n"
        f"**Estudiante:** {estudiante or 'no indicado'}  \n"
        f"**Fecha:** {date.today().isoformat()}  \n"
        f"**Generado por:** Revisor de Proyectos (auditoría asistida por IA local; "
        f"hallazgos filtrados por el docente)\n\n---\n\n"
    )


def informe_sin_modelo(hallazgos: list[Hallazgo]) -> str:
    """Fallback determinista si el modelo no está disponible: informe estructurado sin prosa."""
    grupos = {"forma": [], "fondo": [], "sugerencias": []}
    for h in ordenar(hallazgos):
        if h.categoria in ("forma", "residuo", "citas"):
            grupos["forma"].append(h)
        elif h.severidad == "baja":
            grupos["sugerencias"].append(h)
        else:
            grupos["fondo"].append(h)
    partes = []
    for titulo, clave in (
        ("Observaciones de forma", "forma"),
        ("Observaciones de fondo", "fondo"),
        ("Sugerencias", "sugerencias"),
    ):
        partes.append(f"## {titulo}\n")
        if not grupos[clave]:
            partes.append("Sin observaciones en este apartado.\n")
        for h in grupos[clave]:
            item = f"- **({h.seccion})** {h.problema}"
            if h.cita:
                item += f'\n  > "{h.cita[:250]}"'
            if h.recomendacion:
                item += f"\n  - Corrección: {h.recomendacion}"
            partes.append(item)
        partes.append("")
    return "\n".join(partes)
