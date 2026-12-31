"""Controles sobre lo que entra al modelo y lo que sale de él."""

import asyncio
import logging
import re
from collections.abc import Collection
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Final, Literal, Protocol

import google.auth
from google.auth.transport.requests import AuthorizedSession

from agebatp.privacidad import ocultar_dni_sueltos

_registro = logging.getLogger(__name__)
_PERMISO: Final = "https://www.googleapis.com/auth/cloud-platform"
_ESPERA: Final = 5
_TROZO: Final = 6_000  # letras; el filtro de instrucciones ocultas solo revisa un tramo corto por llamada
_TROZOS: Final = 12
_SOLAPE: Final = 300  # para que una instrucción no quede partida entre dos tramos

type Origen = Literal["pregunta", "documento", "respuesta"]


class Revision(StrEnum):
    LIMPIO = "limpio"
    RIESGOSO = "riesgoso"
    SIN_REVISAR = "sin_revisar"


class Revisor(Protocol):
    async def revisar(self, texto: str, origen: Origen) -> Revision: ...


class SinRevisor:
    """Sin el servicio configurado, nada se da por limpio: los cambios esperan la aprobación de la persona."""

    async def revisar(self, texto: str, origen: Origen) -> Revision:
        return Revision.SIN_REVISAR


class RevisorModelArmor:
    """Detecta instrucciones ocultas, enlaces maliciosos y contenido dañino con la plantilla del proyecto."""

    def __init__(self, plantilla: str) -> None:
        region = plantilla.split("/")[3]
        self._url = f"https://modelarmor.{region}.rep.googleapis.com/v1/{plantilla}"
        self._sesion: AuthorizedSession | None = None

    def _pedir(self, texto: str, origen: Origen) -> bool:
        if self._sesion is None:
            credenciales, _ = google.auth.default(scopes=[_PERMISO])
            self._sesion = AuthorizedSession(credenciales)
        metodo, campo = (
            ("sanitizeModelResponse", "modelResponseData")
            if origen == "respuesta"
            else ("sanitizeUserPrompt", "userPromptData")
        )
        respuesta = self._sesion.post(f"{self._url}:{metodo}", json={campo: {"text": texto}}, timeout=_ESPERA)
        respuesta.raise_for_status()
        resultado: dict[str, Any] = respuesta.json()["sanitizationResult"]
        if resultado.get("invocationResult") != "SUCCESS":
            raise RuntimeError("Model Armor no aplicó todos los filtros")
        return bool(resultado["filterMatchState"] == "MATCH_FOUND")

    async def revisar(self, texto: str, origen: Origen) -> Revision:
        trozos = [texto[i : i + _TROZO] for i in range(0, len(texto), _TROZO - _SOLAPE)]
        try:
            hallazgos = await asyncio.gather(
                *(asyncio.to_thread(self._pedir, trozo, origen) for trozo in trozos[:_TROZOS])
            )
        except Exception:
            _registro.exception("No se pudo revisar un texto", extra={"origen": origen})
            return Revision.SIN_REVISAR
        if any(hallazgos):
            _registro.warning("Model Armor marcó un texto", extra={"origen": origen})
            return Revision.RIESGOSO
        return Revision.LIMPIO if len(trozos) <= _TROZOS else Revision.SIN_REVISAR


# Comprobación de la respuesta. El modelo cita cada consulta por su número, como [2].

_CITA: Final = re.compile(r"\[(\d{1,2}(?:\s*,\s*\d{1,2})*)\]")
_ENLACE: Final = re.compile(r"!?\[([^\]\n]*)\]\([^)\s]*\)|<?\bhttps?://\S+", re.IGNORECASE)
_NUMERO: Final = re.compile(r"\d+(?:[.,]\d+)*")
_MILES: Final = re.compile(r"\d{1,3}(?:[.,]\d{3})+")
_ORDEN_DE_LISTA: Final = re.compile(r"^\s*\d{1,2}[.)]\s", re.MULTILINE)


@dataclass(frozen=True)
class Comprobacion:
    citas: frozenset[int]
    citas_falsas: frozenset[int]
    cifras_sin_fuente: tuple[str, ...]
    falta_citar: bool

    @property
    def confiable(self) -> bool:
        return not self.citas_falsas and not self.cifras_sin_fuente

    def corregir(self) -> str:
        """Indicación para que el modelo rehaga su respuesta."""
        partes = []
        if self.citas_falsas:
            partes.append(f"Citaste consultas que no existen: {', '.join(map(str, sorted(self.citas_falsas)))}.")
        if self.cifras_sin_fuente:
            partes.append(f"Estas cifras no aparecen en ninguna consulta: {', '.join(self.cifras_sin_fuente)}.")
        if self.falta_citar:
            partes.append("Falta citar entre corchetes el número de la consulta de donde sale cada dato.")
        return " ".join([*partes, "Reescribe la respuesta solo con datos consultados, o consulta lo que falte."])


def _formas(numero: str) -> set[str]:
    """Maneras de escribir la misma cifra: 1,250 y 1250; 07 y 7; 87,50 y 87.5."""
    formas: set[str] = set()
    if _MILES.fullmatch(numero):
        formas.add(re.sub(r"[.,]", "", numero).lstrip("0") or "0")
    if re.fullmatch(r"\d+[.,]\d+", numero):
        entero, decimal = re.split(r"[.,]", numero)
        formas.add(f"{entero.lstrip('0') or '0'}.{decimal}".rstrip("0").rstrip("."))
    if numero.isdigit():
        formas.add(numero.lstrip("0") or "0")
    return formas or {numero}


def comprobar(respuesta: str, consultas: Collection[int], conocido: str) -> Comprobacion:
    """Las citas deben existir y las cifras deben salir de lo consultado o de lo que escribió la persona.

    Los números de una sola cifra se dejan pasar: casi siempre cuentan elementos que están a la vista.
    """
    citas = {int(n) for grupo in _CITA.findall(respuesta) for n in grupo.split(",")}
    limpio = _ORDEN_DE_LISTA.sub("", _CITA.sub("", respuesta))
    conocidas = {forma for numero in _NUMERO.findall(conocido) for forma in _formas(numero)}
    sin_fuente = [
        numero
        for numero in dict.fromkeys(_NUMERO.findall(limpio))
        if len(numero.lstrip("0")) > 1 and not _formas(numero) & conocidas
    ]
    return Comprobacion(
        citas=frozenset(citas),
        citas_falsas=frozenset(citas - set(consultas)),
        cifras_sin_fuente=tuple(sin_fuente[:10]),
        falta_citar=bool(consultas) and not citas,
    )


def sin_citas(texto: str) -> str:
    return re.sub(rf"[ \t]*{_CITA.pattern}", "", texto)


def limpiar_respuesta(texto: str) -> str:
    """Quita los DNI y los enlaces. Un enlace escrito por el modelo podría llevar datos hacia otro sitio."""
    return ocultar_dni_sueltos(_ENLACE.sub(lambda e: e.group(1) or "", texto)).strip()
