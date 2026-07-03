TAREA: Auditar el estudio financiero en la sección "{{ seccion_nombre }}".
NO CALCULES NADA: abajo tienes los resultados ya verificados en Python.
Tu trabajo es interpretarlos y revisar la lógica del modelo financiero.

REVISA:
1. Con los resultados de Python: si la TIR o el VAN declarados no cuadran,
   redacta el hallazgo con ambos valores (declarado y recalculado).
2. ¿Se declara la tasa de descuento y su cálculo (WACC/TMAR)? Si no, obsérvalo.
3. ¿Ventas ≤ capacidad instalada todos los años? (Python ya lo verificó; interpreta.)
4. Materia prima e insumos: ¿corresponden al proceso productivo real del rubro?
   ¿Falta el costo principal del proceso (energía, insumo crítico)?
5. ¿Cantidad producida = cantidad vendida = capacidad? Anota las tres cifras en la ficha.
6. ¿El mix de producción por línea coincide con el mix de mercado de la encuesta?
7. ¿Están TODOS los indicadores prometidos en los objetivos (VAN, TIR, PRC, B/C)?
8. ¿La inversión en maquinaria contiene los MISMOS equipos del estudio técnico?
   Anota en la ficha la lista de equipos de la tabla de inversión.
9. Aportes patronales: las alícuotas bolivianas vigentes son
   {{ aportes_patronales }}. Si el documento usa otras, obsérvalo.
10. ¿La depreciación excluye el terreno?

Responde SOLO con este JSON:
{
  "hallazgos": [
    {"cita": "texto literal corto",
     "problema": "qué está mal",
     "recomendacion": "qué debe hacer el estudiante",
     "severidad": "critica|alta|media|baja"}
  ],
  "ficha": [
    "Inversión total declarada: <textual>",
    "Precio usado en el flujo de caja: <textual>",
    "Producción anual / ventas anuales / capacidad anual: <las tres cifras textuales>",
    "Mix de producción por línea: <textual>",
    "Equipos en la tabla de inversión: <lista textual>",
    "Planilla de sueldos: <número de puestos y cuáles>"
  ]
}

En "ficha" solo datos literales del texto; usa "NO CONSTA" si falta.

=== RESULTADOS VERIFICADOS EN PYTHON ===
{{ verificacion }}

=== TEXTO DEL ESTUDIO FINANCIERO ===
{{ seccion_texto }}
