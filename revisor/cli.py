"""CLI mínima. El uso normal es la interfaz web (`revisor web` o iniciar.bat);
estos comandos existen para automatizar y depurar."""

from __future__ import annotations

from pathlib import Path

import typer

from revisor import pipeline
from revisor.config import cargar_config
from revisor.proyecto import Proyecto

app = typer.Typer(help="Revisor de Proyectos — auditoría de proyectos de grado con IA local.")


def _config():
    return cargar_config()


@app.command()
def web(host: str = "127.0.0.1", puerto: int = 8317, abrir: bool = True):
    """Levanta la interfaz web local (el modo de uso normal)."""
    import threading
    import webbrowser

    import uvicorn

    if abrir:
        threading.Timer(1.5, lambda: webbrowser.open(f"http://{host}:{puerto}")).start()
    typer.echo(f"Revisor de Proyectos en http://{host}:{puerto}  (Ctrl+C para salir)")
    uvicorn.run("revisor.web.app:app", host=host, port=puerto, log_level="warning")


@app.command()
def nuevo(pdf: Path, nombre: str = typer.Option(..., "--nombre", "-n")):
    """Crea un proyecto desde un PDF y lo secciona."""
    config = _config()
    proyecto = Proyecto.crear(pdf, nombre, config.ruta_proyectos)
    pipeline.paso_ingesta(proyecto, config)
    typer.echo(f"Proyecto creado: {proyecto.slug}")


@app.command()
def analizar(slug: str):
    """Análisis determinista: residuos + citas."""
    config = _config()
    pipeline.paso_analisis(Proyecto.abrir(slug, config.ruta_proyectos), config)


@app.command()
def datos(slug: str):
    """Extracción asistida de números → datos.yaml (validar a mano después)."""
    config = _config()
    pipeline.paso_extraer_datos(Proyecto.abrir(slug, config.ruta_proyectos), config)


@app.command()
def verificar(slug: str):
    """Cálculos financieros deterministas sobre datos.yaml."""
    config = _config()
    pipeline.paso_verificar(Proyecto.abrir(slug, config.ruta_proyectos), config)


@app.command()
def auditar(slug: str, pasada: list[str] = typer.Option(None, "--pasada", "-p")):
    """Corre las pasadas del modelo (P1-P6, o las indicadas con -p)."""
    config = _config()
    pipeline.paso_auditar(Proyecto.abrir(slug, config.ruta_proyectos), config, pasada or None)


@app.command()
def coherencia(slug: str):
    """P7: contradicciones cruzadas sobre la ficha de hechos."""
    config = _config()
    pipeline.paso_coherencia(Proyecto.abrir(slug, config.ruta_proyectos), config)


@app.command()
def informe(slug: str, estudiante: str = typer.Option("", "--estudiante", "-e")):
    """P8: informe final en Markdown con los hallazgos aceptados."""
    config = _config()
    ruta = pipeline.paso_informe(Proyecto.abrir(slug, config.ruta_proyectos), config, estudiante)
    typer.echo(f"Informe: {ruta}")


@app.command()
def exportar_dataset(destino: Path = Path("dataset.jsonl")):
    """Exporta pares (sección → observaciones aceptadas) para el destilado futuro."""
    config = _config()
    pipeline.exportar_dataset(Proyecto.listar(config.ruta_proyectos), destino)


if __name__ == "__main__":
    app()
