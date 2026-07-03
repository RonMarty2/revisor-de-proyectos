"""Modelo de los datos numéricos del proyecto (datos.yaml).

Todos los campos son opcionales: cada verificación corre solo si sus
datos están presentes. El LLM propone estos valores (pasada de datos)
con la cita textual de origen; el docente los valida antes de calcular.
"""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel, Field


class DatoConFuente(BaseModel):
    """Un valor numérico con la cita textual de donde salió (trazabilidad)."""

    valor: float | None = None
    fuente: str = ""  # cita textual o tabla de origen


class DatosFinancieros(BaseModel):
    # ── Muestreo (Capítulo I) ─────────────────────────────────────
    universo_N: float | None = None
    muestra_n: float | None = None
    confianza_z: float = 1.96
    proporcion_p: float = 0.5
    error_e: float = 0.05

    # ── Inversión y flujos (Capítulo financiero) ──────────────────
    inversion: float | None = None
    flujos: list[float] = Field(default_factory=list)  # flujo neto por año
    tasa_descuento: float | None = None  # TMAR/WACC declarada (decimal)
    van_declarado: float | None = None
    tir_declarada: float | None = None  # decimal (0.80 = 80%)
    prc_declarado: float | None = None  # años
    bc_declarado: float | None = None   # relación beneficio/costo

    # ── Capacidad vs demanda ──────────────────────────────────────
    capacidad_mensual: float | None = None
    ventas_mensuales_ano1: float | None = None
    crecimiento_anual: float | None = None  # decimal (0.05 = 5%)
    produccion_anual: float | None = None
    ventas_anuales: float | None = None
    capacidad_anual: float | None = None

    # ── Precios (deben ser consistentes entre secciones) ──────────
    precios: dict[str, float] = Field(default_factory=dict)
    # ej. {"flujo de caja": 350, "estrategia comercial": 350, "punto de equilibrio": 197.99}

    # ── Punto de equilibrio ───────────────────────────────────────
    costos_fijos: float | None = None
    precio_unitario: float | None = None
    costo_variable_unitario: float | None = None
    punto_equilibrio_declarado: float | None = None  # unidades

    # ── Mezcla de producción vs mercado (proporciones 0-1) ────────
    mix_produccion: dict[str, float] = Field(default_factory=dict)
    mix_mercado: dict[str, float] = Field(default_factory=dict)

    # ── Fuentes textuales (para trazabilidad en el informe) ───────
    fuentes: dict[str, str] = Field(default_factory=dict)

    def guardar(self, ruta: Path) -> None:
        datos = self.model_dump(exclude_none=True)
        ruta.write_text(
            yaml.safe_dump(datos, allow_unicode=True, sort_keys=False),
            encoding="utf-8",
        )

    @classmethod
    def cargar(cls, ruta: Path) -> "DatosFinancieros":
        if not ruta.exists():
            return cls()
        datos = yaml.safe_load(ruta.read_text(encoding="utf-8")) or {}
        return cls.model_validate(datos)
