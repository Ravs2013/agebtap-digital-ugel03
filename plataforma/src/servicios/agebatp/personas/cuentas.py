"""Cuentas con las que se entra a la web, en Firebase Authentication."""

import asyncio
import time
from dataclasses import dataclass
from typing import Any, Final, Protocol

import google.auth
from google.auth.transport.requests import AuthorizedSession

_PERMISO: Final = "https://www.googleapis.com/auth/identitytoolkit"
_ESPERA: Final = 15


@dataclass(frozen=True)
class Cuenta:
    uid: str
    activa: bool


class CuentasWeb(Protocol):
    async def buscar(self, correo: str) -> Cuenta | None: ...
    async def crear(self, correo: str, nombre: str) -> Cuenta: ...
    async def activar(self, uid: str, *, activa: bool) -> None: ...
    async def enviar_enlace_de_clave(self, correo: str) -> None: ...
    async def crear_enlace_de_clave(self, correo: str) -> str: ...


class CuentasFirebase:
    """Las cuentas nacen sin contraseña. Firebase envía a cada persona un enlace para que elija la suya."""

    def __init__(self, proyecto: str) -> None:
        self._url = f"https://identitytoolkit.googleapis.com/v1/projects/{proyecto}/accounts"
        self._proyecto = proyecto
        self._sesion: AuthorizedSession | None = None

    async def _pedir(self, metodo: str, cuerpo: dict[str, Any]) -> dict[str, Any]:
        def pedir() -> dict[str, Any]:
            if self._sesion is None:
                credenciales, _ = google.auth.default(scopes=[_PERMISO])
                self._sesion = AuthorizedSession(credenciales)
            respuesta = self._sesion.post(
                f"{self._url}{metodo}",
                json=cuerpo,
                headers={"X-Goog-User-Project": self._proyecto, "X-Firebase-Locale": "es"},
                timeout=_ESPERA,
            )
            respuesta.raise_for_status()
            contenido: dict[str, Any] = respuesta.json()
            return contenido

        return await asyncio.to_thread(pedir)

    async def buscar(self, correo: str) -> Cuenta | None:
        usuarios = (await self._pedir(":lookup", {"email": [correo]})).get("users") or []
        return Cuenta(usuarios[0]["localId"], not usuarios[0].get("disabled", False)) if usuarios else None

    async def crear(self, correo: str, nombre: str) -> Cuenta:
        return Cuenta((await self._pedir("", {"email": correo, "displayName": nombre}))["localId"], True)

    async def activar(self, uid: str, *, activa: bool) -> None:
        cambios: dict[str, Any] = {"localId": uid, "disableUser": not activa}
        if not activa:
            cambios["validSince"] = str(int(time.time()))  # cierra las sesiones abiertas
        await self._pedir(":update", cambios)

    async def enviar_enlace_de_clave(self, correo: str) -> None:
        await self._pedir(":sendOobCode", {"requestType": "PASSWORD_RESET", "email": correo})

    async def crear_enlace_de_clave(self, correo: str) -> str:
        """El mismo enlace, sin enviar ningún correo."""
        cuerpo = {"requestType": "PASSWORD_RESET", "email": correo, "returnOobLink": True}
        enlace: str = (await self._pedir(":sendOobCode", cuerpo))["oobLink"]
        return enlace
