TAREA: Revisión de FORMA de la sección "{{ seccion_nombre }}" de un proyecto de grado.

Busca ÚNICAMENTE:
- Ortografía, tildes, mayúsculas inconsistentes, erratas en títulos
- Numeración de acápites ausente o rota (debe existir 1.1, 1.2, 3.2.1...)
- Títulos de tablas/figuras vacíos, repetidos o sin descripción del contenido
- Párrafos enteros entre comillas sin fuente
- Secciones declaradas pero vacías (títulos sin contenido)

Responde SOLO con este JSON:
{
  "hallazgos": [
    {"cita": "texto literal corto donde está el problema",
     "problema": "qué está mal y dónde (sección/tabla/figura)",
     "recomendacion": "qué debe hacer el estudiante",
     "severidad": "alta|media|baja"}
  ],
  "ficha": []
}

Si la sección está bien, devuelve {"hallazgos": [], "ficha": []}.

=== SECCIÓN A REVISAR ===
{{ seccion_texto }}
