"""Aplicaciones HTTP: la que usa la web y la que prepara los informes."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated, Any, Final
from uuid import UUID

from fastapi import Body, FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from agebatp import __version__
from agebatp.api import agente, gestion, whatsapp
from agebatp.api.contexto import Contexto, Dependencias
from agebatp.api.proteccion import Proteccion
from agebatp.configuracion import Configuracion, ConfiguracionAPI
from agebatp.datos.firestore import crear_cliente
from agebatp.datos.postgres import Piscina, abrir_piscina
from agebatp.documentos.google import DepositoGoogle, LectorDocumentAI
from agebatp.errores import Conflicto, CuotaExcedida, ErrorNegocio, NoEncontrado, PermisoDenegado
from agebatp.monitoreo.informes.modelos_google import FichasGemini
from agebatp.monitoreo.informes.servicio import PreparadorInformes

_registro = logging.getLogger(__name__)
_CODIGOS: Final[dict[type[ErrorNegocio], int]] = {
    NoEncontrado: status.HTTP_404_NOT_FOUND,
    PermisoDenegado: status.HTTP_403_FORBIDDEN,
    Conflicto: status.HTTP_409_CONFLICT,
    CuotaExcedida: status.HTTP_429_TOO_MANY_REQUESTS,
}


async def _error_de_negocio(_: Request, error: Exception) -> JSONResponse:
    codigo = _CODIGOS.get(type(error), 422) if isinstance(error, ErrorNegocio) else 500
    return JSONResponse({"detail": str(error)}, status_code=codigo)


async def _error_de_forma(_: Request, error: Exception) -> JSONResponse:
    """Dice qué campo está mal sin repetir lo que se escribió, que puede ser un dato personal."""
    errores = error.errors() if isinstance(error, RequestValidationError) else []
    campos = [{"campo": ".".join(map(str, e["loc"][1:])), "motivo": e["msg"]} for e in errores]
    return JSONResponse({"detail": "Hay datos por corregir.", "campos": campos}, status_code=422)


def _publicar_estado(aplicacion: FastAPI, piscina: Any) -> None:
    @aplicacion.get("/salud", include_in_schema=False)
    async def salud() -> dict[str, str]:
        return {"estado": "activo", "version": __version__}

    @aplicacion.get("/listo", include_in_schema=False)
    async def listo() -> JSONResponse:
        try:
            abierta: Piscina = piscina()
            async with abierta.connection(timeout=3) as conexion:
                await conexion.execute("SELECT 1 FROM personas LIMIT 1")
        except Exception:
            _registro.exception("La base de datos no responde")
            return JSONResponse({"estado": "sin base de datos"}, status_code=503)
        return JSONResponse({"estado": "listo"})


def crear_api(configuracion: ConfiguracionAPI, dependencias: Dependencias | None = None) -> FastAPI:
    @asynccontextmanager
    async def ciclo(aplicacion: FastAPI) -> AsyncIterator[None]:
        async with Contexto.abrir(configuracion, dependencias or Dependencias()) as contexto:
            aplicacion.state.contexto = contexto
            yield

    local = configuracion.entorno == "local"
    aplicacion = FastAPI(
        title="AGEBATP Digital",
        version=__version__,
        description="API de la web: agente, avisos, informes de monitoreo, personal y reclamos.",
        lifespan=ciclo,
        docs_url="/docs" if local else None,
        redoc_url=None,
        openapi_url="/openapi.json" if local else None,
    )
    aplicacion.add_exception_handler(ErrorNegocio, _error_de_negocio)
    aplicacion.add_exception_handler(RequestValidationError, _error_de_forma)

    aplicacion.add_middleware(Proteccion)
    aplicacion.add_middleware(
        CORSMiddleware,
        allow_origins=configuracion.origenes_permitidos,
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
        max_age=3_600,
    )
    aplicacion.include_router(agente.rutas)
    aplicacion.include_router(gestion.rutas)
    aplicacion.include_router(whatsapp.rutas)
    _publicar_estado(aplicacion, lambda: aplicacion.state.contexto.servicios.piscina)
    return aplicacion


@asynccontextmanager
async def abrir_preparador(configuracion: Configuracion) -> AsyncIterator[tuple[PreparadorInformes, Piscina]]:
    c = configuracion
    if not c.deposito_informes:
        raise ValueError("Falta AGEBATP_DEPOSITO_INFORMES, el bucket con las fichas")
    optico = (
        LectorDocumentAI(c.proyecto_google, c.region_ocr, c.procesador_ocr, c.version_ocr) if c.procesador_ocr else None
    )
    modelo = FichasGemini(c)
    cliente = crear_cliente(c)
    try:
        async with abrir_piscina(c) as piscina:
            almacen = DepositoGoogle(c.proyecto_google, c.deposito_informes)
            yield PreparadorInformes(piscina, cliente, almacen, modelo, modelo, optico), piscina
    finally:
        cliente.close()


def crear_servicio_informes(configuracion: Configuracion) -> FastAPI:
    """Solo lo llama la cola de Cloud Tasks: Cloud Run rechaza a cualquier otra identidad."""

    @asynccontextmanager
    async def ciclo(aplicacion: FastAPI) -> AsyncIterator[None]:
        async with abrir_preparador(configuracion) as (preparador, piscina):
            aplicacion.state.preparador, aplicacion.state.piscina = preparador, piscina
            yield

    aplicacion = FastAPI(lifespan=ciclo, docs_url=None, redoc_url=None, openapi_url=None)

    @aplicacion.post("/preparar", status_code=status.HTTP_204_NO_CONTENT)
    async def preparar(preparacion: Annotated[UUID, Body(embed=True)]) -> None:
        await aplicacion.state.preparador.preparar(preparacion)

    aplicacion.add_exception_handler(ErrorNegocio, _error_de_negocio)
    _publicar_estado(aplicacion, lambda: aplicacion.state.piscina)
    return aplicacion
