TAREA: Auditar el diseño metodológico (Capítulo I / Marco Referencial), sección "{{ seccion_nombre }}".

VERIFICA UNO POR UNO (si un punto cumple, NO lo conviertas en hallazgo):
1. ¿El objetivo general es medible y coincide con el título del proyecto?
2. ¿Cada objetivo específico promete algo concreto? La lista de promesas va a la ficha.
3. ¿El universo está CUANTIFICADO con un número y una fuente?
4. ¿Se declara el tamaño de muestra n con su fórmula y parámetros (N, confianza, error)?
   Si aparecen, anótalos en la ficha; si falta la fórmula o un parámetro, es hallazgo.
5. ¿Las fuentes primarias declaradas (encuesta, entrevista, observación) están completas
   y son coherentes? La lista de fuentes prometidas va a la ficha.
6. ¿El alcance geográfico y temporal está definido? Anótalo TEXTUAL en la ficha.
7. ¿La justificación técnica/económica/social justifica ESTE proyecto o es texto
   genérico aplicable a cualquier proyecto?

Responde SOLO con este JSON:
{
  "hallazgos": [
    {"cita": "texto literal corto",
     "problema": "qué está mal",
     "recomendacion": "qué debe hacer el estudiante",
     "severidad": "critica|alta|media|baja"}
  ],
  "ficha": [
    "Objetivo general: <textual>",
    "Objetivo específico 1 promete: <resumen textual>",
    "Universo declarado: <número y fuente textual>",
    "Muestra declarada: N=<...>, n=<...>, confianza=<...>, error=<...>",
    "Alcance geográfico (Cap I): <textual>",
    "Fuentes primarias prometidas: <lista>"
  ]
}

En "ficha" incluye SOLO datos que aparezcan literalmente en el texto; si un dato
no aparece, escribe la línea con "NO CONSTA" (ej. "Universo declarado: NO CONSTA").

=== CAPÍTULO A REVISAR ===
{{ seccion_texto }}
