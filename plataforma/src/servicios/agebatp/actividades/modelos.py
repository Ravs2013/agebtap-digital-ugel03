"""Una actividad y su traducción desde y hacia el documento que usa la web actual."""

import re
from collections.abc import Mapping, Sequence
from datetime import date, datetime
from enum import StrEnum
from typing import Annotated, Any, Final

from pydantic import Field

from agebatp.consulta import Modelo
from agebatp.privacidad import depurar, normalizar
from agebatp.tiempo import leer_fecha


class TipoActividad(StrEnum):
    ESTRATEGICA = "estrategica"
    REUNION = "reunion"
    ASISTENCIA_TECNICA = "asistencia_tecnica"
    MONITOREO = "monitoreo"
    GESTION = "gestion"


class Prioridad(StrEnum):
    ALTA = "alta"
    MEDIA = "media"
    BAJA = "baja"


class Estado(StrEnum):
    PENDIENTE = "pendiente"
    EN_PROCESO = "en_proceso"
    COMPLETADO = "completado"
    CANCELADO = "cancelado"


# El servidor MCP anterior escribió variantes que la web no cuenta.
_ESTADOS_ANTERIORES: Final = {
    "completada": Estado.COMPLETADO,
    "cancelada": Estado.CANCELADO,
}
_ACCIONES_SIN_LISTA: Final = 4  # la web divide el avance entre cuatro cuando no hay acciones


class Accion(Modelo):
    numero: Annotated[int, Field(description="Posición de la acción, desde 1")]
    texto: str
    hecha: bool


class Asignado(Modelo):
    especialista_id: int
    nombre: str | None


class ResumenActividad(Modelo):
    id: str
    titulo: str
    tipo: str
    fecha_inicio: date | None
    fecha_fin: date | None
    horario: str | None
    lugar: str | None
    prioridad: str
    estado: Estado
    avance: Annotated[int, Field(description="Porcentaje de 0 a 100")]
    atrasada: Annotated[bool, Field(description="La fecha de fin ya pasó y no está completada ni cancelada")]
    asignados: list[Asignado]


class DetalleActividad(ResumenActividad):
    descripcion: str | None
    acciones: list[Accion]
    evidencias: list[str]
    creada_por: str | None
    actualizada_en: datetime | None


def estado_por_avance(avance: int) -> Estado:
    if avance >= 100:
        return Estado.COMPLETADO
    return Estado.EN_PROCESO if avance > 0 else Estado.PENDIENTE


def calcular_avance(acciones_hechas: int, evidencias: int, total_acciones: int) -> int:
    """Misma fórmula que la web: cuenta la lista de acciones o las evidencias, lo que sea mayor."""
    logrado = max(acciones_hechas, evidencias)
    return min(100, int(logrado / (total_acciones or _ACCIONES_SIN_LISTA) * 100 + 0.5))


def _avance(datos: Mapping[str, Any]) -> int:
    for campo in ("progreso", "progress"):
        valor = datos.get(campo)
        if isinstance(valor, int | float):
            return max(0, min(100, round(valor)))
    return 0


def leer_estado(datos: Mapping[str, Any]) -> Estado:
    guardado = str(datos.get("estado") or datos.get("status") or "").strip().lower()
    if guardado in _ESTADOS_ANTERIORES:
        return _ESTADOS_ANTERIORES[guardado]
    if guardado in set(Estado):
        return Estado(guardado)
    return estado_por_avance(_avance(datos))


def leer_asignados(datos: Mapping[str, Any]) -> list[int]:
    valores = datos.get("assigned")
    if not isinstance(valores, list):
        valores = datos.get("asignados") or []
    return [int(v) for v in valores if str(v).isdigit()]


def leer_acciones(datos: Mapping[str, Any]) -> list[Accion]:
    textos = datos.get("actions") or []
    marcas = datos.get("checklist")
    marcas = marcas if isinstance(marcas, dict) else {}
    return [Accion(numero=i + 1, texto=str(texto), hecha=bool(marcas.get(str(i)))) for i, texto in enumerate(textos)]


def leer_resumen(
    identificador: str, datos: Mapping[str, Any], nombres: Mapping[int, str], hoy: date
) -> ResumenActividad:
    inicio = leer_fecha(datos.get("date"))
    fin = leer_fecha(datos.get("endDate")) or inicio
    estado = leer_estado(datos)
    return ResumenActividad(
        id=identificador,
        titulo=str(datos.get("title") or "Sin título"),
        tipo=str(datos.get("type") or datos.get("tipo") or "sin tipo"),
        fecha_inicio=inicio,
        fecha_fin=fin,
        horario=datos.get("time") or None,
        lugar=datos.get("location") or None,
        prioridad=str(datos.get("priority") or datos.get("prioridad") or Prioridad.MEDIA),
        estado=estado,
        avance=_avance(datos),
        atrasada=fin is not None and fin < hoy and estado not in {Estado.COMPLETADO, Estado.CANCELADO},
        asignados=[Asignado(especialista_id=i, nombre=nombres.get(i)) for i in leer_asignados(datos)],
    )


def leer_detalle(
    identificador: str,
    datos: Mapping[str, Any],
    evidencias: Sequence[Mapping[str, Any]],
    nombres: Mapping[int, str],
    hoy: date,
) -> DetalleActividad:
    actualizada = datos.get("updatedAt")
    return DetalleActividad(
        **leer_resumen(identificador, datos, nombres, hoy).model_dump(),
        descripcion=depurar(datos.get("description") or datos.get("observaciones")),
        acciones=leer_acciones(datos),
        evidencias=[str(e.get("name") or "Evidencia") for e in evidencias],
        creada_por=datos.get("created_by") or datos.get("creadoPor") or None,
        actualizada_en=actualizada if isinstance(actualizada, datetime) else None,
    )


def separar_horario(horario: str) -> tuple[str, str]:
    horas = re.findall(r"\d{1,2}:\d{2}", horario)
    return (horas[0] if horas else "", horas[1] if len(horas) > 1 else "")


def conservar_marcas(anteriores: Sequence[Accion], nuevas: Sequence[str]) -> dict[str, bool]:
    """Al cambiar la lista de acciones, lo ya hecho sigue hecho aunque cambie de posición."""
    hechas = {normalizar(accion.texto) for accion in anteriores if accion.hecha}
    return {str(i): True for i, texto in enumerate(nuevas) if normalizar(texto) in hechas}
