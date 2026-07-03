"""Verificador financiero probado con los números del proyecto real del documento
de diseño (planta de oxígeno): la TIR declarada del 80% debe salir delatada."""

from revisor.calculo.modelos import DatosFinancieros
from revisor.calculo.verificador import formatear_para_prompt, verificar
from revisor.config import ConfigVerificacion

CFG = ConfigVerificacion()

DATOS_OXIGENO = DatosFinancieros(
    universo_N=144,
    muestra_n=105,
    inversion=3_494_726,
    flujos=[1_995_483, 2_184_418, 2_384_253, 2_595_578, 2_818_980],
    van_declarado=2_521_021,
    tir_declarada=0.80,
    capacidad_mensual=1_487.5,
    ventas_mensuales_ano1=1_508.85,
    crecimiento_anual=0.05,
    precios={"flujo de caja": 350, "estrategia comercial": 350, "punto de equilibrio": 197.99},
)


def _check(checks, nombre):
    return next(c for c in checks if c.nombre == nombre)


def test_muestra_correcta():
    checks = verificar(DATOS_OXIGENO, CFG)
    assert _check(checks, "Tamaño de muestra").estado == "OK"  # n=105 sí sale de N=144


def test_tir_inflada_se_detecta():
    checks = verificar(DATOS_OXIGENO, CFG)
    c = _check(checks, "TIR")
    assert c.estado == "ERROR"
    assert c.valores["tir_recalculada"] < 0.70  # la TIR real ronda el 57-60%, no 80%


def test_ventas_exceden_capacidad():
    checks = verificar(DATOS_OXIGENO, CFG)
    c = _check(checks, "Capacidad vs ventas")
    assert c.estado == "ERROR"
    assert 1 in c.valores["anios_excedidos"]  # vende más de lo que produce desde el año 1


def test_precios_inconsistentes():
    checks = verificar(DATOS_OXIGENO, CFG)
    assert _check(checks, "Consistencia de precios").estado == "ERROR"


def test_sin_datos_no_revienta():
    checks = verificar(DatosFinancieros(), CFG)
    assert all(c.estado == "SIN_DATOS" for c in checks)


def test_formato_para_prompt_omite_sin_datos():
    texto = formatear_para_prompt(verificar(DATOS_OXIGENO, CFG))
    assert "TIR" in texto
    assert "SIN_DATOS" not in texto


def test_muestra_inventada_se_detecta():
    datos = DatosFinancieros(universo_N=144, muestra_n=380)
    c = _check(verificar(datos, CFG), "Tamaño de muestra")
    assert c.estado == "ERROR"
