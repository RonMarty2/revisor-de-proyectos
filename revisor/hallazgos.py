"""Modelo y almacén de hallazgos de la revisión.

Cada hallazgo es trazable: de qué pasada salió, en qué sección está,
con qué cita textual. Los hallazgos de origen determinista (Python)
nacen aceptados; los del modelo nacen pendientes y el docente los
acepta o rechaza antes del informe final.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

Severidad = Literal["critica", "alta", "media", "baja"]
Estado = Literal["pendiente", "aceptado", "rechazado"]
Categoria = Literal["forma", "fondo", "numerico", "residuo", "coherencia", "citas"]

ORIGENES_DETERMINISTAS = {"residuos", "citas", "verificador"}


class Hallazgo(BaseModel):
    id: str = ""
    origen: str  # "residuos" | "citas" | "verificador" | "P1".."P7"
    seccion: str = "documento"
    categoria: Categoria = "fondo"
    severidad: Severidad = "media"
    cita: str = ""  # cita textual o contexto donde está el problema
    problema: str
    recomendacion: str = ""
    pregunta_tribunal: str = ""  # qué preguntaría un tribunal (P7)
    estado: Estado = "pendiente"

    def model_post_init(self, __context) -> None:
        if not self.id:
            base = f"{self.origen}|{self.seccion}|{self.cita}|{self.problema}"
            self.id = hashlib.sha1(base.encode("utf-8")).hexdigest()[:12]
        if self.estado == "pendiente" and self.origen in ORIGENES_DETERMINISTAS:
            self.estado = "aceptado"


class AlmacenHallazgos:
    """Persistencia simple en hallazgos.json dentro del workspace del proyecto."""

    def __init__(self, ruta: Path):
        self.ruta = ruta

    def listar(self) -> list[Hallazgo]:
        if not self.ruta.exists():
            return []
        datos = json.loads(self.ruta.read_text(encoding="utf-8"))
        return [Hallazgo.model_validate(h) for h in datos]

    def _guardar(self, hallazgos: list[Hallazgo]) -> None:
        self.ruta.write_text(
            json.dumps([h.model_dump() for h in hallazgos], ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def agregar(self, nuevos: list[Hallazgo]) -> int:
        """Agrega hallazgos evitando duplicados (por id). Devuelve cuántos entraron."""
        actuales = self.listar()
        ids = {h.id for h in actuales}
        agregados = 0
        for h in nuevos:
            if h.id not in ids:
                actuales.append(h)
                ids.add(h.id)
                agregados += 1
        self._guardar(actuales)
        return agregados

    def reemplazar_origen(self, origen: str, nuevos: list[Hallazgo]) -> int:
        """Borra los hallazgos de un origen y pone los nuevos (re-ejecución de una pasada).

        Conserva el estado (aceptado/rechazado) de hallazgos idénticos ya revisados.
        """
        actuales = self.listar()
        previos = {h.id: h for h in actuales if h.origen == origen}
        restantes = [h for h in actuales if h.origen != origen]
        for h in nuevos:
            if h.id in previos:
                h.estado = previos[h.id].estado
        self._guardar(restantes + nuevos)
        return len(nuevos)

    def actualizar_estado(self, hallazgo_id: str, estado: Estado) -> bool:
        actuales = self.listar()
        for h in actuales:
            if h.id == hallazgo_id:
                h.estado = estado
                self._guardar(actuales)
                return True
        return False

    def editar(self, hallazgo_id: str, problema: str, recomendacion: str) -> bool:
        actuales = self.listar()
        for h in actuales:
            if h.id == hallazgo_id:
                h.problema = problema
                h.recomendacion = recomendacion
                self._guardar(actuales)
                return True
        return False

    def aceptados(self) -> list[Hallazgo]:
        return [h for h in self.listar() if h.estado == "aceptado"]
