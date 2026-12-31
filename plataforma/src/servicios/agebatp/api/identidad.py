"""Validación de los tokens que recibe la API: los de cada persona en la web y el del agente de WhatsApp."""

import asyncio
import logging
from typing import Any, Final

import jwt

from agebatp.configuracion import ConfiguracionAPI
from agebatp.mcp.autenticacion import ClavesPublicas

_registro = logging.getLogger(__name__)
_EMISOR: Final = "https://securetoken.google.com/"
_EMISORES_GOOGLE: Final = ["https://accounts.google.com", "accounts.google.com"]
AUDIENCIA_WHATSAPP: Final = "agebatp-whatsapp"


class VerificadorWeb:
    """Acepta solo tokens de este proyecto de Firebase, vigentes y firmados por Google."""

    def __init__(self, configuracion: ConfiguracionAPI) -> None:
        self._proyecto = configuracion.proyecto
        self._claves = ClavesPublicas(str(configuracion.url_claves_web), cache_keys=True, lifespan=3_600, timeout=5)

    async def leer_uid(self, token: str) -> str | None:
        try:
            datos = await asyncio.to_thread(self._leer, token)
        except jwt.PyJWKClientConnectionError:
            _registro.exception("No se pudieron leer las claves de Firebase")
            return None
        except jwt.PyJWTError as error:
            _registro.info("Token rechazado", extra={"motivo": type(error).__name__})
            return None
        return str(datos["sub"]) or None

    def _leer(self, token: str) -> dict[str, Any]:
        datos: dict[str, Any] = jwt.decode(
            token,
            self._claves.get_signing_key_from_jwt(token).key,
            algorithms=["RS256"],
            audience=self._proyecto,
            issuer=f"{_EMISOR}{self._proyecto}",
            leeway=10,
            options={"require": ["exp", "iat", "iss", "aud", "sub", "auth_time"]},
        )
        return datos


class VerificadorWhatsApp:
    """Acepta solo la identidad de Google de la cuenta configurada. Sin cuenta, nadie entra por este canal."""

    def __init__(self, configuracion: ConfiguracionAPI) -> None:
        self._cuenta = configuracion.cuenta_whatsapp
        self._claves = ClavesPublicas(str(configuracion.url_claves_google), cache_keys=True, lifespan=3_600, timeout=5)

    async def es_valido(self, token: str) -> bool:
        if not self._cuenta:
            return False
        try:
            datos = await asyncio.to_thread(self._leer, token)
        except jwt.PyJWKClientConnectionError:
            _registro.exception("No se pudieron leer las claves de Google")
            return False
        except jwt.PyJWTError as error:
            _registro.info("Token rechazado", extra={"motivo": type(error).__name__})
            return False
        return datos.get("email") == self._cuenta and datos.get("email_verified") is True

    def _leer(self, token: str) -> dict[str, Any]:
        datos: dict[str, Any] = jwt.decode(
            token,
            self._claves.get_signing_key_from_jwt(token).key,
            algorithms=["RS256"],
            audience=AUDIENCIA_WHATSAPP,
            issuer=_EMISORES_GOOGLE,
            leeway=10,
            options={"require": ["exp", "iat", "iss", "aud", "sub", "email"]},
        )
        return datos
