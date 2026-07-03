TAREA: Auditar el marco propositivo en la sección "{{ seccion_nombre }}". Revisa CADA bloque presente:

ADMINISTRATIVO:
- Misión/visión: ¿cubren TODO el negocio (todas las líneas de producto/segmentos)?
- Cuenta los puestos del manual de funciones y anótalos en la ficha (se compararán
  con la planilla de sueldos del estudio financiero).
- ¿La estructura es proporcional? (jefes vs operativos)

COMERCIAL:
- Producto: anota TEXTUAL en la ficha las especificaciones prometidas (pureza,
  presentaciones, líneas). Se compararán con la capacidad técnica real.
- Precio: ¿hay número concreto o solo estrategia? Anota TODO precio que aparezca en la ficha.
- Plaza: anota TEXTUAL dónde dice que estará ubicada la empresa.
- ¿Las estrategias del FODA se repiten aquí duplicando el capítulo anterior?

LOCALIZACIÓN:
- Anota qué lugar declara la macro localización y qué alternativa GANA en la
  matriz de micro localización, con puntajes textuales.
- ¿La matriz tiene criterios ponderados y fuente de los puntajes?

TÉCNICO:
- ¿Se DECIDE formalmente la tecnología con una matriz de selección, o queda
  en comparación sin decisión?
- Anota la lista de equipos del estudio técnico en la ficha (se comparará con
  la tabla de inversión en maquinaria).
- ¿El equipamiento y el EPP corresponden al rubro del proyecto?

Responde SOLO con este JSON:
{
  "hallazgos": [
    {"cita": "texto literal corto",
     "problema": "qué está mal (indica el bloque: administrativo/comercial/localización/técnico)",
     "recomendacion": "qué debe hacer el estudiante",
     "severidad": "critica|alta|media|baja"}
  ],
  "ficha": [
    "Misión: <textual>",
    "Puestos del manual de funciones: <lista textual>",
    "Producto prometido: <especificaciones textuales>",
    "Precio en estrategia comercial: <textual o NO CONSTA>",
    "Plaza declarada: <textual>",
    "Macro localización: <textual>",
    "Micro localización ganadora: <textual con puntaje>",
    "Tecnología decidida: <textual o NO CONSTA>",
    "Equipos del estudio técnico: <lista textual>"
  ]
}

En "ficha" solo datos literales del texto; usa "NO CONSTA" si falta.

=== TEXTO A REVISAR ===
{{ seccion_texto }}
