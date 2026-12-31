"""Rutas del agente. La respuesta llega como eventos, para mostrar qué está consultando mientras trabaja."""

import asyncio
import json
import logging
from collections.abc import AsyncIterator
from typing import Annotated, Final
from uuid import UUID

from fastapi import APIRouter, Query, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from agebatp.agente.conversaciones import Paso, RespuestaAgente, ResumenConversacion, Turno
from agebatp.agente.memoria import Recuerdo
from agebatp.api.contexto import ContextoActual, PersonaActual
from agebatp.consulta import Modelo, Pagina
from agebatp.errores import ErrorNegocio

rutas = APIRouter(prefix="/v1/agente", tags=["Agente"])
_registro = logging.getLogger(__name__)
_en_curso: set[asyncio.Task[Turno]] = set()  # sin esta referencia, Python podría descartar una tarea a medias
_LATIDO: Final = 15  # segundos: mantiene abierta la conexión mientras el modelo piensa


class Mensaje(Modelo):
    id: Annotated[UUID, Field(description="Lo genera la web. Repetirlo devuelve la misma respuesta")]
    conversacion_id: Annotated[UUID | None, Field(description="Vacío para empezar otra")] = None
    texto: Annotated[str, Field(min_length=1, max_length=4_000)]


class Valoracion(Modelo):
    util: bool
    comentario: Annotated[str | None, Field(max_length=500)] = None


def _evento(nombre: str, datos: BaseModel | dict[str, str]) -> str:
    texto = datos.model_dump_json() if isinstance(datos, BaseModel) else json.dumps(datos, ensure_ascii=False)
    return f"event: {nombre}\ndata: {texto}\n\n"


@rutas.post(
    "/mensajes",
    response_class=StreamingResponse,
    responses={200: {"content": {"text/event-stream": {}}, "description": "Eventos paso, respuesta y error"}},
)
async def preguntar(contexto: ContextoActual, persona: PersonaActual, mensaje: Mensaje) -> StreamingResponse:
    """Envía `paso` por cada consulta, y termina con `respuesta` (un Turno) o con `error`.

    Si la persona pierde la conexión, el trabajo termina igual y queda en la conversación: cortarlo dejaría cambios a
    medias.
    """

    async def eventos() -> AsyncIterator[str]:
        cola: asyncio.Queue[Paso | None] = asyncio.Queue()
        tarea = asyncio.create_task(
            contexto.agente.responder(
                persona, mensaje.id, mensaje.conversacion_id, mensaje.texto.strip(), avisar=cola.put_nowait
            )
        )
        _en_curso.add(tarea)
        tarea.add_done_callback(_en_curso.discard)
        tarea.add_done_callback(lambda _: cola.put_nowait(None))
        try:
            while True:
                try:
                    paso = await asyncio.wait_for(cola.get(), _LATIDO)
                except TimeoutError:
                    yield ": sigo trabajando\n\n"
                    continue
                if paso is None:
                    break
                yield _evento("paso", paso)
            yield _evento("respuesta", await tarea)
        except ErrorNegocio as error:
            yield _evento("error", {"codigo": type(error).__name__, "mensaje": str(error)})
        except Exception:
            _registro.exception("Falló una respuesta del agente")
            yield _evento("error", {"codigo": "Falla", "mensaje": "Ocurrió una falla. Vuelve a intentarlo."})

    return StreamingResponse(
        eventos(), media_type="text/event-stream", headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"}
    )


@rutas.post("/acciones/{accion_id}")
async def aprobar_accion(contexto: ContextoActual, persona: PersonaActual, accion_id: UUID) -> RespuestaAgente:
    """La persona aprueba un cambio que el agente dejó pendiente. Sirve una sola vez y vence en 10 minutos."""
    return await contexto.agente.aprobar(persona, accion_id)


@rutas.get("/conversaciones")
async def listar_conversaciones(
    contexto: ContextoActual,
    persona: PersonaActual,
    desde: Annotated[int, Query(ge=0)] = 0,
    limite: Annotated[int, Query(ge=1, le=100)] = 30,
) -> Pagina[ResumenConversacion]:
    return await contexto.agente.conversaciones.listar(persona, desde, limite)


@rutas.get("/conversaciones/{conversacion_id}")
async def leer_conversacion(contexto: ContextoActual, persona: PersonaActual, conversacion_id: UUID) -> list[Turno]:
    return list(await contexto.agente.conversaciones.turnos(persona, conversacion_id))


@rutas.delete("/conversaciones/{conversacion_id}", status_code=status.HTTP_204_NO_CONTENT)
async def eliminar_conversacion(contexto: ContextoActual, persona: PersonaActual, conversacion_id: UUID) -> None:
    await contexto.agente.conversaciones.eliminar(persona, conversacion_id)


@rutas.put("/mensajes/{mensaje_id}/valoracion", status_code=status.HTTP_204_NO_CONTENT)
async def valorar(contexto: ContextoActual, persona: PersonaActual, mensaje_id: UUID, valoracion: Valoracion) -> None:
    await contexto.agente.conversaciones.valorar(
        persona, mensaje_id, util=valoracion.util, comentario=valoracion.comentario
    )


@rutas.get("/recuerdos")
async def listar_recuerdos(contexto: ContextoActual, persona: PersonaActual) -> list[Recuerdo]:
    """Lo que el agente recuerda de la persona conectada. Nadie más puede verlo."""
    return await contexto.agente.memoria.listar(persona)


@rutas.delete("/recuerdos/{recuerdo_id}", status_code=status.HTTP_204_NO_CONTENT)
async def olvidar(contexto: ContextoActual, persona: PersonaActual, recuerdo_id: UUID) -> None:
    await contexto.agente.memoria.olvidar(persona, recuerdo_id)


@rutas.delete("/recuerdos", status_code=status.HTTP_204_NO_CONTENT)
async def olvidar_todo(contexto: ContextoActual, persona: PersonaActual) -> None:
    await contexto.agente.memoria.olvidar_todo(persona)
