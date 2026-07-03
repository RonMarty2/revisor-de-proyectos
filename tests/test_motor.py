from revisor.llm.cliente import extraer_json
from revisor.pasadas.motor import extraer_lineas_candidatas, trocear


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
