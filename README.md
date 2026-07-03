# Revisor de Proyectos

Auditoría forense de **proyectos de grado** (estudios de factibilidad) con un modelo de IA
**100% local** (LM Studio). Interfaz web sin comandos: subes el PDF, corres el pipeline con
botones, validas los hallazgos y descargas el informe en tu tono.

## Principio de diseño

**El modelo chico nunca ve el documento entero y nunca hace cálculos.**

| Tarea | Quién la hace |
|---|---|
| Extraer texto, partir por capítulos | Python (PyMuPDF) |
| Cazar residuos de IA/copiado, citas sin fuente | Python (regex, determinista, 0% alucinación) |
| Verificar muestra, VAN, TIR, capacidad, precios | Python (numpy-financial) |
| Juzgar la calidad de cada sección | Modelo local (una sección por pasada, chat limpio) |
| Detectar contradicciones entre capítulos | Modelo local sobre la **ficha de hechos**, no sobre el documento |
| Redactar el informe final en tu tono | Modelo local con ejemplo de estilo |
| **Filtrar los hallazgos del modelo** | **Tú** (el modelo chico alucina 10-20%; nada entra al informe sin tu aceptación) |

## Instalación (una sola vez)

1. Instala [Python 3.10+](https://www.python.org/downloads/) (en Windows marca **"Add Python to PATH"**).
2. Instala [LM Studio](https://lmstudio.ai/), descarga un modelo instruct de 9-14B
   (recomendado: Qwen 12B/14B instruct, cuantización Q4) y activa el servidor local
   (**Developer → Start Server**).
3. Descarga este repositorio (o clónalo con git para poder actualizar con un clic).

## Uso

- **Windows:** doble clic en `iniciar.bat` — la primera vez instala todo solo; luego abre el navegador.
- **Linux/Mac:** `./iniciar.sh`
- **Actualizar a la última versión:** doble clic en `actualizar.bat` (o `./actualizar.sh`).

El flujo por proyecto (~40-60 min con modelo local) está guiado en la pestaña **Ejecución**:

1. **Ingesta + análisis determinista** — corren solos al subir el PDF.
2. **Extracción de datos** — el modelo propone los números (VAN, TIR, muestra…); tú los
   corriges en la pestaña *Datos numéricos* leyendo las tablas del PDF.
3. **Verificación numérica** — Python recalcula todo y marca OK/ERROR.
4. **Auditoría (P1-P6)** — el modelo revisa forma, metodología, entorno, mercado,
   propuesta y finanzas, sección por sección.
5. **Ficha de hechos** — revisa/edita las afirmaciones extraídas.
6. **Coherencia (P7)** — contradicciones entre capítulos sobre la ficha.
7. **Hallazgos** — aceptas, rechazas o editas cada observación del modelo.
8. **Informe (P8)** — redacción final en tono de docente + anexo de trazabilidad. Se descarga en Markdown.

Manual completo: [docs/MANUAL.md](docs/MANUAL.md)

## Expectativa honesta

Con un modelo local de 9-16B este sistema encuentra **~60-70% de lo que encontraría un
modelo grande de frontera** en observaciones cualitativas — y el **100% en lo numérico y
en residuos de copiado**, porque eso lo hace Python, no la IA. La lista negra de rubros y
los prompts editables (`revisor/pasadas/prompts/`) encapsulan la experiencia del docente:
el sistema mejora sin reentrenar nada. Los hallazgos aceptados se acumulan como dataset
(`revisor exportar-dataset`) para un futuro fine-tune (QLoRA).

## Desarrollo

```bash
pip install -e ".[dev]"
pytest            # 25 tests: seccionador, residuos, citas, verificador, pipeline con modelo simulado
revisor --help    # CLI equivalente a la web, para automatizar
```
