from revisor.config import ConfigSeccionador
from revisor.ingesta.seccionador import seccionar

CORTES = ConfigSeccionador().cortes

DOC = """UNIVERSIDAD X
Índice
CAPÍTULO I .......... 5
CAPÍTULO II .......... 20

INTRODUCCIÓN
Este proyecto trata de una planta.

CAPÍTULO I: MARCO REFERENCIAL
El objetivo general es instalar una planta.
1.1 Antecedentes
Texto de antecedentes.

CAPITULO II
Marco teórico del estudio.

CONCLUSIONES
Se concluye que es viable.

REFERENCIAS BIBLIOGRÁFICAS
Pérez, J. (2020). Título. Editorial.
"""


def test_detecta_secciones_principales():
    secciones = seccionar(DOC, CORTES)
    titulos = [t.upper() for t, _ in secciones]
    assert any("CAPÍTULO I:" in t for t in titulos)
    assert any(t.startswith("CAPITULO II") for t in titulos)
    assert any("CONCLUSIONES" in t for t in titulos)
    assert any("REFERENCIAS" in t for t in titulos)


def test_indice_no_genera_seccion_duplicada():
    secciones = seccionar(DOC, CORTES)
    capitulos_i = [t for t, _ in secciones if t.upper().startswith("CAPÍTULO I")]
    assert len(capitulos_i) == 1
    # y la sección real contiene el contenido, no la línea del índice
    contenido = next(c for t, c in secciones if t.upper().startswith("CAPÍTULO I"))
    assert "objetivo general" in contenido


def test_contenido_queda_en_su_seccion():
    secciones = seccionar(DOC, CORTES)
    conclusiones = next(c for t, c in secciones if "CONCLUSIONES" in t.upper())
    assert "viable" in conclusiones
    assert "Marco teórico" not in conclusiones


def test_sin_cortes_devuelve_documento_completo():
    secciones = seccionar("texto sin capítulos ni títulos", CORTES)
    assert len(secciones) == 1
