"""Corrida end-to-end con el modelo simulado (sin LM Studio): PDF → informe.md."""

import pytest

from revisor import pipeline
from revisor.calculo.modelos import DatosFinancieros
from revisor.config import Config
from revisor.llm import cliente as mod_cliente
from revisor.proyecto import Proyecto

CONTENIDO_PDF = """UNIVERSIDAD PRIVADA
PROYECTO DE GRADO: PLANTA DE OXIGENO

INTRODUCCIÓN
Este proyecto propone una planta de oxígeno en Cochabamba.

CAPÍTULO I: MARCO REFERENCIAL
El objetivo general es determinar la factibilidad de la planta.
El universo es de 144 empresas según el registro de FUNDEMPRESA.
La muestra calculada fue de 105 encuestas con 95% de confianza y 5% de error.
Según (Baca Urbina, 2013) la evaluación requiere rigor.
Si vas a montar tu planta, puedes elegir la capacidad de tu proyecto.

CAPÍTULO II: ESTUDIO FINANCIERO
La inversión total asciende a 3494726 bolivianos.
El VAN es de 2521021 y la TIR del 80%.
El precio por cilindro es de 350 bolivianos.
La capacidad es de 1487 cilindros por mes y se venderán 1508 al mes.

CONCLUSIONES
El proyecto es viable con helados de gran calidad.

REFERENCIAS BIBLIOGRÁFICAS
Baca Urbina, G. (2013). Evaluación de proyectos. McGraw-Hill.
"""


class ClienteSimulado:
    def __init__(self, cfg):
        self.cfg = cfg

    def disponible(self):
        return True, "modelo-simulado"

    def chat(self, system, user, temperatura=None):
        return "## Observaciones de forma\nRevisa las tildes.\n## Observaciones de fondo\nLa TIR no cuadra."

    def chat_json(self, system, user):
        return {
            "hallazgos": [
                {
                    "cita": "El objetivo general es determinar la factibilidad",
                    "problema": "El objetivo general no es medible",
                    "recomendacion": "Reformular con indicador y horizonte",
                    "severidad": "alta",
                }
            ],
            "ficha": ["Alcance geográfico (Cap I): Cochabamba"],
        }


@pytest.fixture
def proyecto(tmp_path, monkeypatch):
    fitz = pytest.importorskip("fitz")
    ruta_pdf = tmp_path / "proyecto.pdf"
    doc = fitz.open()
    for bloque in [CONTENIDO_PDF[i : i + 2000] for i in range(0, len(CONTENIDO_PDF), 2000)]:
        pagina = doc.new_page()
        pagina.insert_text((50, 50), bloque, fontsize=9)
    doc.save(ruta_pdf)
    doc.close()

    monkeypatch.setattr(mod_cliente, "ClienteLMStudio", ClienteSimulado)
    import revisor.pasadas.motor as mod_motor
    import revisor.pipeline as mod_pipeline
    monkeypatch.setattr(mod_motor, "ClienteLMStudio", ClienteSimulado)

    config = Config(proyectos_dir=str(tmp_path / "proyectos"), residuos={"rubros_ajenos": ["helados"]})
    return Proyecto.crear(ruta_pdf, "Planta de oxígeno", config.ruta_proyectos), config


def test_pipeline_completo(proyecto):
    p, config = proyecto
    mensajes = []
    progreso = mensajes.append

    n = pipeline.paso_ingesta(p, config, progreso)
    assert n >= 4  # preliminares/intro, cap I, cap II, conclusiones, referencias

    pipeline.paso_analisis(p, config, progreso)
    hallazgos = p.hallazgos.listar()
    assert any("segunda persona" in h.problema for h in hallazgos)  # "Si vas a montar tu planta"
    assert any("helados" in h.problema for h in hallazgos)  # rubro ajeno en conclusiones

    # datos validados por el docente (simula la pestaña Datos)
    DatosFinancieros(
        universo_N=144,
        muestra_n=105,
        inversion=3_494_726,
        flujos=[1_995_483, 2_184_418, 2_384_253, 2_595_578, 2_818_980],
        tir_declarada=0.80,
        capacidad_mensual=1487,
        ventas_mensuales_ano1=1508,
        crecimiento_anual=0.05,
    ).guardar(p.ruta_datos)
    errores = pipeline.paso_verificar(p, config, progreso)
    assert errores >= 2  # TIR inflada + vende más de lo que produce

    pipeline.paso_auditar(p, config, ["P1", "P2", "P6"], progreso)
    assert any(h.origen == "P2" for h in p.hallazgos.listar())
    assert p.ruta_ficha.exists()

    pipeline.paso_coherencia(p, config, progreso)
    pendientes = [h for h in p.hallazgos.listar() if h.estado == "pendiente"]
    for h in pendientes:  # el docente acepta todo (simula la pestaña Hallazgos)
        p.hallazgos.actualizar_estado(h.id, "aceptado")

    ruta = pipeline.paso_informe(p, config, "Juan Pérez", progreso)
    contenido = ruta.read_text(encoding="utf-8")
    assert "Juan Pérez" in contenido
    assert "Anexo: detalle de hallazgos" in contenido
    assert "TIR" in contenido  # la verificación numérica quedó en el anexo


def test_seleccion_vacia_de_pasadas_usa_todas(proyecto):
    """El desplegable web "todas (P1-P6)" manda pasadas=[""]: no debe reventar
    con KeyError('') sino caer en las 6 pasadas por defecto (bug real visto en producción)."""
    p, config = proyecto
    pipeline.paso_ingesta(p, config, lambda m: None)
    mensajes: list[str] = []
    pipeline.paso_auditar(p, config, [""], mensajes.append)
    assert any(h.origen == "P2" for h in p.hallazgos.listar())


def test_pasada_desconocida_da_error_claro(proyecto):
    p, config = proyecto
    pipeline.paso_ingesta(p, config, lambda m: None)
    with pytest.raises(RuntimeError, match="Pasada desconocida"):
        pipeline.paso_auditar(p, config, ["P9"], lambda m: None)


def test_cache_de_pasadas(proyecto):
    p, config = proyecto
    pipeline.paso_ingesta(p, config, lambda m: None)
    mensajes: list[str] = []
    pipeline.paso_auditar(p, config, ["P2"], mensajes.append)
    mensajes.clear()
    pipeline.paso_auditar(p, config, ["P2"], mensajes.append)
    assert any("se reutiliza" in m for m in mensajes)
