"""Trabajos en segundo plano: un paso del pipeline por proyecto a la vez.

La web lanza el paso en un hilo y la página consulta el progreso por polling.
"""

from __future__ import annotations

import threading
import traceback
from dataclasses import dataclass, field
from typing import Callable


@dataclass
class Trabajo:
    paso: str
    lineas: list[str] = field(default_factory=list)
    estado: str = "corriendo"  # corriendo | listo | error
    error: str = ""

    def progreso(self, mensaje: str) -> None:
        self.lineas.append(mensaje)


class GestorTrabajos:
    def __init__(self):
        self._trabajos: dict[str, Trabajo] = {}
        self._lock = threading.Lock()

    def activo(self, slug: str) -> Trabajo | None:
        t = self._trabajos.get(slug)
        return t if t and t.estado == "corriendo" else None

    def ultimo(self, slug: str) -> Trabajo | None:
        return self._trabajos.get(slug)

    def lanzar(self, slug: str, paso: str, funcion: Callable[[Callable[[str], None]], None]) -> Trabajo:
        with self._lock:
            if self.activo(slug):
                raise RuntimeError("Ya hay un paso corriendo en este proyecto; espera a que termine.")
            trabajo = Trabajo(paso=paso)
            self._trabajos[slug] = trabajo

        def _correr():
            try:
                funcion(trabajo.progreso)
                trabajo.estado = "listo"
                trabajo.progreso("✔ Paso terminado.")
            except Exception as e:  # noqa: BLE001 — el error se muestra en la web
                trabajo.estado = "error"
                trabajo.error = str(e)
                trabajo.progreso(f"✖ Error: {e}")
                traceback.print_exc()

        threading.Thread(target=_correr, daemon=True).start()
        return trabajo


GESTOR = GestorTrabajos()
