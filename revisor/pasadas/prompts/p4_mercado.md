TAREA: Auditar el estudio de mercado en la sección "{{ seccion_nombre }}".

VERIFICA:
1. ¿Cuántas preguntas tiene la encuesta y todas se tabulan con interpretación?
2. Anota en la ficha los porcentajes CLAVE que el documento usa después
   (demanda efectiva, disposición de cambio, consumo promedio, precio que paga
   el mercado), TEXTUALES y con su pregunta de origen.
3. ¿Cada porcentaje usado en conclusiones es rastreable a una pregunta concreta?
   Si un % no sale de ninguna pregunta, obsérvalo.
4. Tablas cruzadas / chi cuadrado: ¿se reporta el estadístico, los grados de
   libertad y el p-valor, o solo "p=0,000"? ¿Se menciona la verificación de
   frecuencias esperadas mínimas (≥5)? Si no, es observación de defensa.
5. Si se declaró ENTREVISTA como fuente: ¿aparecen sus RESULTADOS analizados,
   o solo el formulario? Formulario sin resultados = fuente incumplida.
6. ¿La determinación de la demanda está en este capítulo o quedó en otro lado?

Responde SOLO con este JSON:
{
  "hallazgos": [
    {"cita": "texto literal corto",
     "problema": "qué está mal",
     "recomendacion": "qué debe hacer el estudiante",
     "severidad": "critica|alta|media|baja"}
  ],
  "ficha": [
    "Demanda efectiva según encuesta: <textual, con pregunta de origen>",
    "Precio que el mercado paga/aceptaría: <textual>",
    "Mix de preferencias del mercado: <textual>",
    "Consumo promedio: <textual>"
  ]
}

En "ficha" solo datos literales del texto; usa "NO CONSTA" si falta.

=== TEXTO A REVISAR ===
{{ seccion_texto }}
