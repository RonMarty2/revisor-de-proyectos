"""Orquestación del pipeline completo. Cada paso es una función independiente
que recibe un callback de progreso (lo usan por igual la web y la CLI)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Callable

from jinja2 import Environment, FileSystemLoader

from revisor import ficha as mod_ficha
from revisor import informe as mod_informe
from revisor.calculo.modelos import DatosFinancieros
from revisor.calculo.verificador import (
    cargar_checks,
    checks_a_hallazgos,
    formatear_para_prompt,
    guardar_checks,
    verificar,
)
from revisor.config import Config
from revisor.deterministico.citas import cotejar_citas
from revisor.deterministico.residuos import cazar_residuos
from revisor.hallazgos import Hallazgo
from revisor.ingesta.pdf import extraer_texto
from revisor.ingesta.seccionador import escribir_secciones, seccionar
from revisor.pasadas.motor import (
    PASADAS,
    MotorPasadas,
    RUTA_PROMPTS,
    SalidaPasada,
    _normalizar_severidad,
    extraer_lineas_candidatas,
)
from revisor.proyecto import Proyecto

Progreso = Callable[[str], None]


# ── 1. ingesta ────────────────────────────────────────────────────


def paso_ingesta(proyecto: Proyecto, config: Config, progreso: Progreso = print) -> int:
    progreso("Extrayendo texto del PDF…")
    texto = extraer_texto(proyecto.ruta_pdf)
    proyecto.ruta_texto.write_text(texto, encoding="utf-8")
    secciones = seccionar(texto, config.seccionador.cortes)
    escribir_secciones(secciones, proyecto.ruta_secciones)
    proyecto.marcar_paso("ingesta", secciones=len(secciones), caracteres=len(texto))
    progreso(f"Listo: {len(secciones)} secciones detectadas.")
    return len(secciones)


# ── 2. análisis determinista ──────────────────────────────────────


def paso_analisis(proyecto: Proyecto, config: Config, progreso: Progreso = print) -> int:
    progreso("Cazando residuos de IA/Word/LaTeX y rubros ajenos…")
    secciones = [(n, r.read_text(encoding="utf-8")) for n, r in proyecto.secciones()]
    residuos: list[Hallazgo] = []
    for nombre, texto in secciones:
        residuos.extend(cazar_residuos(nombre, texto, config.residuos.rubros_ajenos))
    proyecto.hallazgos.reemplazar_origen("residuos", residuos)
    progreso(f"Residuos detectados: {len(residuos)}.")

    progreso("Cotejando citas contra la bibliografía…")
    hallazgos_citas, resumen = cotejar_citas(secciones)
    proyecto.hallazgos.reemplazar_origen("citas", hallazgos_citas)
    progreso(
        f"Citas encontradas: {len(resumen['citas'])}; sin respaldo en bibliografía: {len(resumen['faltantes'])}."
    )
    proyecto.marcar_paso("analisis", residuos=len(residuos), citas_sin_respaldo=len(resumen["faltantes"]))
    return len(residuos) + len(hallazgos_citas)


# ── 3. extracción asistida de datos (P0) ──────────────────────────


def paso_extraer_datos(proyecto: Proyecto, config: Config, progreso: Progreso = print) -> DatosFinancieros:
    progreso("Filtrando líneas con números relevantes (Python)…")
    candidatas = extraer_lineas_candidatas(proyecto.texto_completo())
    if not candidatas:
        progreso("No se encontraron líneas con números relevantes.")
        return DatosFinancieros()

    progreso("Pidiendo al modelo que proponga los datos numéricos (tú los validarás)…")
    motor = MotorPasadas(config, proyecto, progreso)
    jinja = Environment(loader=FileSystemLoader(RUTA_PROMPTS))
    prompt = jinja.get_template("p0_datos.md").render(seccion_texto=candidatas)
    crudo = motor.chat_json_libre(prompt)

    # descartar los ceros de relleno del ejemplo y campos vacíos
    limpio = {}
    for clave, valor in crudo.items():
        if valor in (0, 0.0, "", [], {}):
            continue
        if isinstance(valor, list) and all(v in (0, 0.0) for v in valor):
            continue
        if isinstance(valor, dict):
            valor = {k: v for k, v in valor.items() if v not in (0, 0.0, "")}
            if not valor:
                continue
        limpio[clave] = valor

    datos_previos = DatosFinancieros.cargar(proyecto.ruta_datos)
    datos = DatosFinancieros.model_validate({**datos_previos.model_dump(exclude_none=True), **limpio})
    datos.guardar(proyecto.ruta_datos)
    proyecto.marcar_paso("datos", campos=len(limpio))
    progreso(
        f"Propuesta guardada en datos.yaml con {len(limpio)} campos. "
        "REVISA Y CORRIGE los valores antes de verificar (pestaña Datos)."
    )
    return datos


# ── 4. verificación numérica ──────────────────────────────────────


def paso_verificar(proyecto: Proyecto, config: Config, progreso: Progreso = print) -> int:
    datos = DatosFinancieros.cargar(proyecto.ruta_datos)
    progreso("Ejecutando verificación numérica (Python, determinista)…")
    checks = verificar(datos, config.verificacion)
    guardar_checks(checks, proyecto.ruta_verificacion)
    proyecto.hallazgos.reemplazar_origen("verificador", checks_a_hallazgos(checks))
    errores = sum(1 for c in checks if c.estado == "ERROR")
    con_datos = sum(1 for c in checks if c.estado != "SIN_DATOS")
    proyecto.marcar_paso("verificacion", checks=con_datos, errores=errores)
    progreso(f"Verificación lista: {con_datos} chequeos con datos, {errores} con ERROR.")
    return errores


# ── 5. auditoría con el modelo (P1-P6) ────────────────────────────


def paso_auditar(
    proyecto: Proyecto,
    config: Config,
    pasadas: list[str] | None = None,
    progreso: Progreso = print,
) -> None:
    motor = MotorPasadas(config, proyecto, progreso)
    ok, detalle = motor.cliente.disponible()
    if not ok:
        raise RuntimeError(detalle)
    progreso(f"Modelo en LM Studio: {detalle}")

    seleccion = [p for p in (pasadas or []) if p] or ["P1", "P2", "P3", "P4", "P5", "P6"]
    contexto_extra: dict = {}
    if "P6" in seleccion:
        checks = cargar_checks(proyecto.ruta_verificacion)
        contexto_extra = {
            "verificacion": formatear_para_prompt(checks)
            if checks
            else "No hay verificación numérica disponible (el docente no validó datos.yaml).",
            "aportes_patronales": ", ".join(
                f"{k} {v:.2%}" for k, v in config.referencia.aportes_patronales.items()
            ),
        }
    for pasada_id in seleccion:
        if pasada_id == "P7":
            continue  # la coherencia tiene su propio paso (necesita la ficha)
        if pasada_id not in PASADAS:
            raise RuntimeError(f"Pasada desconocida: '{pasada_id}' (valores válidos: {', '.join(PASADAS)})")
        progreso(f"── Pasada {pasada_id}: {PASADAS[pasada_id].titulo} ──")
        motor.ejecutar_pasada(pasada_id, contexto_extra if pasada_id == "P6" else None)
    proyecto.marcar_paso("auditoria", pasadas=seleccion)

    # recompilar la ficha con lo nuevo (sin pisar una ficha editada a mano:
    # solo se agregan líneas que no estén)
    lineas = mod_ficha.cargar_ficha(proyecto)
    existentes = {l["texto"] for l in lineas}
    nuevas = [l for l in mod_ficha.compilar_ficha(proyecto) if l["texto"] not in existentes]
    mod_ficha.guardar_ficha(proyecto, lineas + nuevas)
    proyecto.marcar_paso("ficha", lineas=len(lineas) + len(nuevas))
    progreso(f"Ficha de hechos: {len(lineas) + len(nuevas)} líneas (revísala antes de la coherencia).")


# ── 6. coherencia cruzada (P7 sobre la ficha) ─────────────────────


def paso_coherencia(proyecto: Proyecto, config: Config, progreso: Progreso = print) -> int:
    lineas = mod_ficha.cargar_ficha(proyecto)
    if not lineas:
        raise RuntimeError("La ficha de hechos está vacía: corre primero la auditoría (P1-P6).")
    motor = MotorPasadas(config, proyecto, progreso)
    jinja = Environment(loader=FileSystemLoader(RUTA_PROMPTS))
    prompt = jinja.get_template("p7_coherencia.md").render(
        seccion_texto=mod_ficha.ficha_como_texto(lineas)
    )
    progreso(f"Buscando contradicciones entre {len(lineas)} hechos de la ficha…")
    crudo = motor.chat_json_libre(prompt)
    salida = SalidaPasada.model_validate(crudo)
    hallazgos = [
        Hallazgo(
            origen="P7",
            seccion="coherencia entre capítulos",
            categoria="coherencia",
            severidad=_normalizar_severidad(h.severidad),
            cita=h.cita,
            problema=h.problema,
            recomendacion=h.recomendacion,
            pregunta_tribunal=h.pregunta_tribunal,
        )
        for h in salida.hallazgos
    ]
    proyecto.hallazgos.reemplazar_origen("P7", hallazgos)
    proyecto.marcar_paso("coherencia", contradicciones=len(hallazgos))
    progreso(f"Contradicciones propuestas: {len(hallazgos)} (revísalas en Hallazgos).")
    return len(hallazgos)


# ── 7. informe final (P8) ─────────────────────────────────────────


def paso_informe(
    proyecto: Proyecto,
    config: Config,
    estudiante: str = "",
    progreso: Progreso = print,
) -> Path:
    aceptados = proyecto.hallazgos.aceptados()
    if not aceptados:
        raise RuntimeError(
            "No hay hallazgos aceptados: revisa la pestaña Hallazgos y acepta los que correspondan."
        )
    checks = cargar_checks(proyecto.ruta_verificacion)
    cabecera = mod_informe.encabezado(proyecto.nombre, estudiante)
    anexo = mod_informe.anexo_markdown(aceptados, checks)

    motor = MotorPasadas(config, proyecto, progreso)
    ok, _ = motor.cliente.disponible()
    if ok:
        progreso(f"Redactando el informe en tu tono con {len(aceptados)} hallazgos aceptados…")
        jinja = Environment(loader=FileSystemLoader(RUTA_PROMPTS))
        prompt = jinja.get_template("p8_informe.md").render(
            estudiante=estudiante or "el estudiante",
            hallazgos_texto=mod_informe.hallazgos_a_texto(aceptados),
        )
        cuerpo = motor.chat_libre(prompt, temperatura=0.4)
    else:
        progreso("LM Studio no está disponible: se genera el informe estructurado sin prosa.")
        cuerpo = mod_informe.informe_sin_modelo(aceptados)

    proyecto.ruta_informe.write_text(cabecera + cuerpo + anexo, encoding="utf-8")
    proyecto.guardar_meta(estudiante=estudiante)
    proyecto.marcar_paso("informe", hallazgos=len(aceptados))
    progreso(f"Informe guardado en {proyecto.ruta_informe.name}.")
    return proyecto.ruta_informe


# ── exportación de dataset (para el destilado futuro) ─────────────


def exportar_dataset(proyectos: list[Proyecto], destino: Path, progreso: Progreso = print) -> int:
    """Pares (prompt de pasada → salida aceptada) en JSONL para QLoRA futuro."""
    pares = 0
    with destino.open("w", encoding="utf-8") as f:
        for proyecto in proyectos:
            aceptados_por_origen: dict[str, list] = {}
            for h in proyecto.hallazgos.aceptados():
                aceptados_por_origen.setdefault(h.origen, []).append(h)
            for ruta in sorted(proyecto.ruta_pasadas.glob("P*__*.json")):
                datos = json.loads(ruta.read_text(encoding="utf-8"))
                pasada = ruta.name.split("__")[0]
                aceptados = aceptados_por_origen.get(pasada, [])
                if not aceptados:
                    continue
                f.write(
                    json.dumps(
                        {
                            "proyecto": proyecto.slug,
                            "pasada": pasada,
                            "seccion": datos.get("seccion", ""),
                            "salida_aceptada": [h.model_dump() for h in aceptados],
                        },
                        ensure_ascii=False,
                    )
                    + "\n"
                )
                pares += 1
    progreso(f"Dataset exportado: {pares} pares en {destino}.")
    return pares
