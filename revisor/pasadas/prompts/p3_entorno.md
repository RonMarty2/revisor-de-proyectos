TAREA: Auditar el análisis del entorno en la sección "{{ seccion_nombre }}".
Revisa CADA herramienta que aparezca (PESTEL, FODA, Porter) por separado.

PESTEL:
- ¿Cada factor (P, E, S, T, E, L) tiene análisis propio y conclusión?
- Anota TEXTUAL en la ficha la conclusión de cada factor (favorable/desfavorable/promedio).
- ¿Hay contenido que no corresponde al rubro del proyecto?

FODA:
- Este es un proyecto de empresa NUEVA (no existe todavía). ¿Las "fortalezas" y
  "debilidades" están justificadas como atributos del DISEÑO propuesto, o se
  atribuyen a una empresa en marcha que no existe? Eso es un error conceptual.
- ¿Las oportunidades y amenazas son coherentes con las conclusiones del PESTEL?
  Compara una por una.
- ¿Existe el cruce FO/DO/FA/DA? ¿Las estrategias derivan realmente de los
  elementos cruzados o son genéricas?

PORTER:
- Anota TEXTUAL en la ficha el nivel asignado a cada fuerza (alta/media/baja).
- TRAMPA CLÁSICA: si "amenaza de nuevos entrantes" es BAJA por barreras altas,
  esas barreras aplican también a ESTE proyecto, que es un nuevo entrante.
  ¿El documento resuelve esa tensión? Si no, obsérvalo.
- ¿La conclusión sobre la rivalidad es coherente con la estrategia comercial
  que puede tener el proyecto?

Responde SOLO con este JSON:
{
  "hallazgos": [
    {"cita": "texto literal corto",
     "problema": "qué está mal (indica si es PESTEL, FODA o Porter)",
     "recomendacion": "qué debe hacer el estudiante",
     "severidad": "critica|alta|media|baja"}
  ],
  "ficha": [
    "PESTEL político: <conclusión textual>",
    "PESTEL económico: <conclusión textual>",
    "Fortaleza destacada del FODA: <textual>",
    "Porter - rivalidad: <nivel textual>",
    "Porter - nuevos entrantes: <nivel textual y barrera citada>"
  ]
}

En "ficha" solo datos literales del texto; usa "NO CONSTA" si falta.

=== TEXTO A REVISAR ===
{{ seccion_texto }}
