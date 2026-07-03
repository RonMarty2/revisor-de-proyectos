TAREA: De las líneas de abajo (extraídas del proyecto por un filtro automático),
extrae los DATOS NUMÉRICOS del proyecto para verificarlos en Python.

REGLAS:
- Extrae SOLO valores que aparezcan literalmente en las líneas. Nada de estimar.
- Si un dato no aparece, NO inventes: omite el campo.
- "fuente" es la línea textual (o su parte relevante) de donde sacaste el valor.
- Porcentajes en decimal: 80% → 0.80. Montos sin separadores: 3.494.726 → 3494726.
- "flujos" son los flujos netos de caja año por año, en orden.

Responde SOLO con este JSON (omite campos sin dato):
{
  "universo_N": 0,
  "muestra_n": 0,
  "error_e": 0.05,
  "inversion": 0,
  "flujos": [0, 0, 0, 0, 0],
  "tasa_descuento": 0.0,
  "van_declarado": 0,
  "tir_declarada": 0.0,
  "prc_declarado": 0.0,
  "bc_declarado": 0.0,
  "capacidad_mensual": 0,
  "ventas_mensuales_ano1": 0,
  "crecimiento_anual": 0.0,
  "produccion_anual": 0,
  "ventas_anuales": 0,
  "capacidad_anual": 0,
  "precios": {"flujo de caja": 0, "estrategia comercial": 0, "punto de equilibrio": 0},
  "costos_fijos": 0,
  "precio_unitario": 0,
  "costo_variable_unitario": 0,
  "punto_equilibrio_declarado": 0,
  "mix_produccion": {"linea A": 0.0, "linea B": 0.0},
  "mix_mercado": {"linea A": 0.0, "linea B": 0.0},
  "fuentes": {"universo_N": "línea textual de origen", "inversion": "línea textual de origen"}
}

=== LÍNEAS CANDIDATAS DEL DOCUMENTO ===
{{ seccion_texto }}
