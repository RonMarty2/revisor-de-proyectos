import httpx

from revisor.llm.cliente import _error_http, extraer_json, rescatar_hallazgos_truncados
from revisor.pasadas.motor import extraer_lineas_candidatas, trocear


def _error_400(cuerpo: dict) -> httpx.HTTPStatusError:
    peticion = httpx.Request("POST", "http://localhost:1234/v1/chat/completions")
    respuesta = httpx.Response(400, json=cuerpo, request=peticion)
    return httpx.HTTPStatusError("400", request=peticion, response=respuesta)


def test_error_http_400_explica_contexto():
    e = _error_400({"error": {"message": "This model's maximum context length is 4096 tokens"}})
    mensaje = str(_error_http(e))
    assert "contexto" in mensaje.lower()
    assert "4096" in mensaje


def test_error_http_otro_codigo_no_inventa_causa():
    peticion = httpx.Request("POST", "http://localhost:1234/v1/chat/completions")
    respuesta = httpx.Response(500, text="internal error", request=peticion)
    e = httpx.HTTPStatusError("500", request=peticion, response=respuesta)
    mensaje = str(_error_http(e))
    assert "500" in mensaje
    assert "internal error" in mensaje


def test_extraer_json_limpio():
    assert extraer_json('{"a": 1}') == {"a": 1}


def test_extraer_json_con_ruido():
    crudo = 'Claro, aquí está:\n```json\n{"hallazgos": [], "ficha": ["x"],}\n```\nEspero que sirva.'
    assert extraer_json(crudo) == {"hallazgos": [], "ficha": ["x"]}


def test_extraer_json_con_razonamiento():
    crudo = "<think>pensando en {cosas}</think>{\"ok\": true}"
    assert extraer_json(crudo) == {"ok": True}


def test_extraer_json_invalido():
    assert extraer_json("no hay json aquí") is None


def test_trocear_respeta_parrafos():
    parrafo = "palabra " * 200
    texto = "\n\n".join([parrafo] * 5)
    trozos = trocear(texto, 3000)
    assert len(trozos) > 1
    assert all(len(t) <= 3000 + len(parrafo) + 10 for t in trozos)
    assert "".join(trozos).replace("\n", "").replace(" ", "") == texto.replace("\n", "").replace(" ", "")


def test_trocear_corto_no_parte():
    assert trocear("texto corto", 1000) == ["texto corto"]


def test_rescata_hallazgos_de_json_cortado_a_la_mitad():
    # el modelo agotó max_tokens escribiendo la cita del tercer hallazgo
    crudo = (
        '{"hallazgos": [\n'
        '  {"cita": "a", "problema": "primero", "severidad": "alta"},\n'
        '  {"cita": "b", "problema": "segundo", "severidad": "media"},\n'
        '  {"cita": "c", "problema": "se corta a la mit'
    )
    rescate = rescatar_hallazgos_truncados(crudo)
    assert rescate is not None
    assert len(rescate["hallazgos"]) == 2
    assert rescate["hallazgos"][0]["problema"] == "primero"
    assert rescate["ficha"] == []


def test_rescate_sin_hallazgos_completos_devuelve_none():
    assert rescatar_hallazgos_truncados('{"hallazgos": [{"cita": "a", "problema": "se cor') is None


def test_rescate_sin_clave_hallazgos_devuelve_none():
    assert rescatar_hallazgos_truncados("esto no tiene la clave que buscamos") is None


def test_lineas_candidatas():
    texto = (
        "La inversión total asciende a 3.494.726 bolivianos.\n"
        "Este párrafo no tiene nada relevante.\n"
        "El VAN es de 2.521.021 y la TIR del 80%.\n"
        "La muestra fue de 105 encuestados.\n"
    )
    lineas = extraer_lineas_candidatas(texto)
    assert "3.494.726" in lineas
    assert "80%" in lineas
    assert "105" in lineas
    assert "nada relevante" not in lineas
