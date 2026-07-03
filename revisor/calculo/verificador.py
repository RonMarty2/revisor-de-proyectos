"""Verificación numérica determinista: la matemática que el modelo chico no puede hacer.

Cada verificación devuelve un Check con estado OK/ERROR/ADVERTENCIA/SIN_DATOS.
La salida formateada se inyecta en el prompt financiero (P6): el modelo
no calcula, interpreta resultados ya calculados.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

import numpy_financial as npf
from pydantic import BaseModel, Field

from revisor.calculo.modelos import DatosFinancieros
from revisor.config import ConfigVerificacion
from revisor.hallazgos import Hallazgo

EstadoCheck = Literal["OK", "ERROR", "ADVERTENCIA", "SIN_DATOS"]


class Check(BaseModel):
    nombre: str
    estado: EstadoCheck
    detalle: str
    valores: dict = Field(default_factory=dict)


def _van(inversion: float, flujos: list[float], tasa: float) -> float:
    return -inversion + sum(f / (1 + tasa) ** (i + 1) for i, f in enumerate(flujos))


def verificar(datos: DatosFinancieros, cfg: ConfigVerificacion) -> list[Check]:
    checks: list[Check] = []
    checks.append(_check_muestra(datos, cfg))
    checks.append(_check_tir(datos, cfg))
    checks.append(_check_van(datos, cfg))
    checks.append(_check_van_tasas(datos, cfg))
    checks.append(_check_prc(datos))
    checks.append(_check_bc(datos))
    checks.append(_check_capacidad(datos))
    checks.append(_check_produccion(datos))
    checks.append(_check_precios(datos))
    checks.append(_check_punto_equilibrio(datos))
    checks.append(_check_mix(datos))
    return checks


# ── checks individuales ───────────────────────────────────────────


def _check_muestra(d: DatosFinancieros, cfg: ConfigVerificacion) -> Check:
    if d.universo_N is None or d.muestra_n is None:
        return Check(nombre="Tamaño de muestra", estado="SIN_DATOS", detalle="Faltan N o n.")
    N, z, p, e = d.universo_N, d.confianza_z, d.proporcion_p, d.error_e
    n_calc = (N * z**2 * p * (1 - p)) / ((e**2) * (N - 1) + z**2 * p * (1 - p))
    ok = abs(n_calc - d.muestra_n) <= cfg.tolerancia_muestra
    return Check(
        nombre="Tamaño de muestra",
        estado="OK" if ok else "ERROR",
        detalle=(
            f"Con N={N:.0f}, Z={z}, p={p}, e={e:.0%}: n calculada = {n_calc:.1f}; "
            f"el documento declara n = {d.muestra_n:.0f}."
            + ("" if ok else " La muestra declarada NO sale de la fórmula declarada.")
        ),
        valores={"n_calculada": round(n_calc, 1), "n_declarada": d.muestra_n},
    )


def _check_tir(d: DatosFinancieros, cfg: ConfigVerificacion) -> Check:
    if d.inversion is None or not d.flujos:
        return Check(nombre="TIR", estado="SIN_DATOS", detalle="Faltan inversión o flujos.")
    tir = float(npf.irr([-d.inversion] + list(d.flujos)))
    if d.tir_declarada is None:
        return Check(
            nombre="TIR",
            estado="ADVERTENCIA",
            detalle=f"TIR recalculada = {tir:.1%}, pero el documento no declara TIR para comparar.",
            valores={"tir_recalculada": round(tir, 4)},
        )
    ok = abs(tir - d.tir_declarada) <= cfg.tolerancia_tir
    return Check(
        nombre="TIR",
        estado="OK" if ok else "ERROR",
        detalle=(
            f"TIR declarada = {d.tir_declarada:.1%}; recalculada con los flujos = {tir:.1%}."
            + ("" if ok else " NO CUADRAN: la TIR del documento no sale de sus propios flujos.")
        ),
        valores={"tir_declarada": d.tir_declarada, "tir_recalculada": round(tir, 4)},
    )


def _check_van(d: DatosFinancieros, cfg: ConfigVerificacion) -> Check:
    if d.inversion is None or not d.flujos or d.van_declarado is None:
        return Check(nombre="VAN", estado="SIN_DATOS", detalle="Faltan inversión, flujos o VAN declarado.")
    if d.tasa_descuento is None:
        # Sin tasa declarada: buscar a qué tasa saldría el VAN declarado.
        for tasa in [t / 1000 for t in range(10, 501)]:
            if abs(_van(d.inversion, d.flujos, tasa) - d.van_declarado) < abs(d.van_declarado) * 0.005:
                return Check(
                    nombre="VAN",
                    estado="ADVERTENCIA",
                    detalle=(
                        f"El documento NO declara la tasa de descuento (TMAR/WACC). "
                        f"El VAN declarado ({d.van_declarado:,.0f}) correspondería a una tasa "
                        f"de ≈{tasa:.1%}. Verificar si esa tasa está justificada en el texto."
                    ),
                    valores={"tasa_implicita": round(tasa, 3)},
                )
        return Check(
            nombre="VAN",
            estado="ERROR",
            detalle=(
                f"No hay tasa de descuento declarada y el VAN declarado "
                f"({d.van_declarado:,.0f}) no corresponde a NINGUNA tasa entre 1% y 50% "
                "con estos flujos: el VAN no sale de los flujos del propio documento."
            ),
        )
    van = _van(d.inversion, d.flujos, d.tasa_descuento)
    ok = abs(van - d.van_declarado) <= abs(d.van_declarado) * cfg.tolerancia_van_relativa
    return Check(
        nombre="VAN",
        estado="OK" if ok else "ERROR",
        detalle=(
            f"VAN declarado = {d.van_declarado:,.0f}; recalculado al {d.tasa_descuento:.1%} "
            f"= {van:,.0f}." + ("" if ok else " NO CUADRAN.")
        ),
        valores={"van_declarado": d.van_declarado, "van_recalculado": round(van)},
    )


def _check_van_tasas(d: DatosFinancieros, cfg: ConfigVerificacion) -> Check:
    if d.inversion is None or not d.flujos:
        return Check(nombre="VAN a varias tasas", estado="SIN_DATOS", detalle="Faltan inversión o flujos.")
    tabla = {f"{t:.0%}": round(_van(d.inversion, d.flujos, t)) for t in cfg.tasas_van}
    detalle = "VAN de referencia: " + "; ".join(f"al {k}: {v:,.0f}" for k, v in tabla.items())
    return Check(nombre="VAN a varias tasas", estado="OK", detalle=detalle, valores=tabla)


def _check_prc(d: DatosFinancieros) -> Check:
    if d.inversion is None or not d.flujos:
        return Check(nombre="Periodo de recuperación", estado="SIN_DATOS", detalle="Faltan inversión o flujos.")
    acumulado = 0.0
    prc = None
    for i, f in enumerate(d.flujos):
        if acumulado + f >= d.inversion:
            prc = i + (d.inversion - acumulado) / f
            break
        acumulado += f
    if prc is None:
        return Check(
            nombre="Periodo de recuperación",
            estado="ERROR",
            detalle="Los flujos no recuperan la inversión dentro del horizonte del proyecto.",
        )
    if d.prc_declarado is None:
        return Check(
            nombre="Periodo de recuperación",
            estado="ADVERTENCIA",
            detalle=f"PRC recalculado (simple) = {prc:.2f} años; el documento no declara PRC para comparar.",
            valores={"prc_recalculado": round(prc, 2)},
        )
    ok = abs(prc - d.prc_declarado) <= 0.5
    return Check(
        nombre="Periodo de recuperación",
        estado="OK" if ok else "ADVERTENCIA",
        detalle=(
            f"PRC declarado = {d.prc_declarado:.2f} años; recalculado (simple, sin descontar) "
            f"= {prc:.2f} años." + ("" if ok else " Difieren: verificar si el documento usa PRC descontado.")
        ),
        valores={"prc_declarado": d.prc_declarado, "prc_recalculado": round(prc, 2)},
    )


def _check_bc(d: DatosFinancieros) -> Check:
    if d.inversion is None or not d.flujos or d.tasa_descuento is None:
        return Check(
            nombre="Relación B/C",
            estado="SIN_DATOS",
            detalle="Faltan inversión, flujos o tasa de descuento.",
        )
    vp = sum(f / (1 + d.tasa_descuento) ** (i + 1) for i, f in enumerate(d.flujos))
    indice = vp / d.inversion
    if d.bc_declarado is None:
        return Check(
            nombre="Relación B/C",
            estado="ADVERTENCIA",
            detalle=f"Índice VP(flujos)/inversión = {indice:.2f}; no hay B/C declarado para comparar.",
            valores={"indice_recalculado": round(indice, 2)},
        )
    ok = abs(indice - d.bc_declarado) <= 0.15
    return Check(
        nombre="Relación B/C",
        estado="OK" if ok else "ADVERTENCIA",
        detalle=(
            f"B/C declarado = {d.bc_declarado:.2f}; índice recalculado VP(flujos)/inversión = {indice:.2f}. "
            + ("" if ok else "Difieren: verificar cómo define B/C el documento (ingresos/egresos vs flujos/inversión).")
        ),
        valores={"bc_declarado": d.bc_declarado, "indice_recalculado": round(indice, 2)},
    )


def _check_capacidad(d: DatosFinancieros) -> Check:
    if d.capacidad_mensual is None or d.ventas_mensuales_ano1 is None:
        return Check(nombre="Capacidad vs ventas", estado="SIN_DATOS", detalle="Faltan capacidad o ventas mensuales.")
    crec = d.crecimiento_anual or 0.0
    anios = max(len(d.flujos), 5) if d.flujos else 5
    cap_anual = d.capacidad_mensual * 12
    lineas, excedidos = [], []
    for a in range(1, anios + 1):
        venta = d.ventas_mensuales_ano1 * 12 * (1 + crec) ** (a - 1)
        if venta > cap_anual:
            excedidos.append(a)
        lineas.append(f"año {a}: vende {venta:,.0f} vs capacidad {cap_anual:,.0f}")
    if excedidos:
        return Check(
            nombre="Capacidad vs ventas",
            estado="ERROR",
            detalle=(
                f"El proyecto VENDE MÁS DE LO QUE PUEDE PRODUCIR desde el año {excedidos[0]} "
                f"(crecimiento {crec:.0%} anual). " + " | ".join(lineas)
            ),
            valores={"anios_excedidos": excedidos},
        )
    return Check(
        nombre="Capacidad vs ventas",
        estado="OK",
        detalle="Las ventas proyectadas caben en la capacidad instalada todos los años. " + " | ".join(lineas),
    )


def _check_produccion(d: DatosFinancieros) -> Check:
    valores = {
        "producción anual": d.produccion_anual,
        "ventas anuales": d.ventas_anuales,
        "capacidad anual": d.capacidad_anual,
    }
    presentes = {k: v for k, v in valores.items() if v is not None}
    if len(presentes) < 2:
        return Check(
            nombre="Producción = ventas = capacidad",
            estado="SIN_DATOS",
            detalle="Se necesitan al menos dos de: producción, ventas y capacidad anuales.",
        )
    lista = list(presentes.values())
    maximo, minimo = max(lista), min(lista)
    coherente = (maximo - minimo) <= 0.02 * maximo
    detalle = "; ".join(f"{k} = {v:,.0f}" for k, v in presentes.items())
    return Check(
        nombre="Producción = ventas = capacidad",
        estado="OK" if coherente else "ERROR",
        detalle=detalle
        + ("" if coherente else ". Estas cifras deberían ser coherentes entre sí y difieren en más del 2%."),
        valores={k: v for k, v in presentes.items()},
    )


def _check_precios(d: DatosFinancieros) -> Check:
    if len(d.precios) < 2:
        return Check(nombre="Consistencia de precios", estado="SIN_DATOS", detalle="Menos de dos precios registrados.")
    valores = list(d.precios.values())
    consistentes = max(valores) - min(valores) <= 0.01 * max(valores)
    detalle = "; ".join(f"{k}: {v:,.2f}" for k, v in d.precios.items())
    return Check(
        nombre="Consistencia de precios",
        estado="OK" if consistentes else "ERROR",
        detalle=detalle
        + ("" if consistentes else ". PRECIOS INCONSISTENTES entre secciones del mismo documento."),
        valores=dict(d.precios),
    )


def _check_punto_equilibrio(d: DatosFinancieros) -> Check:
    if d.costos_fijos is None or d.precio_unitario is None or d.costo_variable_unitario is None:
        return Check(
            nombre="Punto de equilibrio",
            estado="SIN_DATOS",
            detalle="Faltan costos fijos, precio unitario o costo variable unitario.",
        )
    margen = d.precio_unitario - d.costo_variable_unitario
    if margen <= 0:
        return Check(
            nombre="Punto de equilibrio",
            estado="ERROR",
            detalle=(
                f"El precio ({d.precio_unitario:,.2f}) no cubre el costo variable unitario "
                f"({d.costo_variable_unitario:,.2f}): no existe punto de equilibrio."
            ),
        )
    pe = d.costos_fijos / margen
    if d.punto_equilibrio_declarado is None:
        return Check(
            nombre="Punto de equilibrio",
            estado="ADVERTENCIA",
            detalle=f"PE recalculado = {pe:,.1f} unidades; no hay PE declarado para comparar.",
            valores={"pe_recalculado": round(pe, 1)},
        )
    ok = abs(pe - d.punto_equilibrio_declarado) <= 0.02 * pe
    return Check(
        nombre="Punto de equilibrio",
        estado="OK" if ok else "ERROR",
        detalle=(
            f"PE declarado = {d.punto_equilibrio_declarado:,.1f}; recalculado = {pe:,.1f} unidades."
            + ("" if ok else " NO CUADRAN.")
        ),
        valores={"pe_declarado": d.punto_equilibrio_declarado, "pe_recalculado": round(pe, 1)},
    )


def _check_mix(d: DatosFinancieros) -> Check:
    if not d.mix_produccion or not d.mix_mercado:
        return Check(nombre="Mix producción vs mercado", estado="SIN_DATOS", detalle="Faltan mix de producción o de mercado.")
    lineas, desvios = [], []
    for linea in set(d.mix_produccion) | set(d.mix_mercado):
        prod = d.mix_produccion.get(linea)
        merc = d.mix_mercado.get(linea)
        if prod is None or merc is None:
            lineas.append(f"{linea}: solo aparece en {'producción' if prod is not None else 'mercado'}")
            desvios.append(linea)
            continue
        lineas.append(f"{linea}: produce {prod:.0%} vs mercado pide {merc:.0%}")
        if abs(prod - merc) > 0.15:
            desvios.append(linea)
    if desvios:
        return Check(
            nombre="Mix producción vs mercado",
            estado="ERROR",
            detalle=(
                "El mix de producción NO coincide con el mix que pide el mercado según la encuesta: "
                + "; ".join(lineas)
            ),
            valores={"desvios": desvios},
        )
    return Check(nombre="Mix producción vs mercado", estado="OK", detalle="; ".join(lineas))


# ── salida ────────────────────────────────────────────────────────


def checks_a_hallazgos(checks: list[Check]) -> list[Hallazgo]:
    hallazgos = []
    for c in checks:
        if c.estado not in ("ERROR", "ADVERTENCIA"):
            continue
        hallazgos.append(
            Hallazgo(
                origen="verificador",
                seccion="estudio financiero",
                categoria="numerico",
                severidad="critica" if c.estado == "ERROR" else "media",
                cita=json.dumps(c.valores, ensure_ascii=False) if c.valores else "",
                problema=f"[{c.nombre}] {c.detalle}",
                recomendacion="Corregir las cifras en el documento y rehacer las tablas dependientes.",
            )
        )
    return hallazgos


def formatear_para_prompt(checks: list[Check]) -> str:
    """Texto que se inyecta en el prompt financiero (P6)."""
    lineas = ["RESULTADOS VERIFICADOS EN PYTHON (no recalcules nada, interpreta):"]
    for c in checks:
        if c.estado == "SIN_DATOS":
            continue
        lineas.append(f"- [{c.estado}] {c.nombre}: {c.detalle}")
    return "\n".join(lineas)


def guardar_checks(checks: list[Check], ruta: Path) -> None:
    ruta.write_text(
        json.dumps([c.model_dump() for c in checks], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def cargar_checks(ruta: Path) -> list[Check]:
    if not ruta.exists():
        return []
    return [Check.model_validate(c) for c in json.loads(ruta.read_text(encoding="utf-8"))]
