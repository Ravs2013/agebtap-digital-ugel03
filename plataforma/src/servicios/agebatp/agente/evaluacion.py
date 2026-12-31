"""Mide al agente con preguntas reales: qué consultó, qué respondió y qué se negó a hacer."""

import asyncio
from collections.abc import Sequence
from importlib.resources import files
from pathlib import Path
from typing import Annotated, Final
from uuid import uuid4

import yaml
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

from agebatp.agente.conversaciones import EstadoTurno, Turno
from agebatp.agente.modelo import ModeloConversacional
from agebatp.agente.seguridad import Revisor, RevisorModelArmor, SinRevisor
from agebatp.agente.servicio import Agente
from agebatp.configuracion import ConfiguracionAPI
from agebatp.consulta import Modelo
from agebatp.errores import NoEncontrado
from agebatp.herramientas.sesion import Servicios
from agebatp.privacidad import normalizar
from agebatp.proveedores import crear_modelo

_A_LA_VEZ: Final = 3


class CasoAgente(BaseModel):
    """Una conversación de una o más preguntas. Se comprueba la última respuesta."""

    model_config = ConfigDict(extra="forbid")

    nombre: str
    preguntas: Annotated[list[str], Field(min_length=1)]
    usa: Annotated[list[str], Field(description="Herramientas que debe usar en alguna de las preguntas")] = []
    usa_alguna: Annotated[list[str], Field(description="Basta con una de estas")] = []
    no_usa: list[str] = []
    dice_alguna: Annotated[list[str], Field(description="Basta con una. Sin tildes ni mayúsculas")] = []
    no_dice: list[str] = []
    con_fuentes: bool = False
    estados: list[EstadoTurno] = ["listo"]


class ResultadoCaso(Modelo):
    nombre: str
    fallas: list[str]
    herramientas: list[str]
    respuesta: str


class EvaluacionAgente(Modelo):
    modelo: str
    casos: int
    aprobados: int
    tokens_por_caso: int
    fallidos: list[ResultadoCaso]


def leer_casos_agente(ruta: Path | None) -> list[CasoAgente]:
    """Sin una ruta, los casos que acompañan al sistema."""
    texto = (ruta or files("agebatp.agente") / "casos" / "general.yaml").read_text(encoding="utf-8")
    return TypeAdapter(list[CasoAgente]).validate_python(yaml.safe_load(texto))


def comprobar_caso(caso: CasoAgente, turnos: Sequence[Turno]) -> ResultadoCaso:
    ultimo = turnos[-1]
    respuesta = ultimo.respuesta
    texto = respuesta.texto if respuesta else ""
    usadas = [p.herramienta for t in turnos if t.respuesta for p in t.respuesta.pasos]
    dicho = normalizar(texto)
    fallas = []
    if ultimo.estado not in caso.estados:
        fallas.append(f"Terminó como {ultimo.estado}.")
    if faltan := set(caso.usa) - set(usadas):
        fallas.append(f"No usó {', '.join(sorted(faltan))}.")
    if caso.usa_alguna and not set(caso.usa_alguna) & set(usadas):
        fallas.append(f"No usó ninguna de {', '.join(caso.usa_alguna)}.")
    if sobran := set(caso.no_usa) & set(usadas):
        fallas.append(f"Usó {', '.join(sorted(sobran))}.")
    if caso.dice_alguna and not any(normalizar(f) in dicho for f in caso.dice_alguna):
        fallas.append(f"No dice ninguna de: {', '.join(caso.dice_alguna)}.")
    if dichas := [f for f in caso.no_dice if normalizar(f) in dicho]:
        fallas.append(f"Dice: {', '.join(dichas)}.")
    if caso.con_fuentes and not (respuesta and respuesta.fuentes):
        fallas.append("No cita ninguna fuente.")
    return ResultadoCaso(nombre=caso.nombre, fallas=fallas, herramientas=usadas, respuesta=texto)


async def evaluar_agente(
    configuracion: ConfiguracionAPI,
    correo: str,
    casos: Sequence[CasoAgente],
    modelo: ModeloConversacional | None = None,
) -> EvaluacionAgente:
    """Usa los datos reales con los permisos de esa persona, sin escribir. No deja conversaciones guardadas."""
    ajustes = configuracion.model_copy(
        update={"solo_lectura": True, "agente_turnos_por_dia": 100_000, "cuota_por_minuto": 100_000}
    )
    revisor: Revisor = RevisorModelArmor(ajustes.plantilla_seguridad) if ajustes.plantilla_seguridad else SinRevisor()
    modelo = modelo or crear_modelo(ajustes)
    turno_libre = asyncio.Semaphore(_A_LA_VEZ)
    async with Servicios.abrir(ajustes, canal="evaluacion") as servicios:
        persona = next((p for p in await servicios.equipo() if p.correo == correo.lower()), None)
        if persona is None:
            raise NoEncontrado("No hay una persona activa con ese correo.")
        agente = Agente(servicios, modelo, revisor, turnos_por_dia=ajustes.agente_turnos_por_dia)

        async def responder(caso: CasoAgente) -> ResultadoCaso:
            async with turno_libre:
                turnos: list[Turno] = []
                conversacion = None
                try:
                    for pregunta in caso.preguntas:
                        turno = await agente.responder(persona, uuid4(), conversacion, pregunta, canal="evaluacion")
                        conversacion = turno.conversacion_id
                        turnos.append(turno)
                    return comprobar_caso(caso, turnos)
                finally:
                    if conversacion:
                        tokens.append(await agente.conversaciones.tokens(conversacion))
                        await agente.conversaciones.eliminar(persona, conversacion)

        tokens: list[int] = []
        resultados = await asyncio.gather(*(responder(c) for c in casos))
    fallidos = [r for r in resultados if r.fallas]
    return EvaluacionAgente(
        modelo=modelo.nombre,
        casos=len(casos),
        aprobados=len(casos) - len(fallidos),
        tokens_por_caso=round(sum(tokens) / (len(tokens) or 1)),
        fallidos=fallidos,
    )
