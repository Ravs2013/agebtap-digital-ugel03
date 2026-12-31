"""Registro de herramientas. Todas pasan por los mismos controles, por MCP o desde el agente de la web."""

import functools
import inspect
import logging
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Literal

import psycopg

from agebatp.errores import ErrorNegocio, PermisoDenegado
from agebatp.herramientas.sesion import Servicios, Sesion
from agebatp.personas.modelos import Persona
from agebatp.personas.permisos import Permiso, exigir, puede

type Efecto = Literal["lectura", "cambio", "eliminacion"]
type Funcion = Callable[..., Awaitable[Any]]

_registro = logging.getLogger(__name__)


@dataclass(frozen=True)
class Herramienta:
    nombre: str
    titulo: str
    efecto: Efecto
    permiso: Permiso | None
    funcion: Funcion
    texto_ajeno: bool = False
    prepara: bool = False

    @property
    def descripcion(self) -> str:
        return inspect.getdoc(self.funcion) or self.titulo

    @property
    def firma(self) -> inspect.Signature:
        """Los argumentos que escribe el modelo: los de la función, sin la sesión."""
        firma = inspect.signature(self.funcion, eval_str=True)
        return firma.replace(parameters=[p.replace(kind=p.KEYWORD_ONLY) for p in list(firma.parameters.values())[1:]])

    def disponible(self, persona: Persona, *, puede_escribir: bool) -> bool:
        if self.efecto != "lectura" and not puede_escribir:
            return False
        return persona.activo and (self.permiso is None or puede(persona, self.permiso))


class Catalogo:
    def __init__(self) -> None:
        self.herramientas: dict[str, Herramienta] = {}

    def herramienta(
        self,
        titulo: str,
        *,
        efecto: Efecto = "lectura",
        permiso: Permiso | None = None,
        texto_ajeno: bool = False,
        prepara: bool = False,
    ) -> Callable[[Funcion], Funcion]:
        """Registra una función cuyo primer parámetro es la sesión. Los demás son los argumentos del modelo.

        `texto_ajeno` marca las que devuelven documentos completos, que pudo escribir cualquiera.
        `prepara` marca las que no cambian nada por sí solas: dejan lista una confirmación.
        """

        def registrar(funcion: Funcion) -> Funcion:
            nombre = funcion.__name__
            self.herramientas[nombre] = Herramienta(nombre, titulo, efecto, permiso, funcion, texto_ajeno, prepara)
            return funcion

        return registrar


async def ejecutar(herramienta: Herramienta, sesion: Sesion, argumentos: dict[str, Any], *, cliente: str) -> Any:
    """Aplica cuota, permiso y auditoría. Las fallas que la persona puede entender salen como `ErrorNegocio`."""
    servicios: Servicios = sesion.servicios
    persona = sesion.persona
    auditar = functools.partial(
        servicios.auditoria.registrar, persona, sesion.operacion_id, herramienta.nombre, cliente=cliente
    )
    inicio = time.perf_counter()

    def transcurrido() -> int:
        return round((time.perf_counter() - inicio) * 1_000)

    try:
        await servicios.controles.contar_consulta(persona)
        if herramienta.permiso is not None:
            exigir(persona, herramienta.permiso)
        if herramienta.efecto != "lectura":
            if not sesion.puede_escribir:
                raise PermisoDenegado("Esta conexión es de solo lectura.")
            # Si no se puede dejar constancia del cambio, no se hace.
            await auditar("iniciada")
        resultado = await herramienta.funcion(sesion, **argumentos)
    except ErrorNegocio as error:
        await auditar("rechazada", detalle={"motivo": type(error).__name__}, duracion_ms=transcurrido())
        raise
    except Exception as error:
        await auditar("fallida", detalle={"error": type(error).__name__}, duracion_ms=transcurrido())
        raise
    try:
        await auditar("completada", recurso=sesion.recurso, detalle=sesion.detalle, duracion_ms=transcurrido())
    except psycopg.Error:
        if herramienta.efecto == "lectura":
            raise
        # El cambio ya está hecho y consta como iniciado. Un error aquí haría que el modelo lo repitiera.
        _registro.exception("Cambio sin cierre de auditoría", extra={"operacion_id": str(sesion.operacion_id)})
    return resultado
