"""Caza determinista de residuos: campos de Word rotos, LaTeX sin convertir,
texto de IA en segunda persona, restos de Markdown y rubros ajenos al proyecto.

Cero alucinación: todo lo que sale de aquí existe literalmente en el texto.
"""

from __future__ import annotations

import re

from revisor.hallazgos import Hallazgo

# (regex, descripción, severidad)
PATRONES_RESIDUO: list[tuple[str, str, str]] = [
    (
        r"¡Error!\s*Marcador no definido",
        "Campo de Word roto (referencia cruzada sin actualizar, típico en el índice)",
        "alta",
    ),
    (
        r"\$\\?[a-zA-Z]+\$|\$m\^?3\$|\\pm|\\frac\{|\\times|\\cdot",
        "Código LaTeX sin convertir (residuo de copiar desde una IA o editor externo)",
        "alta",
    ),
    (
        r"\b(tu|tus|te|eliges|puedes|tienes|necesitarás|si vas a)\b.{0,60}"
        r"(proyecto|planta|estudio|evaluación|inversión|capacidad|mercado)",
        "Posible texto de IA en segunda persona (un proyecto de grado no tutea al lector)",
        "alta",
    ),
    (
        r"¿[^?\n]{10,200}\?",
        "Pregunta dentro del texto: revisar si es residuo de IA o pertenece a la encuesta",
        "baja",
    ),
    (
        r"\*\*[^*\n]{2,80}\*\*|(?<![#\w])#{2,4}\s+\w",
        "Formato Markdown sin convertir (negritas ** o títulos ##): residuo de copiar desde una IA",
        "alta",
    ),
    (
        r"como (?:una? )?(?:IA|inteligencia artificial|modelo de lenguaje)",
        "Frase típica de asistente de IA dentro del documento",
        "critica",
    ),
    (
        r"\[(?:cita|fuente|autor|año|insertar|completar|nombre)[^\]\n]{0,40}\]",
        "Marcador de plantilla sin completar (ej. [insertar fuente])",
        "alta",
    ),
]


def _contexto(texto: str, inicio: int, fin: int, radio: int = 80) -> str:
    trozo = texto[max(0, inicio - radio): fin + radio]
    return re.sub(r"\s+", " ", trozo).strip()


def cazar_residuos(seccion: str, texto: str, rubros_ajenos: list[str]) -> list[Hallazgo]:
    hallazgos: list[Hallazgo] = []

    for patron, descripcion, severidad in PATRONES_RESIDUO:
        vistos: set[str] = set()
        for m in re.finditer(patron, texto, re.IGNORECASE):
            ctx = _contexto(texto, m.start(), m.end())
            if ctx in vistos:
                continue
            vistos.add(ctx)
            hallazgos.append(
                Hallazgo(
                    origen="residuos",
                    seccion=seccion,
                    categoria="residuo",
                    severidad=severidad,  # type: ignore[arg-type]
                    cita=ctx,
                    problema=descripcion,
                    recomendacion="Eliminar o corregir el residuo y releer el párrafo completo.",
                )
            )

    for palabra in rubros_ajenos:
        for m in re.finditer(re.escape(palabra), texto, re.IGNORECASE):
            hallazgos.append(
                Hallazgo(
                    origen="residuos",
                    seccion=seccion,
                    categoria="residuo",
                    severidad="critica",
                    cita=_contexto(texto, m.start(), m.end(), 90),
                    problema=(
                        f"Contenido de un rubro ajeno al proyecto ('{palabra}'): "
                        "indicio de texto copiado de otro documento o generado sin control"
                    ),
                    recomendacion="Eliminar el contenido ajeno y reescribir el párrafo para este proyecto.",
                )
            )

    return hallazgos
