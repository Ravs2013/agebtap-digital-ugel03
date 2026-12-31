"""Validación de los tokens que emite el servidor de identidad."""

import asyncio
import logging
import time
from typing import Any, Final

import jwt
from mcp.server.auth.provider import AccessToken, TokenVerifier

from agebatp.configuracion import ConfiguracionMCP

LEER: Final = "agebatp:leer"
ESCRIBIR: Final = "agebatp:escribir"

_ALGORITMOS: Final = ["RS256", "PS256", "ES256"]
_registro = logging.getLogger(__name__)


class ClavesPublicas(jwt.PyJWKClient):
    """Claves públicas del emisor. Un token con una clave desconocida no puede provocar una consulta cada vez."""

    _espera: Final = 30.0
    _ultima: float = -_espera

    def fetch_data(self) -> Any:
        if time.monotonic() - self._ultima < self._espera and self.jwk_set_cache and self.jwk_set_cache.get():
            return self.jwk_set_cache.get()
        self._ultima = time.monotonic()
        return super().fetch_data()


class VerificadorTokens(TokenVerifier):
    """Acepta solo tokens firmados por el emisor, vigentes, para este servidor y con correo verificado."""

    def __init__(self, configuracion: ConfiguracionMCP) -> None:
        self._emisor = str(configuracion.emisor).rstrip("/")
        self._audiencia = configuracion.audiencia
        self._claves = ClavesPublicas(configuracion.direccion_claves, cache_keys=True, lifespan=600, timeout=5)

    async def verify_token(self, token: str) -> AccessToken | None:
        try:
            datos = await asyncio.to_thread(self._leer, token)
        except jwt.PyJWKClientConnectionError:
            _registro.exception("No se pudieron leer las claves del servidor de identidad")
            return None
        except jwt.PyJWTError as error:
            _registro.info("Token rechazado", extra={"motivo": type(error).__name__})
            return None
        if datos.get("email_verified") is not True or not datos.get("email"):
            _registro.info("Token rechazado", extra={"motivo": "correo sin verificar"})
            return None
        return AccessToken(
            token=token,
            client_id=str(datos.get("azp") or datos.get("client_id") or "desconocido"),
            scopes=str(datos.get("scope") or "").split(),
            expires_at=int(datos["exp"]),
            resource=self._audiencia,
            subject=str(datos["sub"]),
            claims={"iss": self._emisor, "email": str(datos["email"])},
        )

    def _leer(self, token: str) -> dict[str, Any]:
        clave = self._claves.get_signing_key_from_jwt(token)
        datos: dict[str, Any] = jwt.decode(
            token,
            clave.key,
            algorithms=_ALGORITMOS,
            audience=self._audiencia,
            issuer=self._emisor,
            leeway=10,
            options={"require": ["exp", "iat", "iss", "aud", "sub"]},
        )
        # Un id_token también lleva firma, pero prueba la identidad ante el cliente, no autoriza a usar el MCP.
        if datos.get("typ") not in (None, "Bearer"):
            raise jwt.InvalidTokenError("No es un token de acceso")
        return datos
