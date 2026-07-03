"""Carga y validación de la configuración global (config.yaml)."""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel, Field

RAIZ = Path(__file__).resolve().parent.parent
RUTA_CONFIG = RAIZ / "config.yaml"
RUTA_CONFIG_LOCAL = RAIZ / "config.local.yaml"


class ConfigMotor(BaseModel):
    base_url: str = "http://localhost:1234/v1"
    modelo: str = ""
    temperatura: float = 0.2
    top_p: float = 0.9
    max_tokens_respuesta: int = 3000
    contexto_seccion: int = 3000
    timeout_segundos: int = 600
    reintentos: int = 2


class ConfigSeccionador(BaseModel):
    cortes: list[str] = Field(
        default=[
            r"CAP[IÍ]TULO\s+[IVX0-9]+",
            r"INTRODUCCI[OÓ]N",
            r"RESUMEN\s+EJECUTIVO",
            r"CONCLUSIONES",
            r"RECOMENDACIONES",
            r"BIBLIOGRAF[IÍ]A",
            r"REFERENCIAS(\s+BIBLIOGR[AÁ]FICAS)?",
            r"ANEXOS?",
        ]
    )


class ConfigResiduos(BaseModel):
    rubros_ajenos: list[str] = Field(default_factory=list)


class ConfigMuestraRef(BaseModel):
    z_95: float = 1.96
    p: float = 0.5
    error: float = 0.05


class ConfigReferencia(BaseModel):
    aportes_patronales: dict[str, float] = Field(
        default={
            "CNS": 0.10,
            "riesgo_profesional": 0.0171,
            "provivienda": 0.02,
            "aporte_patronal_solidario": 0.03,
        }
    )
    muestra: ConfigMuestraRef = Field(default_factory=ConfigMuestraRef)


class ConfigVerificacion(BaseModel):
    tolerancia_muestra: float = 2
    tolerancia_tir: float = 0.03
    tolerancia_van_relativa: float = 0.02
    tasas_van: list[float] = Field(default=[0.10, 0.12, 0.15, 0.20, 0.25])


class Config(BaseModel):
    motor: ConfigMotor = Field(default_factory=ConfigMotor)
    proyectos_dir: str = "proyectos"
    seccionador: ConfigSeccionador = Field(default_factory=ConfigSeccionador)
    residuos: ConfigResiduos = Field(default_factory=ConfigResiduos)
    referencia: ConfigReferencia = Field(default_factory=ConfigReferencia)
    verificacion: ConfigVerificacion = Field(default_factory=ConfigVerificacion)

    @property
    def ruta_proyectos(self) -> Path:
        ruta = Path(self.proyectos_dir)
        if not ruta.is_absolute():
            ruta = RAIZ / ruta
        ruta.mkdir(parents=True, exist_ok=True)
        return ruta


def _fusionar(base: dict, encima: dict) -> dict:
    resultado = dict(base)
    for clave, valor in encima.items():
        if isinstance(valor, dict) and isinstance(resultado.get(clave), dict):
            resultado[clave] = _fusionar(resultado[clave], valor)
        else:
            resultado[clave] = valor
    return resultado


def cargar_config() -> Config:
    """Lee config.yaml y, si existe, config.local.yaml encima (ajustes del usuario)."""
    datos: dict = {}
    for ruta in (RUTA_CONFIG, RUTA_CONFIG_LOCAL):
        if ruta.exists():
            contenido = yaml.safe_load(ruta.read_text(encoding="utf-8")) or {}
            datos = _fusionar(datos, contenido)
    return Config.model_validate(datos)


def guardar_config_local(cambios: dict) -> Config:
    """Persiste ajustes del usuario en config.local.yaml (no pisa config.yaml versionado)."""
    actual: dict = {}
    if RUTA_CONFIG_LOCAL.exists():
        actual = yaml.safe_load(RUTA_CONFIG_LOCAL.read_text(encoding="utf-8")) or {}
    nuevo = _fusionar(actual, cambios)
    RUTA_CONFIG_LOCAL.write_text(
        yaml.safe_dump(nuevo, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    return cargar_config()
