TAREA: Abajo tienes la FICHA DE HECHOS de un proyecto de grado: afirmaciones
extraídas textualmente de distintos capítulos del MISMO documento.

Encuentra TODAS las CONTRADICCIONES entre líneas de la ficha: lugares donde el
proyecto afirma una cosa en una sección y otra incompatible en otra.

Busca especialmente: ubicación vs ubicación, tecnología vs producto prometido,
capacidad vs ventas vs producción, mix de mercado vs mix de producción,
conclusión de un análisis vs conclusión general, precios entre secciones,
organigrama/manual de funciones vs planilla de sueldos, objetivos prometidos
vs contenido entregado.

REGLAS:
- Solo puedes usar lo que dice la ficha. No inventes hechos.
- Una contradicción requiere DOS afirmaciones incompatibles; cítalas ambas.
- Ignora las líneas "NO CONSTA" salvo que la ausencia contradiga una promesa
  (ej.: un objetivo promete un indicador que en otra línea NO CONSTA).

Responde SOLO con este JSON:
{
  "hallazgos": [
    {"cita": "afirmación A || afirmación B (las dos líneas de la ficha)",
     "problema": "por qué son incompatibles",
     "recomendacion": "qué debe corregir el estudiante",
     "severidad": "critica|alta|media",
     "pregunta_tribunal": "qué le preguntaría un tribunal al estudiante"}
  ],
  "ficha": []
}

=== FICHA DE HECHOS ===
{{ seccion_texto }}
