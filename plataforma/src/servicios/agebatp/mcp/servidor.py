"""Aplicación HTTP del servidor MCP."""

import logging
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager

from mcp.server.auth.settings import AuthSettings
from mcp.server.transport_security import TransportSecuritySettings
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from agebatp import __version__
from agebatp.configuracion import ConfiguracionMCP
from agebatp.herramientas import CATALOGO
from agebatp.herramientas.instrucciones import INSTRUCCIONES
from agebatp.herramientas.sesion import Servicios
from agebatp.mcp.autenticacion import ESCRIBIR, LEER, VerificadorTokens
from agebatp.mcp.publicacion import ServidorAgebatp

_registro = logging.getLogger(__name__)


def crear_servidor(
    configuracion: ConfiguracionMCP, abrir_servicios: Callable[[], AbstractAsyncContextManager[Servicios]]
) -> ServidorAgebatp:
    servidor = ServidorAgebatp(
        CATALOGO,
        abrir_servicios,
        name="agebatp-digital",
        title="AGEBATP Digital",
        version=__version__,
        instructions=INSTRUCCIONES,
        token_verifier=VerificadorTokens(configuracion),
        auth=AuthSettings(
            issuer_url=configuracion.emisor,
            resource_server_url=configuracion.url_publica,
            required_scopes=[LEER],
            scopes_supported=[LEER, ESCRIBIR],
            validate_token_resource=True,
        ),
        subscriptions=False,
    )

    @servidor.custom_route("/salud", methods=["GET"])
    async def salud(_: Request) -> Response:
        return JSONResponse({"estado": "activo", "version": __version__})

    @servidor.custom_route("/listo", methods=["GET"])
    async def listo(_: Request) -> Response:
        """Comprueba la base antes de que la instancia reciba tráfico."""
        try:
            async with servidor.servicios.piscina.connection(timeout=3) as conexion:
                await conexion.execute("SELECT 1 FROM personas LIMIT 1")
        except Exception:
            _registro.exception("La base de datos no responde")
            return JSONResponse({"estado": "sin base de datos"}, status_code=503)
        return JSONResponse({"estado": "listo"})

    return servidor


def crear_aplicacion(
    configuracion: ConfiguracionMCP,
    abrir_servicios: Callable[[], AbstractAsyncContextManager[Servicios]] | None = None,
) -> Starlette:
    servidor = crear_servidor(configuracion, abrir_servicios or (lambda: Servicios.abrir(configuracion)))
    url = configuracion.url_publica
    puerto = "" if url.port in (None, 80, 443) else f":{url.port}"
    return servidor.streamable_http_app(
        streamable_http_path=url.path or "/mcp",
        stateless_http=True,  # los clientes anteriores a 2026-07-28 tampoco dependen de una instancia
        json_response=True,
        max_request_body_size=1024 * 1024,
        transport_security=TransportSecuritySettings(
            allowed_hosts=[f"{url.host}{puerto}"], allowed_origins=configuracion.origenes_permitidos
        ),
    )
