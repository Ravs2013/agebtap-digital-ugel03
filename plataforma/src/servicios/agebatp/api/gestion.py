"""Rutas de avisos, expedientes, informes de monitoreo, personal y reclamos."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, File, Form, Query, Response, UploadFile, status
from pydantic import Field

from agebatp.api.contexto import Contexto, ContextoActual, PersonaActual
from agebatp.avisos.bandeja import BandejaAvisos, Preferencias
from agebatp.consulta import Modelo
from agebatp.errores import ErrorNegocio
from agebatp.monitoreo.fichas import Programa
from agebatp.monitoreo.informes.documento import TIPO
from agebatp.monitoreo.informes.servicio import (
    BYTES_MAXIMOS,
    ArchivoRecibido,
    InformeAprobado,
    Preparacion,
    ServicioInformes,
)
from agebatp.personas.alta import Alta, Integrante, NuevoIntegrante
from agebatp.personas.permisos import MATRIZ, Permiso, exigir
from agebatp.reclamos.servicio import DetalleReclamo, RespuestaReclamo, ResumenReclamo

rutas = APIRouter(prefix="/v1")


class Perfil(Modelo):
    id: UUID
    nombre: str
    correo: str
    rol: str
    especialista_id: int | None
    permisos: list[str]


@rutas.get("/yo", tags=["Persona"])
async def leer_perfil(persona: PersonaActual) -> Perfil:
    """Quién está conectado y qué puede hacer. La web lo usa para mostrar solo lo que corresponde."""
    return Perfil(**persona.model_dump(include=set(Perfil.model_fields)), permisos=sorted(MATRIZ[persona.rol]))


# Avisos


class Lectura(Modelo):
    avisos: Annotated[list[UUID] | None, Field(max_length=200, description="Vacío para marcar todos")] = None


@rutas.get("/avisos", tags=["Avisos"])
async def leer_avisos(
    contexto: ContextoActual,
    persona: PersonaActual,
    solo_sin_leer: bool = False,
    desde: Annotated[int, Query(ge=0)] = 0,
    limite: Annotated[int, Query(ge=1, le=100)] = 20,
) -> BandejaAvisos:
    return await contexto.bandeja.leer(persona, solo_sin_leer=solo_sin_leer, desde=desde, limite=limite)


@rutas.post("/avisos/leidos", tags=["Avisos"], status_code=status.HTTP_204_NO_CONTENT)
async def marcar_leidos(contexto: ContextoActual, persona: PersonaActual, lectura: Lectura) -> None:
    await contexto.bandeja.marcar_leidos(persona, lectura.avisos)


@rutas.get("/avisos/preferencias", tags=["Avisos"])
async def leer_preferencias(contexto: ContextoActual, persona: PersonaActual) -> Preferencias:
    return await contexto.bandeja.preferencias(persona)


@rutas.put("/avisos/preferencias", tags=["Avisos"])
async def guardar_preferencias(
    contexto: ContextoActual, persona: PersonaActual, preferencias: Preferencias
) -> Preferencias:
    """El correo viene activado. WhatsApp solo se usa si la persona lo activa y escribe su número."""
    return await contexto.bandeja.guardar_preferencias(persona, preferencias)


# Expedientes


class Carpeta(Modelo):
    url: str


@rutas.get("/expedientes/{numero}/carpeta", tags=["Expedientes"])
async def leer_carpeta(contexto: ContextoActual, persona: PersonaActual, numero: str) -> Carpeta:
    """Enlace a la carpeta de Drive con los documentos del expediente."""
    exigir(persona, Permiso.EXPEDIENTES_LEER)
    return Carpeta(url=await contexto.servicios.expedientes.carpeta(numero))


# Informes de monitoreo


def _informes(contexto: Contexto) -> ServicioInformes:
    if contexto.informes is None:
        raise ErrorNegocio("La preparación de informes todavía no está configurada en este servidor.")
    return contexto.informes


@rutas.post("/informes/preparaciones", tags=["Informes"], status_code=status.HTTP_202_ACCEPTED)
async def preparar_informe(
    contexto: ContextoActual,
    persona: PersonaActual,
    id: Annotated[UUID, Form(description="Lo genera la web. Repetirlo no prepara otro informe")],
    programa: Annotated[Programa, Form()],
    fichas: Annotated[list[UploadFile], File(description="Una por docente, en PDF, JPG o PNG")],
) -> Preparacion:
    """Recibe las fichas. El borrador se prepara aparte y la persona recibe un aviso cuando está listo."""
    informes = _informes(contexto)
    if sum(f.size or 0 for f in fichas) > BYTES_MAXIMOS:
        raise ErrorNegocio(f"Las fichas pesan más de {BYTES_MAXIMOS // 1024 // 1024} MB en total.")
    archivos = [ArchivoRecibido(f.filename or "ficha", await f.read()) for f in fichas]
    async with contexto.auditar(persona, "preparar_informe", "preparacion", str(id)):
        return await informes.recibir(persona, id, programa, archivos)


@rutas.get("/informes/preparaciones", tags=["Informes"])
async def listar_preparaciones(contexto: ContextoActual, persona: PersonaActual) -> list[Preparacion]:
    return await _informes(contexto).listar(persona)


@rutas.get("/informes/preparaciones/{preparacion_id}", tags=["Informes"])
async def consultar_preparacion(contexto: ContextoActual, persona: PersonaActual, preparacion_id: UUID) -> Preparacion:
    return await _informes(contexto).consultar(persona, preparacion_id)


@rutas.post("/informes/{informe_id}/aprobacion", tags=["Informes"])
async def aprobar_informe(contexto: ContextoActual, persona: PersonaActual, informe_id: str) -> InformeAprobado:
    """La persona revisó el borrador en la web y lo da por bueno. Genera el Word con ese texto."""
    async with contexto.auditar(persona, "aprobar_informe", "informe", informe_id):
        return await _informes(contexto).aprobar(persona, informe_id)


@rutas.get("/informes/{informe_id}/documento", tags=["Informes"], response_class=Response)
async def descargar_informe(contexto: ContextoActual, persona: PersonaActual, informe_id: str) -> Response:
    contenido = await _informes(contexto).descargar(persona, informe_id)
    return Response(
        contenido,
        media_type=TIPO,
        headers={"Content-Disposition": 'attachment; filename="informe.docx"', "Cache-Control": "no-store"},
    )


# Personal


class Enlace(Modelo):
    enviado: bool


@rutas.get("/personal", tags=["Personal"])
async def listar_personal(contexto: ContextoActual, persona: PersonaActual) -> list[Integrante]:
    return await contexto.personal.listar(persona)


@rutas.post("/personal", tags=["Personal"], status_code=status.HTTP_201_CREATED)
async def dar_de_alta(contexto: ContextoActual, persona: PersonaActual, nuevo: NuevoIntegrante) -> Alta:
    """Crea la cuenta y envía un enlace para que la persona elija su contraseña. Nadie más la conoce."""
    async with contexto.auditar(persona, "dar_de_alta", "persona", nuevo.correo.lower()):
        alta = await contexto.personal.dar_de_alta(persona, nuevo)
    contexto.servicios.olvidar_personas()
    return alta


@rutas.post("/personal/{persona_id}/enlace", tags=["Personal"])
async def reenviar_enlace(contexto: ContextoActual, persona: PersonaActual, persona_id: UUID) -> Enlace:
    async with contexto.auditar(persona, "reenviar_enlace", "persona", str(persona_id)):
        return Enlace(enviado=await contexto.personal.reenviar_enlace(persona, persona_id))


class EnlaceDirecto(Modelo):
    enlace: Annotated[str, Field(description="Da acceso a la cuenta: solo se entrega a su dueña o dueño")]


@rutas.post("/personal/{persona_id}/enlace-directo", tags=["Personal"])
async def crear_enlace_directo(contexto: ContextoActual, persona: PersonaActual, persona_id: UUID) -> EnlaceDirecto:
    """El enlace de la contraseña, sin pasar por el correo. Para quien no puede abrir su buzón."""
    async with contexto.auditar(persona, "crear_enlace_directo", "persona", str(persona_id)):
        return EnlaceDirecto(enlace=await contexto.personal.crear_enlace(persona, persona_id))


@rutas.delete("/personal/{persona_id}", tags=["Personal"], status_code=status.HTTP_204_NO_CONTENT)
async def dar_de_baja(contexto: ContextoActual, persona: PersonaActual, persona_id: UUID) -> None:
    """Quita el acceso y cierra las sesiones. Lo que la persona registró se conserva."""
    async with contexto.auditar(persona, "dar_de_baja", "persona", str(persona_id)):
        await contexto.personal.dar_de_baja(persona, persona_id)
    contexto.servicios.olvidar_personas()


# Reclamos


class Asignacion(Modelo):
    responsable_id: UUID


@rutas.get("/reclamos", tags=["Reclamos"])
async def listar_reclamos(
    contexto: ContextoActual, persona: PersonaActual, solo_abiertos: bool = True
) -> list[ResumenReclamo]:
    return await contexto.reclamos.listar(persona, solo_abiertos=solo_abiertos)


@rutas.get("/reclamos/{codigo}", tags=["Reclamos"])
async def leer_reclamo(contexto: ContextoActual, persona: PersonaActual, codigo: str) -> DetalleReclamo:
    return await contexto.reclamos.obtener(persona, codigo)


@rutas.put("/reclamos/{codigo}/responsable", tags=["Reclamos"])
async def asignar_reclamo(
    contexto: ContextoActual, persona: PersonaActual, codigo: str, asignacion: Asignacion
) -> ResumenReclamo:
    async with contexto.auditar(persona, "asignar_reclamo", "reclamo", codigo):
        return await contexto.reclamos.asignar(persona, codigo, asignacion.responsable_id)


@rutas.post("/reclamos/{codigo}/respuesta", tags=["Reclamos"])
async def cerrar_reclamo(
    contexto: ContextoActual, persona: PersonaActual, codigo: str, respuesta: RespuestaReclamo
) -> DetalleReclamo:
    """Registra la respuesta que ya se comunicó a la persona y cierra el reclamo."""
    async with contexto.auditar(persona, "cerrar_reclamo", "reclamo", codigo):
        return await contexto.reclamos.cerrar(persona, codigo, respuesta)
