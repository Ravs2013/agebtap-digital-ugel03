"""Publica el catálogo de herramientas por MCP."""

from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from typing import Any

from mcp.server import MCPServer
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.provider import AccessToken
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import Tool, ToolAnnotations

from agebatp.errores import ErrorNegocio
from agebatp.herramientas.catalogo import Catalogo, Funcion, Herramienta, ejecutar
from agebatp.herramientas.sesion import Servicios, Sesion
from agebatp.mcp.autenticacion import ESCRIBIR
from agebatp.personas.modelos import Persona


def _anotaciones(herramienta: Herramienta) -> ToolAnnotations:
    """Avisan al cliente qué hace la herramienta, para que pida permiso a la persona cuando corresponde."""
    return ToolAnnotations(
        title=herramienta.titulo,
        read_only_hint=herramienta.efecto == "lectura",
        destructive_hint=herramienta.efecto == "eliminacion",
        idempotent_hint=herramienta.efecto == "lectura",
        open_world_hint=False,
    )


def _puede_escribir(token: AccessToken, servicios: Servicios) -> bool:
    return ESCRIBIR in token.scopes and not servicios.configuracion.solo_lectura


async def _identificar(token: AccessToken | None, servicios: Servicios) -> Persona | None:
    if token is None:
        return None
    datos = token.claims or {}
    return await servicios.identificar(str(datos["iss"]), str(token.subject), str(datos["email"]))


class ServidorAgebatp(MCPServer[Servicios]):
    """Muestra a cada persona solo las herramientas que su rol y su conexión permiten."""

    def __init__(
        self,
        catalogo: Catalogo,
        abrir_servicios: Callable[[], AbstractAsyncContextManager[Servicios]],
        **opciones: Any,
    ) -> None:
        self._catalogo = catalogo
        self._servicios: Servicios | None = None
        super().__init__(lifespan=lambda _: self._ciclo(abrir_servicios), **opciones)
        for herramienta in catalogo.herramientas.values():
            self.add_tool(
                self._envolver(herramienta),
                name=herramienta.nombre,
                title=herramienta.titulo,
                description=herramienta.descripcion,
                annotations=_anotaciones(herramienta),
            )

    @property
    def servicios(self) -> Servicios:
        if self._servicios is None:
            raise RuntimeError("El servidor aún no abre sus servicios")
        return self._servicios

    def _ciclo(
        self, abrir_servicios: Callable[[], AbstractAsyncContextManager[Servicios]]
    ) -> AbstractAsyncContextManager[Servicios]:
        @asynccontextmanager
        async def ciclo() -> AsyncIterator[Servicios]:
            async with abrir_servicios() as servicios:
                self._servicios = servicios
                try:
                    yield servicios
                finally:
                    self._servicios = None

        return ciclo()

    async def _llamar(self, herramienta: Herramienta, argumentos: dict[str, Any]) -> Any:
        token = get_access_token()
        persona = await _identificar(token, self.servicios)
        if token is None or persona is None:
            raise ToolError("Tu cuenta no tiene acceso a AGEBATP Digital. Pide a la administración que la active.")
        sesion = Sesion(self.servicios, persona, _puede_escribir(token, self.servicios))
        try:
            return await ejecutar(herramienta, sesion, argumentos, cliente=token.client_id)
        except ErrorNegocio as error:
            raise ToolError(str(error)) from error

    def _envolver(self, herramienta: Herramienta) -> Funcion:
        """Función que el SDK publica: los mismos argumentos y descripción, sin la sesión."""

        async def llamada(**argumentos: Any) -> Any:
            return await self._llamar(herramienta, argumentos)

        firma = herramienta.firma
        llamada.__name__ = herramienta.nombre
        llamada.__annotations__ = {p.name: p.annotation for p in firma.parameters.values()} | {
            "return": firma.return_annotation
        }
        vars(llamada)["__signature__"] = firma
        return llamada

    async def list_tools(self) -> list[Tool]:
        token = get_access_token()
        persona = await _identificar(token, self.servicios)
        if token is None or persona is None:
            return []
        puede_escribir = _puede_escribir(token, self.servicios)
        return [
            definicion
            for definicion in await super().list_tools()
            if self._catalogo.herramientas[definicion.name].disponible(persona, puede_escribir=puede_escribir)
        ]
