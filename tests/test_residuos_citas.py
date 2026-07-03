from revisor.deterministico.citas import cotejar_citas, extraer_citas
from revisor.deterministico.residuos import cazar_residuos


def test_residuos_conocidos():
    texto = (
        "Índice ¡Error! Marcador no definido.\n"
        "La pureza es de $m^3$ por hora.\n"
        "Si vas a montar tu planta, puedes elegir la capacidad que tienes pensada para tu proyecto.\n"
        "**Conclusión importante**\n"
        "Como modelo de lenguaje no puedo asegurar esto.\n"
    )
    hallazgos = cazar_residuos("capítulo x", texto, [])
    problemas = " | ".join(h.problema for h in hallazgos)
    assert "Word" in problemas
    assert "LaTeX" in problemas
    assert "segunda persona" in problemas
    assert "Markdown" in problemas


def test_rubro_ajeno():
    hallazgos = cazar_residuos("cap", "la planta de oxígeno producirá helados de calidad", ["helados"])
    assert any("helados" in h.problema for h in hallazgos)
    assert all(h.estado == "aceptado" for h in hallazgos)  # determinista nace aceptado


def test_texto_limpio_sin_hallazgos():
    assert cazar_residuos("cap", "La planta tendrá una capacidad adecuada.", []) == []


def test_extraer_citas():
    texto = "Según (Baca Urbina, 2013) la evaluación es clave. Sapag (2011) coincide. Ver (Tabla, 2020)."
    citas = extraer_citas(texto)
    autores = [a for a, _ in citas]
    assert "Baca Urbina" in autores
    assert "Sapag" in autores
    assert "Tabla" not in autores  # falso positivo filtrado


def test_cita_sin_respaldo_en_bibliografia():
    secciones = [
        ("CAPÍTULO I", "Como dice (Porter, 1985), la estrategia importa. También (Kotler, 2012)."),
        ("REFERENCIAS BIBLIOGRÁFICAS", "Porter, M. (1985). Competitive Advantage. Free Press."),
    ]
    hallazgos, resumen = cotejar_citas(secciones)
    assert "(Kotler, 2012)" in resumen["faltantes"]
    assert not any("Porter" in f for f in resumen["faltantes"])
