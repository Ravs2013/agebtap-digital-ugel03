"""Rutas del agente de WhatsApp. Solo entra su cuenta de servicio, que ya reconoció y verificó a la persona."""

from typing import Annotated, Final
from uuid import UUID

from fastapi import APIRouter, HTTPException, status
from pydantic import Field

from agebatp.agente.conversaciones import EstadoTurno, FuenteCitada
from agebatp.agente.seguridad import sin_citas
from agebatp.agente.servicio import WHATSAPP
from agebatp.api.contexto import ContextoActual
from agebatp.consulta import Modelo
from agebatp.documentos.busqueda import FiltroDocumentos
from agebatp.documentos.modelos import PUBLICO
from agebatp.tiempo import LIMA

rutas = APIRouter(prefix="/v1/whatsapp", tags=["WhatsApp"])
_HORAS_CONVERSACION: Final = 12  # después, un mensaje empieza otra; los recuerdos se conservan
_FRAGMENTOS: Final = 5


class MensajeWhatsApp(Modelo):
    id: Annotated[UUID, Field(description="Repetirlo devuelve la misma respuesta")]
    uid: Annotated[str, Field(min_length=1, max_length=128, description="Cuenta con la que la persona se verificó")]
    texto: Annotated[str, Field(min_length=1, max_length=12_000, description="Con el texto de los adjuntos")]


class RespuestaWhatsApp(Modelo):
    estado: EstadoTurno
    texto: str
    fuentes: list[str]


class ConsultaPublica(Modelo):
    consulta: Annotated[str, Field(min_length=3, max_length=500)]


class FragmentoPublico(Modelo):
    texto: str
    cita: str


class DocumentosPublicos(Modelo):
    fragmentos: list[FragmentoPublico]
    avisos: list[str]


def _describir(fuente: FuenteCitada) -> str:
    if fuente.documentos:
        return "; ".join(fuente.documentos)
    fecha = f", al {fuente.actualizado_en.astimezone(LIMA):%d/%m/%Y}" if fuente.actualizado_en else ""
    return f"{fuente.sistema or fuente.consulta}{fecha}"


@rutas.post("/mensajes")
async def responder(contexto: ContextoActual, mensaje: MensajeWhatsApp) -> RespuestaWhatsApp:
    """El mismo agente de la web, con los permisos y la memoria de la persona, y sin poder cambiar datos."""
    persona = await contexto.servicios.identificar_web(mensaje.uid)
    if persona is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Esa cuenta no tiene acceso.")
    await contexto.servicios.controles.contar_consulta(persona)
    conversacion = await contexto.agente.conversaciones.en_curso(persona, WHATSAPP, _HORAS_CONVERSACION)
    turno = await contexto.agente.responder(persona, mensaje.id, conversacion, mensaje.texto.strip(), canal=WHATSAPP)
    respuesta = turno.respuesta
    return RespuestaWhatsApp(
        estado=turno.estado,
        texto=sin_citas(respuesta.texto) if respuesta else "",
        fuentes=list(dict.fromkeys(_describir(f) for f in respuesta.fuentes)) if respuesta else [],
    )


@rutas.post("/documentos")
async def buscar_documentos(contexto: ContextoActual, pedido: ConsultaPublica) -> DocumentosPublicos:
    """Para quien escribe sin cuenta: solo los documentos que el área cargó como públicos."""
    resultado = await contexto.servicios.documentos.buscar_con_acceso(
        PUBLICO, pedido.consulta, FiltroDocumentos(), _FRAGMENTOS
    )
    return DocumentosPublicos(
        fragmentos=[FragmentoPublico(texto=f.texto, cita=f.cita) for f in resultado.fragmentos],
        avisos=resultado.avisos,
    )
