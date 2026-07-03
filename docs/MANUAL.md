# Manual de uso — Revisor de Proyectos

## 1. Qué es y qué no es

Es una herramienta local para auditar proyectos de grado (estudios de factibilidad):
detecta residuos de IA/copiado, verifica la matemática financiera, encuentra
contradicciones entre capítulos y redacta el informe de revisión en tono de docente.

**No reemplaza tu criterio.** El modelo local alucina un 10-20% de sus observaciones;
por eso el sistema te obliga a aceptar o rechazar cada hallazgo del modelo antes del
informe. Todo lo numérico y los residuos son deterministas (Python) y sí son confiables
al 100%.

## 2. Requisitos

| Componente | Detalle |
|---|---|
| Python | 3.10 o superior, con "Add to PATH" en Windows |
| LM Studio | Con el servidor local activado (Developer → Start Server, puerto 1234) |
| Modelo | Instruct de 9-16B. Recomendado: **Qwen 12B/14B instruct Q4_K_S**. Evita fine-tunes "Uncensored": degradan el seguimiento de instrucciones |
| GPU | 12 GB VRAM alcanzan para 12B Q4 con 16K de contexto (activa KV cache Q8 si no entra) |
| PDF | Con capa de texto (no escaneado; si es escaneado necesita OCR antes) |

Configuración del modelo en LM Studio: contexto **16.384 tokens mínimo**, temperatura la
maneja el programa (0.2 por defecto, ajustable en Ajustes).

**Cómo subir el contexto al cargar el modelo (importante):** por defecto LM Studio suele
cargar los modelos con un contexto pequeño (4096-8192), insuficiente para este programa.
Antes de presionar **Load**:
1. Activa el interruptor **"Elegir manualmente los parámetros de carga del modelo"**
   (o mantén Alt mientras cargas).
2. En el campo **Context Length** escribe `16384` (o más, si tu VRAM alcanza).
3. Carga el modelo así. Si ya lo tenías cargado con el contexto por defecto, primero
   usa **Eject** y vuelve a cargarlo con este ajuste.

Si aun así ves el error "LM Studio rechazó la petición (400 Bad Request)... supera el
contexto", baja "Tokens por sección" en **Ajustes** de este programa (por defecto 3000,
conservador) mientras ajustas el contexto del modelo.

## 3. Instalación y arranque

1. Descarga o clona este repositorio.
2. **Windows:** doble clic en `iniciar.bat`. **Linux/Mac:** `./iniciar.sh`.
   La primera vez crea el entorno e instala dependencias (2-5 min); luego abre
   el navegador en `http://127.0.0.1:8317`.
3. Para actualizar: `actualizar.bat` / `./actualizar.sh` (requiere haber clonado con git).

La franja superior de la portada te avisa si LM Studio está conectado y qué modelo tiene
cargado. Los pasos deterministas (Python) funcionan aunque LM Studio esté apagado.

## 4. Flujo de revisión de un proyecto

### Paso 0 — Crear el proyecto
En la portada: nombre + PDF → **Crear y procesar**. La ingesta y el análisis determinista
corren solos. Revisa en la pestaña **Secciones** que los capítulos quedaron bien cortados;
si no, ajusta los patrones en `config.yaml` → sección `seccionador` y repite la ingesta.

### Paso 1 — Ajustar la lista negra (30 segundos, importante)
En **Ajustes**, edita la lista de rubros ajenos según el tema del proyecto. Si el proyecto
es una planta de oxígeno, palabras como "helados", "karts" o "restaurante" en el texto
delatan párrafos copiados de otro documento. Vuelve a correr el paso 2 si la cambiaste.

### Paso 2 — Datos numéricos (5 minutos, el paso más importante)
1. Botón **Extraer**: el modelo lee las líneas con números del documento y propone los
   valores (universo, muestra, inversión, flujos, VAN, TIR, capacidad, precios…).
2. Pestaña **Datos numéricos**: compara cada valor contra las tablas del PDF y corrígelo.
   La sección "De dónde sacó el modelo cada valor" te muestra la línea textual de origen.
3. **Guardar datos** → **Correr verificación numérica**. Python recalcula todo y muestra
   semáforos OK/ERROR. Los errores se convierten en hallazgos automáticamente.

### Paso 3 — Auditoría con el modelo (la más lenta: decenas de minutos)
Botón **Correr** en "Auditoría por secciones". Corre P1 a P6:

| Pasada | Qué revisa | Sobre qué secciones |
|---|---|---|
| P1 Forma | Ortografía, numeración, tablas sin título, comillas sin fuente | Todas |
| P2 Metodología | Objetivos, universo, muestra, fuentes primarias, justificación | Capítulo I (detección automática) |
| P3 Entorno | PESTEL factor por factor, FODA de empresa nueva, trampa de Porter | Donde detecta PESTEL/FODA/Porter |
| P4 Mercado | Tabulación completa, % rastreables, chi cuadrado, entrevista incumplida | Estudio de mercado |
| P5 Propuesta | Misión/visión, manual de funciones, 4P, localización, matriz técnica | Marco propositivo |
| P6 Financiero | Interpreta los resultados de Python + lógica del modelo financiero | Estudio financiero |

Cada pasada es un chat nuevo con contexto limpio y sus resultados quedan en caché: si
repites la auditoría sin que nada cambie, no vuelve a consultar al modelo. Puedes correr
una sola pasada eligiéndola en el desplegable.

### Paso 4 — Ficha de hechos (2 minutos)
Las pasadas extraen afirmaciones textuales ("Macro localización: Cercado",
"Micro localización ganadora: Tiquipaya 4,27/5,00"). En la pestaña **Ficha de hechos**:
borra líneas basura y agrega hechos que el modelo no captó (una línea por hecho).
Cuanto mejor la ficha, mejores las contradicciones del paso siguiente.

### Paso 5 — Coherencia cruzada (P7)
Botón al pie de la ficha. El modelo busca contradicciones **entre las líneas de la ficha**
(no sobre el documento): ubicación vs ubicación, capacidad vs ventas, mix de mercado vs
producción, organigrama vs planilla… Cada contradicción trae la pregunta que haría un
tribunal.

### Paso 6 — Filtrar hallazgos (tu trabajo de docente)
Pestaña **Hallazgos**: filtra por estado/origen/severidad. Acepta lo verificable, rechaza
las alucinaciones, edita la redacción si quieres. Regla práctica: **toda observación del
modelo sin cita textual verificable se rechaza**. Solo los aceptados entran al informe.

### Paso 7 — Informe final
Pestaña **Informe**: nombre del estudiante → **Generar**. P8 redacta en tono de docente
cercano (tuteo, directo, de lo grave a lo menor, cierre alentador) usando SOLO los
hallazgos aceptados, y agrega un anexo con la tabla completa y la verificación numérica.
**Descargar .md** te da el archivo (se convierte a Word con pandoc si lo necesitas:
`pandoc informe.md -o informe.docx`).

## 5. Dónde vive cada cosa

```
proyectos/<nombre>/
    original.pdf       copia del PDF
    secciones/         capítulos partidos
    datos.yaml         números validados por ti
    verificacion.json  resultados de Python
    ficha.yaml         ficha de hechos
    hallazgos.json     todos los hallazgos con su estado
    pasadas/           caché de salidas del modelo
    informe.md         informe final
config.yaml            configuración base (versionada)
config.local.yaml      tus ajustes de la web (no se pierde al actualizar)
revisor/pasadas/prompts/  los prompts P0-P8, editables
```

## 6. Mejorar el sistema con el uso

- **Nuevo patrón de copiado detectado** → agrégalo a `PATRONES_RESIDUO` en
  `revisor/deterministico/residuos.py` (o a la lista negra desde Ajustes).
- **Nuevo "truco" de auditoría** (como la trampa de Porter) → edita el prompt
  correspondiente en `revisor/pasadas/prompts/`. No hay que tocar código.
- **Dataset para fine-tune futuro:** cada revisión filtrada acumula pares de
  entrenamiento. Exporta con `revisor exportar-dataset` (JSONL listo para QLoRA).
  Con 30-50 proyectos revisados tendrás 300-600 ejemplos de tu dominio exacto.

## 7. Problemas frecuentes

| Síntoma | Causa y solución |
|---|---|
| "No se pudo conectar a LM Studio" | El servidor local no está activo: Developer → Start Server. Verifica la URL en Ajustes |
| La auditoría tarda demasiado | Normal con 12-14B. Usa un 9B, o baja "Tokens por sección" en Ajustes |
| "El modelo no devolvió JSON válido" | Modelo poco obediente: usa un instruct estándar (Qwen), no fine-tunes exóticos; baja la temperatura |
| "El modelo agotó los tokens razonando y no llegó a escribir el resultado" | Cargaste un modelo "thinking"/razonamiento largo (o un merge "uncensored"/"heretic"/"abliterated"): gasta todo el presupuesto de tokens pensando y nunca escribe la respuesta. Carga un **instruct normal** (ej. Qwen2.5-14B-Instruct o Qwen2.5-7B-Instruct, Q4_K_M) — sin esas palabras en el nombre. Si igual quieres uno con razonamiento, sube "Tokens máx. de respuesta" en Ajustes a 8000+ |
| El PDF no tiene texto | Documento escaneado: pásale OCR antes |
| Secciones mal cortadas | Ajusta `seccionador.cortes` en config.yaml y repite la ingesta |
| Una pasada no encuentra su sección | El enrutado es por palabras clave; revisa que el capítulo exista en Secciones |
