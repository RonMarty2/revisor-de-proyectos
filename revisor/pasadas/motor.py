"""Motor de pasadas: ejecuta cada prompt sobre su sección con contexto limpio.

- Cada pasada es un chat nuevo (el contexto sucio degrada al modelo chico).
- Las secciones largas se parten en trozos por párrafo.
- Las salidas se cachean por hash (plantilla + sección + modelo): re-ejecutar
  una auditoría no repite lo que no cambió.
- Toda salida es JSON validado; el texto libre del modelo nunca entra directo
  al informe.
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from jinja2 import Environment, FileSystemLoader
from pydantic import BaseModel, Field, ValidationError

from revisor.config import Config
from revisor.hallazgos import Hallazgo, Severidad
from revisor.llm.cliente import ClienteLMStudio, ErrorMotor
from revisor.proyecto import Proyecto

RUTA_PROMPTS = Path(__file__).parent / "prompts"


# ── definición de pasadas ─────────────────────────────────────────


@dataclass
class PasadaDef:
    id: str
    titulo: str
    plantilla: str
    modo: str  # "por_seccion" | "tematica" | "especial"
    categoria: str = "fondo"
    claves: list[str] = field(default_factory=list)


PASADAS: dict[str, PasadaDef] = {
    "P1": PasadaDef("P1", "Forma", "p1_forma.md", "por_seccion", categoria="forma"),
    "P2": PasadaDef(
        "P2", "Metodología y muestreo", "p2_metodologia.md", "tematica",
        claves=["objetivo general", "objetivos especificos", "universo", "muestra",
                "metodologia", "marco referencial", "justificacion", "alcance"],
    ),
    "P3": PasadaDef(
        "P3", "Análisis del entorno (PESTEL/FODA/Porter)", "p3_entorno.md", "tematica",
        claves=["pestel", "foda", "porter", "fortalezas", "debilidades", "oportunidades",
                "amenazas", "rivalidad", "nuevos entrantes", "politico", "macroentorno"],
    ),
    "P4": PasadaDef(
        "P4", "Estudio de mercado y tabulación", "p4_mercado.md", "tematica",
        claves=["encuesta", "tabulacion", "pregunta", "demanda", "chi cuadrado",
                "frecuencia", "cuestionario", "entrevista", "estudio de mercado"],
    ),
    "P5": PasadaDef(
        "P5", "Marco propositivo (admin/comercial/técnico)", "p5_propuesta.md", "tematica",
        claves=["mision", "vision", "organigrama", "manual de funciones", "estrategia",
                "localizacion", "macro localizacion", "micro localizacion", "producto",
                "precio", "plaza", "promocion", "proceso productivo", "maquinaria", "equipos"],
    ),
    "P6": PasadaDef(
        "P6", "Estudio financiero", "p6_financiero.md", "tematica",
        claves=["inversion", "flujo de caja", "van", "tir", "costos fijos", "depreciacion",
                "punto de equilibrio", "financiamiento", "sueldos", "planilla",
                "estado de resultados", "capital de trabajo"],
    ),
    "P7": PasadaDef("P7", "Coherencia cruzada (ficha de hechos)", "p7_coherencia.md", "especial", categoria="coherencia"),
}


# ── esquema de salida que se exige al modelo ──────────────────────


class HallazgoLLM(BaseModel):
    cita: str = ""
    problema: str
    recomendacion: str = ""
    severidad: str = "media"
    pregunta_tribunal: str = ""


class SalidaPasada(BaseModel):
    hallazgos: list[HallazgoLLM] = Field(default_factory=list)
    ficha: list[str] = Field(default_factory=list)


_SEVERIDADES = {"critica", "alta", "media", "baja"}


def _normalizar_severidad(s: str) -> Severidad:
    plano = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower().strip()
    return plano if plano in _SEVERIDADES else "media"  # type: ignore[return-value]


# ── utilidades ────────────────────────────────────────────────────


def _plano(texto: str) -> str:
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()


def trocear(texto: str, max_caracteres: int) -> list[str]:
    """Parte por párrafos sin cortar ninguno al medio."""
    if len(texto) <= max_caracteres:
        return [texto]
    parrafos = re.split(r"\n\s*\n", texto)
    trozos, actual = [], ""
    for p in parrafos:
        if len(actual) + len(p) > max_caracteres and actual:
            trozos.append(actual)
            actual = ""
        actual += p + "\n\n"
    if actual.strip():
        trozos.append(actual)
    return trozos


def seleccionar_secciones(pasada: PasadaDef, secciones: list[tuple[str, Path]]) -> list[tuple[str, Path]]:
    """Enruta cada pasada temática a las secciones que le corresponden,
    puntuando por palabras clave en el contenido."""
    if pasada.modo == "por_seccion":
        return secciones
    puntajes = []
    for nombre, ruta in secciones:
        contenido = _plano(ruta.read_text(encoding="utf-8"))
        puntos = sum(contenido.count(clave) for clave in pasada.claves)
        puntajes.append((puntos, nombre, ruta))
    puntajes.sort(key=lambda t: -t[0])
    elegidas = [(n, r) for p, n, r in puntajes if p >= 5]
    if not elegidas and puntajes and puntajes[0][0] > 0:
        elegidas = [(puntajes[0][1], puntajes[0][2])]
    return elegidas


def extraer_lineas_candidatas(texto: str, max_lineas: int = 220) -> str:
    """Pre-filtro para la pasada de datos: líneas con números relevantes."""
    patron = re.compile(
        r"(muestra|universo|poblaci[oó]n|capacidad|demanda|precio|van\b|tir\b|"
        r"inversi[oó]n|flujo|costo|punto de equilibrio|tasa|crecimiento|"
        r"producci[oó]n|ventas|pureza)",
        re.IGNORECASE,
    )
    lineas = []
    for linea in texto.splitlines():
        if patron.search(linea) and re.search(r"\d", linea):
            limpia = re.sub(r"\s+", " ", linea).strip()
            if limpia and limpia not in lineas:
                lineas.append(limpia)
    return "\n".join(lineas[:max_lineas])


# ── motor ─────────────────────────────────────────────────────────


class MotorPasadas:
    def __init__(self, config: Config, proyecto: Proyecto, progreso: Callable[[str], None] = print):
        self.config = config
        self.proyecto = proyecto
        self.progreso = progreso
        self.cliente = ClienteLMStudio(config.motor)
        self.jinja = Environment(loader=FileSystemLoader(RUTA_PROMPTS), keep_trailing_newline=True)
        self.system = (RUTA_PROMPTS / "system.md").read_text(encoding="utf-8")

    # caché ---------------------------------------------------------
    def _hash(self, plantilla: str, contenido: str) -> str:
        base = self.system + plantilla + contenido + self.config.motor.modelo
        return hashlib.sha1(base.encode("utf-8")).hexdigest()[:16]

    def _ruta_cache(self, pasada_id: str, etiqueta: str) -> Path:
        etiqueta = re.sub(r"[^\w\-]+", "_", etiqueta)[:80]
        return self.proyecto.ruta_pasadas / f"{pasada_id}__{etiqueta}.json"

    def _leer_cache(self, ruta: Path, hash_actual: str) -> dict | None:
        if ruta.exists():
            datos = json.loads(ruta.read_text(encoding="utf-8"))
            if datos.get("hash") == hash_actual:
                return datos
        return None

    # ejecución -----------------------------------------------------
    def _llamar(self, prompt: str) -> SalidaPasada:
        datos = self.cliente.chat_json(self.system, prompt)
        try:
            return SalidaPasada.model_validate(datos)
        except ValidationError:
            # tolerar variantes: lista suelta de hallazgos, claves con mayúsculas
            if isinstance(datos.get("hallazgos"), list):
                limpios = [h for h in datos["hallazgos"] if isinstance(h, dict) and h.get("problema")]
                return SalidaPasada(
                    hallazgos=[HallazgoLLM.model_validate(h) for h in limpios],
                    ficha=[str(f) for f in datos.get("ficha", []) if f],
                )
            raise ErrorMotor(f"El modelo devolvió JSON con estructura inesperada: {list(datos.keys())}")

    def ejecutar_pasada(self, pasada_id: str, contexto_extra: dict | None = None) -> list[dict]:
        """Corre una pasada sobre sus secciones. Devuelve las salidas (una por trozo)."""
        pasada = PASADAS[pasada_id]
        plantilla = self.jinja.get_template(pasada.plantilla)
        plantilla_texto = (RUTA_PROMPTS / pasada.plantilla).read_text(encoding="utf-8")
        max_chars = self.config.motor.contexto_seccion * 3  # ≈3 caracteres por token en español

        objetivos = seleccionar_secciones(pasada, self.proyecto.secciones())
        if not objetivos:
            self.progreso(f"{pasada_id}: no se encontró una sección que corresponda; se omite.")
            return []

        salidas: list[dict] = []
        hallazgos_pasada: list[Hallazgo] = []
        for nombre, ruta in objetivos:
            texto = ruta.read_text(encoding="utf-8")
            trozos = trocear(texto, max_chars)
            for i, trozo in enumerate(trozos):
                etiqueta = nombre if len(trozos) == 1 else f"{nombre} (parte {i + 1} de {len(trozos)})"
                contexto = {"seccion_nombre": etiqueta, "seccion_texto": trozo, **(contexto_extra or {})}
                prompt = plantilla.render(**contexto)
                h = self._hash(plantilla_texto, prompt)
                ruta_cache = self._ruta_cache(pasada_id, etiqueta)
                cacheado = self._leer_cache(ruta_cache, h)
                if cacheado:
                    self.progreso(f"{pasada_id} · {etiqueta}: sin cambios, se reutiliza el resultado anterior.")
                    salida = SalidaPasada.model_validate(cacheado["salida"])
                else:
                    self.progreso(f"{pasada_id} · {etiqueta}: consultando al modelo…")
                    salida = self._llamar(prompt)
                    ruta_cache.write_text(
                        json.dumps({"hash": h, "seccion": etiqueta, "salida": salida.model_dump()},
                                   ensure_ascii=False, indent=2),
                        encoding="utf-8",
                    )
                    self.progreso(
                        f"{pasada_id} · {etiqueta}: {len(salida.hallazgos)} hallazgos, "
                        f"{len(salida.ficha)} datos para la ficha."
                    )
                salidas.append({"seccion": etiqueta, "salida": salida})
                for hl in salida.hallazgos:
                    hallazgos_pasada.append(
                        Hallazgo(
                            origen=pasada_id,
                            seccion=nombre,
                            categoria=pasada.categoria,  # type: ignore[arg-type]
                            severidad=_normalizar_severidad(hl.severidad),
                            cita=hl.cita,
                            problema=hl.problema,
                            recomendacion=hl.recomendacion,
                            pregunta_tribunal=hl.pregunta_tribunal,
                        )
                    )

        self.proyecto.hallazgos.reemplazar_origen(pasada_id, hallazgos_pasada)
        return salidas

    def chat_libre(self, prompt: str, temperatura: float | None = None) -> str:
        return self.cliente.chat(self.system, prompt, temperatura=temperatura)

    def chat_json_libre(self, prompt: str) -> dict:
        return self.cliente.chat_json(self.system, prompt)
