"""Cliente para LM Studio (API OpenAI-compatible en localhost).

Cada llamada es un chat NUEVO (contexto limpio por pasada, como exige el
diseño). Maneja reintentos, timeouts y extracción/reparación de JSON,
porque los modelos chicos devuelven JSON roto con frecuencia.
"""

from __future__ import annotations

import json
import re
import time

import httpx

from revisor.config import ConfigMotor


class ErrorMotor(Exception):
    """No se pudo obtener respuesta válida del modelo local."""


def _error_http(e: httpx.HTTPStatusError) -> ErrorMotor:
    """Traduce el 400/500 crudo de LM Studio a una causa entendible.

    El motivo más común de 400 Bad Request es que el texto enviado (sección +
    instrucciones) supera el contexto con el que se cargó el modelo en LM
    Studio (muchos modelos se cargan por defecto con un contexto pequeño,
    ej. 4096, aunque este programa asuma 16384)."""
    detalle = e.response.text[:300]
    try:
        cuerpo = e.response.json()
        error = cuerpo.get("error")
        if isinstance(error, dict):
            detalle = error.get("message", detalle)
        elif error:
            detalle = str(error)
    except Exception:
        pass

    if e.response.status_code == 400:
        return ErrorMotor(
            f"LM Studio rechazó la petición (400 Bad Request): {detalle}. "
            "La causa más frecuente es que el texto enviado supera el contexto "
            "con el que cargaste el modelo. Sube el 'Context Length' al cargar "
            "el modelo en LM Studio (16384 recomendado, activa 'Elegir "
            "manualmente los parámetros de carga' para poder ponerlo), o baja "
            "'Tokens por sección' en Ajustes de este programa."
        )
    return ErrorMotor(f"LM Studio devolvió un error {e.response.status_code}: {detalle}")


class ClienteLMStudio:
    def __init__(self, cfg: ConfigMotor):
        self.cfg = cfg

    def disponible(self) -> tuple[bool, str]:
        """Verifica que LM Studio esté sirviendo y qué modelo tiene cargado."""
        try:
            r = httpx.get(f"{self.cfg.base_url}/models", timeout=5)
            r.raise_for_status()
            modelos = [m.get("id", "?") for m in r.json().get("data", [])]
            if not modelos:
                return False, "LM Studio responde pero no tiene ningún modelo cargado."
            return True, ", ".join(modelos)
        except Exception as e:
            return False, (
                f"No se pudo conectar a LM Studio en {self.cfg.base_url} ({e}). "
                "Abre LM Studio, carga un modelo y activa el servidor local "
                "(Developer → Start Server)."
            )

    def chat(self, system: str, user: str, temperatura: float | None = None) -> str:
        """Una conversación de un solo turno. Devuelve el texto de la respuesta."""
        cuerpo = {
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": self.cfg.temperatura if temperatura is None else temperatura,
            "top_p": self.cfg.top_p,
            "max_tokens": self.cfg.max_tokens_respuesta,
        }
        if self.cfg.modelo:
            cuerpo["model"] = self.cfg.modelo

        ultimo_error: Exception | None = None
        for intento in range(self.cfg.reintentos + 1):
            try:
                r = httpx.post(
                    f"{self.cfg.base_url}/chat/completions",
                    json=cuerpo,
                    timeout=self.cfg.timeout_segundos,
                )
                r.raise_for_status()
                opcion = r.json()["choices"][0]
                mensaje = opcion["message"]
                contenido = mensaje.get("content") or ""
                if contenido.strip():
                    return contenido
                # Respuesta vacía con corte por límite de tokens: típico de modelos
                # "thinking"/razonamiento largo que agotan max_tokens pensando y
                # nunca llegan a escribir la respuesta final.
                finish = opcion.get("finish_reason", "")
                razono = bool(mensaje.get("reasoning_content") or mensaje.get("reasoning"))
                if finish == "length" or razono:
                    ultimo_error = ErrorMotor(
                        "el modelo agotó los tokens de respuesta razonando y no llegó a "
                        "escribir el resultado. Prueba: (1) en Ajustes, sube 'Tokens máx. "
                        "de respuesta' a 8000 o más, o (2) carga en LM Studio un modelo "
                        "instruct normal sin razonamiento largo (evita 'thinking', "
                        "'uncensored', 'heretic', 'abliterated', 'merged')."
                    )
                else:
                    ultimo_error = ErrorMotor("respuesta vacía del modelo")
            except httpx.HTTPStatusError as e:
                ultimo_error = _error_http(e)
            except Exception as e:
                ultimo_error = e
            time.sleep(2 * (intento + 1))
        raise ErrorMotor(f"El modelo local no respondió tras {self.cfg.reintentos + 1} intentos: {ultimo_error}")

    def chat_json(self, system: str, user: str) -> dict:
        """Chat que exige JSON. Si viene roto, pide al modelo que lo repare una vez,
        y si ni así se puede, rescata del original los hallazgos que sí alcanzó a
        completar antes de cortarse (típico cuando el JSON es muy largo y el
        modelo agota max_tokens a la mitad de un hallazgo)."""
        crudo = self.chat(system, user)
        datos = extraer_json(crudo)
        if datos is not None:
            return datos
        reparado = self.chat(
            "Eres un reparador de JSON. Devuelve SOLO el JSON corregido, sin comentarios ni explicación.",
            f"El siguiente texto debería ser un objeto JSON válido pero está mal formado. "
            f"Devuélvelo corregido:\n\n{crudo}",
            temperatura=0.0,
        )
        datos = extraer_json(reparado)
        if datos is not None:
            return datos
        rescate = rescatar_hallazgos_truncados(crudo)
        if rescate is not None:
            return rescate
        raise ErrorMotor("El modelo no devolvió JSON válido ni tras el intento de reparación.")


def extraer_json(texto: str) -> dict | None:
    """Extrae el primer objeto JSON de una respuesta (tolera ```json, texto alrededor,
    comas colgantes y razonamiento previo del modelo)."""
    texto = re.sub(r"<think>.*?</think>", "", texto, flags=re.DOTALL)
    texto = re.sub(r"```(?:json)?", "", texto)
    inicio = texto.find("{")
    if inicio == -1:
        return None
    # recortar hasta la última llave que cierra y probar de atrás hacia adelante
    for fin in range(len(texto) - 1, inicio, -1):
        if texto[fin] == "}":
            candidato = texto[inicio: fin + 1]
            candidato = re.sub(r",\s*([}\]])", r"\1", candidato)  # comas colgantes
            try:
                datos = json.loads(candidato)
                return datos if isinstance(datos, dict) else None
            except json.JSONDecodeError:
                continue
    return None


def _objetos_json_completos(texto: str) -> list[dict]:
    """Recupera los objetos {...} de nivel superior que cerraron bien dentro
    del fragmento, ignorando llaves dentro de strings. Sirve para rescatar
    los elementos completos de un array que se cortó a la mitad."""
    objetos: list[dict] = []
    profundidad = 0
    inicio = None
    en_string = False
    escapando = False
    for i, ch in enumerate(texto):
        if en_string:
            if escapando:
                escapando = False
            elif ch == "\\":
                escapando = True
            elif ch == '"':
                en_string = False
            continue
        if ch == '"':
            en_string = True
        elif ch == "{":
            if profundidad == 0:
                inicio = i
            profundidad += 1
        elif ch == "}":
            profundidad = max(0, profundidad - 1)
            if profundidad == 0 and inicio is not None:
                try:
                    objetos.append(json.loads(texto[inicio : i + 1]))
                except json.JSONDecodeError:
                    pass
                inicio = None
    return objetos


def rescatar_hallazgos_truncados(texto: str) -> dict | None:
    """Cuando el modelo corta el JSON a la mitad de la lista de hallazgos
    (por límite de tokens), esto salva los hallazgos que sí alcanzó a
    escribir completos, en vez de perder toda la pasada."""
    texto = re.sub(r"<think>.*?</think>", "", texto, flags=re.DOTALL)
    idx = texto.find('"hallazgos"')
    if idx == -1:
        return None
    inicio_array = texto.find("[", idx)
    if inicio_array == -1:
        return None
    objetos = _objetos_json_completos(texto[inicio_array + 1 :])
    if not objetos:
        return None
    return {"hallazgos": objetos, "ficha": []}
