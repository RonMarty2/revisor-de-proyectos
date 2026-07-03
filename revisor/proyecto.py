"""Workspace por proyecto: carpeta con secciones, datos, ficha, hallazgos e informe.

Estructura de proyectos/<slug>/:
    original.pdf        copia del PDF subido
    doc.txt             texto completo extraído
    secciones/          NN_nombre.txt por capítulo
    datos.yaml          números extraídos (LLM propone, humano valida)
    verificacion.json   resultados de los cálculos de Python
    ficha.yaml          ficha de hechos compilada de P2-P6
    hallazgos.json      todos los hallazgos con su estado
    pasadas/            salidas crudas de cada pasada (caché)
    informe.md          informe final
    estado.json         qué pasos corrieron y cuándo
"""

from __future__ import annotations

import json
import re
import shutil
import unicodedata
from datetime import datetime
from pathlib import Path

from revisor.hallazgos import AlmacenHallazgos

PASOS = [
    "ingesta",
    "analisis",
    "datos",
    "verificacion",
    "auditoria",
    "ficha",
    "coherencia",
    "informe",
]


def _slug(nombre: str) -> str:
    s = unicodedata.normalize("NFKD", nombre).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-zA-Z0-9]+", "-", s).strip("-").lower()
    return s or "proyecto"


class Proyecto:
    def __init__(self, raiz: Path):
        self.raiz = raiz
        self.slug = raiz.name

    # ── rutas ─────────────────────────────────────────────────────
    @property
    def ruta_pdf(self) -> Path:
        return self.raiz / "original.pdf"

    @property
    def ruta_texto(self) -> Path:
        return self.raiz / "doc.txt"

    @property
    def ruta_secciones(self) -> Path:
        return self.raiz / "secciones"

    @property
    def ruta_datos(self) -> Path:
        return self.raiz / "datos.yaml"

    @property
    def ruta_verificacion(self) -> Path:
        return self.raiz / "verificacion.json"

    @property
    def ruta_ficha(self) -> Path:
        return self.raiz / "ficha.yaml"

    @property
    def ruta_pasadas(self) -> Path:
        return self.raiz / "pasadas"

    @property
    def ruta_informe(self) -> Path:
        return self.raiz / "informe.md"

    @property
    def ruta_estado(self) -> Path:
        return self.raiz / "estado.json"

    @property
    def hallazgos(self) -> AlmacenHallazgos:
        return AlmacenHallazgos(self.raiz / "hallazgos.json")

    # ── ciclo de vida ─────────────────────────────────────────────
    @classmethod
    def crear(cls, pdf: Path, nombre: str, proyectos_dir: Path) -> "Proyecto":
        slug = _slug(nombre)
        raiz = proyectos_dir / slug
        contador = 2
        while raiz.exists():
            raiz = proyectos_dir / f"{slug}-{contador}"
            contador += 1
        raiz.mkdir(parents=True)
        (raiz / "secciones").mkdir()
        (raiz / "pasadas").mkdir()
        shutil.copy(pdf, raiz / "original.pdf")
        proyecto = cls(raiz)
        proyecto._escribir_estado({"nombre": nombre, "creado": datetime.now().isoformat(), "pasos": {}})
        return proyecto

    @classmethod
    def abrir(cls, slug: str, proyectos_dir: Path) -> "Proyecto":
        raiz = proyectos_dir / slug
        if not raiz.is_dir():
            raise FileNotFoundError(f"No existe el proyecto '{slug}' en {proyectos_dir}")
        return cls(raiz)

    @classmethod
    def listar(cls, proyectos_dir: Path) -> list["Proyecto"]:
        if not proyectos_dir.is_dir():
            return []
        proyectos = [cls(p) for p in sorted(proyectos_dir.iterdir()) if (p / "estado.json").exists()]
        proyectos.sort(key=lambda p: p.estado.get("creado", ""), reverse=True)
        return proyectos

    def eliminar(self) -> None:
        shutil.rmtree(self.raiz)

    # ── estado ────────────────────────────────────────────────────
    @property
    def estado(self) -> dict:
        if not self.ruta_estado.exists():
            return {"nombre": self.slug, "pasos": {}}
        return json.loads(self.ruta_estado.read_text(encoding="utf-8"))

    def _escribir_estado(self, estado: dict) -> None:
        self.ruta_estado.write_text(
            json.dumps(estado, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    @property
    def nombre(self) -> str:
        return self.estado.get("nombre", self.slug)

    def marcar_paso(self, paso: str, **meta) -> None:
        estado = self.estado
        estado.setdefault("pasos", {})[paso] = {
            "fecha": datetime.now().isoformat(timespec="seconds"),
            **meta,
        }
        self._escribir_estado(estado)

    def paso_hecho(self, paso: str) -> bool:
        return paso in self.estado.get("pasos", {})

    def guardar_meta(self, **claves) -> None:
        estado = self.estado
        estado.update(claves)
        self._escribir_estado(estado)

    # ── secciones ─────────────────────────────────────────────────
    def secciones(self) -> list[tuple[str, Path]]:
        """[(nombre legible, ruta)] ordenadas por número."""
        if not self.ruta_secciones.is_dir():
            return []
        resultado = []
        for ruta in sorted(self.ruta_secciones.glob("*.txt")):
            nombre = re.sub(r"^\d+_", "", ruta.stem).replace("_", " ")
            resultado.append((nombre, ruta))
        return resultado

    def texto_completo(self) -> str:
        return self.ruta_texto.read_text(encoding="utf-8") if self.ruta_texto.exists() else ""
