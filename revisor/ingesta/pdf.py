"""Extracción de texto del PDF con PyMuPDF (fallback: pdftotext de poppler)."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path


class PDFSinTexto(Exception):
    """El PDF no tiene capa de texto (probablemente escaneado): requiere OCR."""


def extraer_texto(ruta_pdf: Path) -> str:
    texto = _con_pymupdf(ruta_pdf)
    if texto is None:
        texto = _con_pdftotext(ruta_pdf)
    if texto is None:
        raise RuntimeError(
            "No se pudo extraer texto: instala PyMuPDF (pip install pymupdf) "
            "o poppler-utils (pdftotext)."
        )
    if len(texto.strip()) < 200:
        raise PDFSinTexto(
            "El PDF casi no tiene texto extraíble. Si es un documento escaneado, "
            "necesita OCR antes de revisarlo."
        )
    return texto


def _con_pymupdf(ruta_pdf: Path) -> str | None:
    try:
        import fitz  # PyMuPDF
    except ImportError:
        return None
    with fitz.open(ruta_pdf) as doc:
        paginas = [pagina.get_text("text") for pagina in doc]
    return "\n".join(paginas)


def _con_pdftotext(ruta_pdf: Path) -> str | None:
    if not shutil.which("pdftotext"):
        return None
    salida = ruta_pdf.with_suffix(".extraido.txt")
    subprocess.run(["pdftotext", "-layout", str(ruta_pdf), str(salida)], check=True)
    texto = salida.read_text(encoding="utf-8", errors="replace")
    salida.unlink(missing_ok=True)
    return texto
