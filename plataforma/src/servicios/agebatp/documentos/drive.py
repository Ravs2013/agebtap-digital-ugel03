"""Archivos en el Google Drive de una cuenta del área, en carpetas que el sistema crea solo.

Usa el permiso `drive.file`: el sistema ve únicamente lo que él mismo creó, nunca el resto del Drive.
"""

import asyncio
import base64
import hashlib
import json
import os
import re
from collections.abc import Sequence
from datetime import date
from pathlib import Path
from typing import Any, Final
from urllib.parse import parse_qs, urlsplit

import google.auth
from google.auth.transport.requests import AuthorizedSession
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from pydantic import SecretStr

from agebatp.consulta import Modelo

SECRETO: Final = "agebatp-drive"
_PERMISO: Final = "https://www.googleapis.com/auth/drive.file"
_NUBE: Final = "https://www.googleapis.com/auth/cloud-platform"
_API: Final = "https://www.googleapis.com/drive/v3"
_SUBIDA: Final = "https://www.googleapis.com/upload/drive/v3/files"
_TOKENS: Final = "https://oauth2.googleapis.com/token"
_RETORNO: Final = "http://localhost"
_CARPETA: Final = "application/vnd.google-apps.folder"
_MARCA: Final = "agebatp"
_ESPERA: Final = 30
_ESPERA_SUBIDA: Final = 300
_MESES: Final = (
    "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
    "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre",
)  # fmt: skip


class AccesoDrive(Modelo):
    """Lo que guarda Secret Manager después de que la dueña de la cuenta autoriza."""

    cliente_id: str
    cliente_secreto: SecretStr
    token_de_renovacion: SecretStr


class ArchivoDrive(Modelo):
    id: str
    enlace: str


class CopiaDistinta(Exception):
    """Lo que quedó en Drive no es igual al original."""


def nombre_seguro(texto: str, maximo: int = 100) -> str:
    limpio = " ".join(re.sub(r'[\\/:*?"<>|#%\x00-\x1f]', " ", texto).split())
    return limpio[:maximo].strip(" .") or "Sin nombre"


def carpeta_de_mes(dia: date) -> str:
    return f"{dia.month:02d} - {_MESES[dia.month - 1]}"


class Drive:
    """Repetir una subida no la duplica: cada archivo y cada carpeta llevan una marca que se busca antes de crear.

    Las carpetas se reconocen por esa marca, así que la dueña puede moverlas o cambiarles el nombre. Dos procesos a la
    vez sí podrían crear la misma carpeta: quien usa esta clase debe tomar antes un candado.
    """

    def __init__(self, sesion: Any) -> None:
        self._sesion = sesion
        self._carpetas: dict[tuple[str, ...], str] = {}

    @classmethod
    def abrir(cls, acceso: AccesoDrive) -> "Drive":
        credenciales = Credentials(
            token=None,
            refresh_token=acceso.token_de_renovacion.get_secret_value(),
            client_id=acceso.cliente_id,
            client_secret=acceso.cliente_secreto.get_secret_value(),
            token_uri=_TOKENS,
            scopes=[_PERMISO],
        )
        return cls(AuthorizedSession(credenciales))

    async def cuenta(self) -> str:
        """Correo de la cuenta. También sirve para saber si la autorización sigue vigente."""
        datos = await asyncio.to_thread(self._pedir, "GET", f"{_API}/about", params={"fields": "user(emailAddress)"})
        correo: str = datos["user"]["emailAddress"]
        return correo

    async def guardar(
        self, carpetas: Sequence[str], nombre: str, contenido: bytes, tipo: str, clave: str
    ) -> ArchivoDrive:
        """Vuelve solo cuando Drive confirma que tiene el archivo completo. `clave` lo identifica para siempre."""
        return await asyncio.to_thread(self._guardar, carpetas, nombre, contenido, tipo, clave)

    def _pedir(self, metodo: str, url: str, **opciones: Any) -> dict[str, Any]:
        respuesta = self._sesion.request(metodo, url, **{"timeout": _ESPERA} | opciones)
        respuesta.raise_for_status()
        datos: dict[str, Any] = respuesta.json()
        return datos

    def _buscar(self, marca: str) -> list[dict[str, Any]]:
        filtro = f"appProperties has {{ key='{_MARCA}' and value='{marca}' }} and trashed = false"
        parametros = {"q": filtro, "fields": "files(id,md5Checksum,webViewLink)", "orderBy": "createdTime"}
        encontrados: list[dict[str, Any]] = self._pedir("GET", f"{_API}/files", params=parametros)["files"]
        return encontrados

    def _carpeta(self, ruta: tuple[str, ...]) -> str:
        if not ruta:
            return "root"
        if ruta not in self._carpetas:
            marca = "carpeta:" + hashlib.sha256("/".join(ruta).encode()).hexdigest()[:40]
            encontradas = self._buscar(marca)
            if encontradas:
                self._carpetas[ruta] = encontradas[0]["id"]
            else:
                cuerpo = {
                    "name": ruta[-1],
                    "mimeType": _CARPETA,
                    "parents": [self._carpeta(ruta[:-1])],
                    "appProperties": {_MARCA: marca},
                }
                self._carpetas[ruta] = self._pedir("POST", f"{_API}/files", params={"fields": "id"}, json=cuerpo)["id"]
        return self._carpetas[ruta]

    def _guardar(self, carpetas: Sequence[str], nombre: str, contenido: bytes, tipo: str, clave: str) -> ArchivoDrive:
        esperado = hashlib.md5(contenido, usedforsecurity=False).hexdigest()
        marca = f"archivo:{clave}"
        archivo = next((a for a in self._buscar(marca) if a.get("md5Checksum") == esperado), None)
        if archivo is None:
            cuerpo = {
                "name": nombre_seguro(nombre, 150),
                "parents": [self._carpeta(tuple(nombre_seguro(c) for c in carpetas))],
                "appProperties": {_MARCA: marca},
            }
            inicio = self._sesion.post(
                _SUBIDA,
                params={"uploadType": "resumable", "fields": "id,md5Checksum,webViewLink"},
                json=cuerpo,
                headers={"X-Upload-Content-Type": tipo, "X-Upload-Content-Length": str(len(contenido))},
                timeout=_ESPERA,
            )
            inicio.raise_for_status()
            archivo = self._pedir("PUT", inicio.headers["Location"], data=contenido, timeout=_ESPERA_SUBIDA)
            if archivo.get("md5Checksum") != esperado:
                raise CopiaDistinta("El archivo que quedó en Drive no coincide con el original")
        return ArchivoDrive(id=archivo["id"], enlace=archivo["webViewLink"])


class Autorizacion:
    """Consentimiento de la dueña de la cuenta. Se hace una sola vez, o cuando cambia la cuenta."""

    def __init__(self, cliente_id: str, cliente_secreto: str) -> None:
        self._flujo = Flow.from_client_config(
            {
                "installed": {
                    "client_id": cliente_id,
                    "client_secret": cliente_secreto,
                    "auth_uri": "https://accounts.google.com/o/oauth2/v2/auth",
                    "token_uri": _TOKENS,
                }
            },
            scopes=[_PERMISO],
            redirect_uri=_RETORNO,
            autogenerate_code_verifier=True,
        )
        self.direccion, self._estado = self._flujo.authorization_url(
            access_type="offline", prompt="consent select_account"
        )

    def codigo_de(self, direccion_final: str) -> str:
        parametros = parse_qs(urlsplit(direccion_final.strip()).query)
        if parametros.get("state") != [self._estado]:
            raise ValueError("Esa dirección no corresponde a este pedido. Abre el enlace otra vez")
        if "code" not in parametros:
            raise ValueError("No se dio el permiso")
        return parametros["code"][0]

    def terminar(self, direccion_final: str) -> AccesoDrive:
        self._flujo.fetch_token(code=self.codigo_de(direccion_final))
        c = self._flujo.credentials
        if not c.refresh_token:
            raise ValueError("Google no entregó un permiso duradero. Ejecuta el comando otra vez")
        return AccesoDrive(cliente_id=c.client_id, cliente_secreto=c.client_secret, token_de_renovacion=c.refresh_token)


def _como_json(acceso: AccesoDrive) -> str:
    return json.dumps(
        {
            "cliente_id": acceso.cliente_id,
            "cliente_secreto": acceso.cliente_secreto.get_secret_value(),
            "token_de_renovacion": acceso.token_de_renovacion.get_secret_value(),
        }
    )


def guardar_acceso_en_archivo(ruta: Path, acceso: AccesoDrive) -> None:
    """Para un servidor propio. Solo lo puede leer el usuario del sistema."""
    ruta.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    ruta.unlink(missing_ok=True)
    with os.fdopen(os.open(ruta, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as archivo:
        archivo.write(_como_json(acceso))


def guardar_acceso(proyecto: str, acceso: AccesoDrive) -> None:
    """Lo guarda en Secret Manager sin mostrarlo ni escribirlo en el disco."""
    valor = _como_json(acceso)
    credenciales, _ = google.auth.default(scopes=[_NUBE])
    respuesta = AuthorizedSession(credenciales).post(
        f"https://secretmanager.googleapis.com/v1/projects/{proyecto}/secrets/{SECRETO}:addVersion",
        json={"payload": {"data": base64.b64encode(valor.encode()).decode()}},
        headers={"X-Goog-User-Project": proyecto},
        timeout=_ESPERA,
    )
    respuesta.raise_for_status()
