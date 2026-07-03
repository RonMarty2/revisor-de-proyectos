"""Interfaz web local del Revisor de Proyectos (FastAPI + Jinja2, sin frontend externo)."""

from __future__ import annotations

import re
import tempfile
from pathlib import Path

import markdown as md
from fastapi import FastAPI, Form, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from revisor import pipeline
from revisor import ficha as mod_ficha
from revisor.calculo.modelos import DatosFinancieros
from revisor.calculo.verificador import cargar_checks
from revisor.config import cargar_config, guardar_config_local
from revisor.llm.cliente import ClienteLMStudio
from revisor.pasadas.motor import PASADAS
from revisor.proyecto import Proyecto
from revisor.web.trabajos import GESTOR

BASE = Path(__file__).parent
app = FastAPI(title="Revisor de Proyectos")
app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")
plantillas = Jinja2Templates(directory=BASE / "templates")

PASOS_VISTA = [
    ("ingesta", "1. Ingesta del PDF", "Extraer el texto y partirlo en secciones"),
    ("analisis", "2. Análisis determinista", "Residuos de IA/Word y citas vs bibliografía (Python)"),
    ("datos", "3. Extracción de datos", "El modelo propone los números; tú los validas"),
    ("verificacion", "4. Verificación numérica", "VAN, TIR, muestra, capacidad (Python)"),
    ("auditoria", "5. Auditoría por secciones", "Pasadas P1-P6 con el modelo local"),
    ("coherencia", "6. Coherencia cruzada", "P7: contradicciones sobre la ficha de hechos"),
    ("informe", "7. Informe final", "P8: redacción en tu tono con hallazgos aceptados"),
]


def _ctx(request: Request, **extra) -> dict:
    return {"request": request, **extra}


def _render(nombre: str, contexto: dict):
    peticion = contexto.pop("request")
    return plantillas.TemplateResponse(request=peticion, name=nombre, context=contexto)


def _abrir(slug: str) -> Proyecto:
    return Proyecto.abrir(slug, cargar_config().ruta_proyectos)


# ── portada ───────────────────────────────────────────────────────


@app.get("/", response_class=HTMLResponse)
def portada(request: Request):
    config = cargar_config()
    proyectos = Proyecto.listar(config.ruta_proyectos)
    ok, detalle = ClienteLMStudio(config.motor).disponible()
    return _render(
        "index.html",
        _ctx(request, proyectos=proyectos, motor_ok=ok, motor_detalle=detalle),
    )


@app.post("/proyectos")
async def crear_proyecto(archivo: UploadFile, nombre: str = Form(...)):
    config = cargar_config()
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
        tmp.write(await archivo.read())
        ruta_tmp = Path(tmp.name)
    proyecto = Proyecto.crear(ruta_tmp, nombre, config.ruta_proyectos)
    ruta_tmp.unlink(missing_ok=True)

    def _trabajo(progreso):
        pipeline.paso_ingesta(proyecto, config, progreso)
        pipeline.paso_analisis(proyecto, config, progreso)

    GESTOR.lanzar(proyecto.slug, "Ingesta y análisis determinista", _trabajo)
    return RedirectResponse(f"/p/{proyecto.slug}", status_code=303)


@app.post("/p/{slug}/eliminar")
def eliminar_proyecto(slug: str):
    if GESTOR.activo(slug):
        return RedirectResponse(f"/p/{slug}?error=Espera+a+que+termine+el+paso+actual", status_code=303)
    _abrir(slug).eliminar()
    return RedirectResponse("/", status_code=303)


# ── panel del proyecto ────────────────────────────────────────────


@app.get("/p/{slug}", response_class=HTMLResponse)
def panel(request: Request, slug: str, error: str = ""):
    proyecto = _abrir(slug)
    hallazgos = proyecto.hallazgos.listar()
    return _render(
        "proyecto.html",
        _ctx(
            request,
            p=proyecto,
            pasos_vista=PASOS_VISTA,
            pasos_hechos=proyecto.estado.get("pasos", {}),
            trabajo=GESTOR.ultimo(slug),
            pasadas=PASADAS,
            total_hallazgos=len(hallazgos),
            pendientes=sum(1 for h in hallazgos if h.estado == "pendiente"),
            error=error,
        ),
    )


@app.get("/p/{slug}/progreso")
def progreso(slug: str, desde: int = 0):
    trabajo = GESTOR.ultimo(slug)
    if not trabajo:
        return JSONResponse({"activo": False, "lineas": [], "estado": "ninguno"})
    return JSONResponse(
        {
            "activo": trabajo.estado == "corriendo",
            "paso": trabajo.paso,
            "estado": trabajo.estado,
            "lineas": trabajo.lineas[desde:],
            "total": len(trabajo.lineas),
        }
    )


def _lanzar_paso(slug: str, nombre: str, funcion) -> RedirectResponse:
    try:
        GESTOR.lanzar(slug, nombre, funcion)
    except RuntimeError as e:
        return RedirectResponse(f"/p/{slug}?error={e}", status_code=303)
    return RedirectResponse(f"/p/{slug}", status_code=303)


@app.post("/p/{slug}/paso/ingesta")
def correr_ingesta(slug: str):
    proyecto, config = _abrir(slug), cargar_config()

    def _t(progreso):
        pipeline.paso_ingesta(proyecto, config, progreso)
        pipeline.paso_analisis(proyecto, config, progreso)

    return _lanzar_paso(slug, "Ingesta y análisis determinista", _t)


@app.post("/p/{slug}/paso/analisis")
def correr_analisis(slug: str):
    proyecto, config = _abrir(slug), cargar_config()
    return _lanzar_paso(slug, "Análisis determinista", lambda pr: pipeline.paso_analisis(proyecto, config, pr))


@app.post("/p/{slug}/paso/datos")
def correr_datos(slug: str):
    proyecto, config = _abrir(slug), cargar_config()
    return _lanzar_paso(slug, "Extracción asistida de datos", lambda pr: pipeline.paso_extraer_datos(proyecto, config, pr))


@app.post("/p/{slug}/paso/verificacion")
def correr_verificacion(slug: str):
    proyecto, config = _abrir(slug), cargar_config()
    return _lanzar_paso(slug, "Verificación numérica", lambda pr: pipeline.paso_verificar(proyecto, config, pr))


@app.post("/p/{slug}/paso/auditoria")
def correr_auditoria(slug: str, pasadas: list[str] = Form(None)):
    proyecto, config = _abrir(slug), cargar_config()
    # La opción "todas" del desplegable manda value="": filtrarla para que
    # caiga al valor por defecto (las 6 pasadas) en vez de intentar correr
    # una pasada de id "".
    seleccion = [p for p in (pasadas or []) if p] or None
    return _lanzar_paso(
        slug, "Auditoría con el modelo", lambda pr: pipeline.paso_auditar(proyecto, config, seleccion, pr)
    )


@app.post("/p/{slug}/paso/coherencia")
def correr_coherencia(slug: str):
    proyecto, config = _abrir(slug), cargar_config()
    return _lanzar_paso(slug, "Coherencia cruzada (P7)", lambda pr: pipeline.paso_coherencia(proyecto, config, pr))


@app.post("/p/{slug}/paso/informe")
def correr_informe(slug: str, estudiante: str = Form("")):
    proyecto, config = _abrir(slug), cargar_config()
    return _lanzar_paso(
        slug, "Informe final (P8)", lambda pr: pipeline.paso_informe(proyecto, config, estudiante, pr)
    )


# ── datos numéricos ───────────────────────────────────────────────


def _parsear_dict_lineas(texto: str, numerico: bool = True) -> dict:
    resultado = {}
    for linea in texto.splitlines():
        if ":" not in linea:
            continue
        clave, _, valor = linea.partition(":")
        clave, valor = clave.strip(), valor.strip().replace(",", ".")
        if not clave or not valor:
            continue
        if numerico:
            try:
                resultado[clave] = float(valor)
            except ValueError:
                continue
        else:
            resultado[clave] = valor
    return resultado


@app.get("/p/{slug}/datos", response_class=HTMLResponse)
def ver_datos(request: Request, slug: str, guardado: str = ""):
    proyecto = _abrir(slug)
    datos = DatosFinancieros.cargar(proyecto.ruta_datos)
    checks = cargar_checks(proyecto.ruta_verificacion)
    return _render(
        "datos.html",
        _ctx(request, p=proyecto, d=datos, checks=checks, guardado=guardado,
             trabajo=GESTOR.ultimo(slug)),
    )


@app.post("/p/{slug}/datos")
async def guardar_datos(request: Request, slug: str):
    proyecto = _abrir(slug)
    form = dict(await request.form())
    previos = DatosFinancieros.cargar(proyecto.ruta_datos)

    valores: dict = {"fuentes": previos.fuentes}
    escalares = [
        "universo_N", "muestra_n", "confianza_z", "proporcion_p", "error_e",
        "inversion", "tasa_descuento", "van_declarado", "tir_declarada",
        "prc_declarado", "bc_declarado", "capacidad_mensual", "ventas_mensuales_ano1",
        "crecimiento_anual", "produccion_anual", "ventas_anuales", "capacidad_anual",
        "costos_fijos", "precio_unitario", "costo_variable_unitario",
        "punto_equilibrio_declarado",
    ]
    for campo in escalares:
        crudo = str(form.get(campo, "")).strip().replace(",", ".")
        if crudo:
            try:
                valores[campo] = float(crudo)
            except ValueError:
                pass
    flujos_crudo = str(form.get("flujos", "")).strip()
    if flujos_crudo:
        try:
            valores["flujos"] = [
                float(x.strip().replace(",", ".")) for x in re.split(r"[;\n]", flujos_crudo) if x.strip()
            ]
        except ValueError:
            pass
    valores["precios"] = _parsear_dict_lineas(str(form.get("precios", "")))
    valores["mix_produccion"] = _parsear_dict_lineas(str(form.get("mix_produccion", "")))
    valores["mix_mercado"] = _parsear_dict_lineas(str(form.get("mix_mercado", "")))

    DatosFinancieros.model_validate(valores).guardar(proyecto.ruta_datos)
    return RedirectResponse(f"/p/{slug}/datos?guardado=1", status_code=303)


# ── hallazgos ─────────────────────────────────────────────────────


@app.get("/p/{slug}/hallazgos", response_class=HTMLResponse)
def ver_hallazgos(request: Request, slug: str, estado: str = "", origen: str = "", severidad: str = ""):
    proyecto = _abrir(slug)
    todos = proyecto.hallazgos.listar()
    filtrados = [
        h for h in todos
        if (not estado or h.estado == estado)
        and (not origen or h.origen == origen)
        and (not severidad or h.severidad == severidad)
    ]
    orden = {"critica": 0, "alta": 1, "media": 2, "baja": 3}
    filtrados.sort(key=lambda h: (orden.get(h.severidad, 9), h.seccion))
    origenes = sorted({h.origen for h in todos})
    return _render(
        "hallazgos.html",
        _ctx(request, p=proyecto, hallazgos=filtrados, total=len(todos), origenes=origenes,
             f_estado=estado, f_origen=origen, f_severidad=severidad),
    )


@app.post("/p/{slug}/hallazgos/{hid}/estado")
def cambiar_estado(request: Request, slug: str, hid: str, estado: str = Form(...)):
    _abrir(slug).hallazgos.actualizar_estado(hid, estado)  # type: ignore[arg-type]
    volver = request.headers.get("referer") or f"/p/{slug}/hallazgos"
    return RedirectResponse(volver, status_code=303)


@app.post("/p/{slug}/hallazgos/estado-masivo")
def estado_masivo(slug: str, estado: str = Form(...), origen: str = Form("")):
    proyecto = _abrir(slug)
    for h in proyecto.hallazgos.listar():
        if h.estado == "pendiente" and (not origen or h.origen == origen):
            proyecto.hallazgos.actualizar_estado(h.id, estado)  # type: ignore[arg-type]
    return RedirectResponse(f"/p/{slug}/hallazgos", status_code=303)


@app.post("/p/{slug}/hallazgos/{hid}/editar")
def editar_hallazgo(slug: str, hid: str, problema: str = Form(...), recomendacion: str = Form("")):
    _abrir(slug).hallazgos.editar(hid, problema, recomendacion)
    return RedirectResponse(f"/p/{slug}/hallazgos", status_code=303)


# ── ficha de hechos ───────────────────────────────────────────────


@app.get("/p/{slug}/ficha", response_class=HTMLResponse)
def ver_ficha(request: Request, slug: str, guardado: str = ""):
    proyecto = _abrir(slug)
    lineas = mod_ficha.cargar_ficha(proyecto)
    texto = "\n".join(l["texto"] for l in lineas)
    return _render(
        "ficha.html", _ctx(request, p=proyecto, texto=texto, n=len(lineas), guardado=guardado)
    )


@app.post("/p/{slug}/ficha")
def guardar_ficha(slug: str, texto: str = Form("")):
    proyecto = _abrir(slug)
    previas = {l["texto"]: l for l in mod_ficha.cargar_ficha(proyecto)}
    lineas = []
    for cruda in texto.splitlines():
        limpia = cruda.strip().lstrip("-• ").strip()
        if not limpia:
            continue
        lineas.append(previas.get(limpia, {"texto": limpia, "origen": "docente", "seccion": ""}))
    mod_ficha.guardar_ficha(proyecto, lineas)
    return RedirectResponse(f"/p/{slug}/ficha?guardado=1", status_code=303)


# ── informe ───────────────────────────────────────────────────────


@app.get("/p/{slug}/informe", response_class=HTMLResponse)
def ver_informe(request: Request, slug: str):
    proyecto = _abrir(slug)
    contenido = ""
    if proyecto.ruta_informe.exists():
        crudo = proyecto.ruta_informe.read_text(encoding="utf-8")
        contenido = md.markdown(crudo, extensions=["tables"])
    aceptados = len(proyecto.hallazgos.aceptados())
    return _render(
        "informe.html",
        _ctx(request, p=proyecto, contenido=contenido, aceptados=aceptados,
             estudiante=proyecto.estado.get("estudiante", ""), trabajo=GESTOR.ultimo(slug)),
    )


@app.get("/p/{slug}/informe/descargar")
def descargar_informe(slug: str):
    proyecto = _abrir(slug)
    return FileResponse(
        proyecto.ruta_informe, filename=f"informe_{slug}.md", media_type="text/markdown"
    )


# ── secciones (lectura) ───────────────────────────────────────────


@app.get("/p/{slug}/secciones", response_class=HTMLResponse)
def ver_secciones(request: Request, slug: str, ver: str = ""):
    proyecto = _abrir(slug)
    secciones = proyecto.secciones()
    contenido = ""
    if ver:
        for nombre, ruta in secciones:
            if ruta.stem == ver:
                contenido = ruta.read_text(encoding="utf-8")
                break
    return _render(
        "secciones.html", _ctx(request, p=proyecto, secciones=secciones, ver=ver, contenido=contenido)
    )


# ── ajustes ───────────────────────────────────────────────────────


@app.get("/ajustes", response_class=HTMLResponse)
def ver_ajustes(request: Request, guardado: str = ""):
    config = cargar_config()
    ok, detalle = ClienteLMStudio(config.motor).disponible()
    return _render(
        "ajustes.html",
        _ctx(request, c=config, motor_ok=ok, motor_detalle=detalle, guardado=guardado,
             rubros="\n".join(config.residuos.rubros_ajenos)),
    )


@app.post("/ajustes")
def guardar_ajustes(
    base_url: str = Form(...),
    modelo: str = Form(""),
    temperatura: float = Form(0.2),
    contexto_seccion: int = Form(9000),
    max_tokens_respuesta: int = Form(3000),
    timeout_segundos: int = Form(600),
    rubros: str = Form(""),
):
    guardar_config_local(
        {
            "motor": {
                "base_url": base_url.strip(),
                "modelo": modelo.strip(),
                "temperatura": temperatura,
                "contexto_seccion": contexto_seccion,
                "max_tokens_respuesta": max_tokens_respuesta,
                "timeout_segundos": timeout_segundos,
            },
            "residuos": {
                "rubros_ajenos": [r.strip() for r in rubros.splitlines() if r.strip()],
            },
        }
    )
    return RedirectResponse("/ajustes?guardado=1", status_code=303)
