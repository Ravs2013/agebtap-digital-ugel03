"""Carga de lo que entrega E-SINAD Sync: todas las filas del portal, por rango de fechas y desde 2023.

Cada entrega trae todo lo que el portal muestra para sus días, así que reemplaza lo guardado de esos días. Las entregas
no se modifican: leerlas otra vez en orden reconstruye el histórico.
"""

import hashlib
import logging
from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass
from datetime import date
from typing import Final, Literal, Protocol

from pydantic import BaseModel, Field, ValidationError, model_validator

from agebatp.datos.postgres import Conexion
from agebatp.expedientes.esinad import DocumentoEmitido, Movimiento, Semana, leer_numero, leer_texto
from agebatp.expedientes.sincronizacion import guardar_expedientes, insertar, tomar_turno
from agebatp.tiempo import semana_iso

_registro = logging.getLogger(__name__)
_PREFIJO: Final = "entregas/"
_FALTANTES_TOLERADOS: Final = 5
_PROPORCION_TOLERADA: Final = 0.1


class Archivo(Protocol):
    @property
    def ruta(self) -> str: ...


class Deposito(Protocol):
    async def listar(self, prefijo: str) -> Sequence[Archivo]: ...

    async def leer(self, ruta: str) -> bytes: ...


class Fila(BaseModel):
    expediente: str
    etapa: str | None = None
    especialista: str | None = None
    persona_id: int | None = None
    tipo_documento: str | None = None
    categoria: str | None = None
    asunto: str | None = None
    asunto_respuesta: str | None = None
    remitente: str | None = None
    destino: str | None = None
    fecha_ingreso: date | None = None
    fecha_derivacion: date | None = None


class Entrega(BaseModel):
    version: Literal[1]
    desde: date
    hasta: date
    filas: list[Fila] = Field(min_length=1)
    carpetas: dict[str, str] = {}

    @model_validator(mode="after")
    def _rango_en_orden(self) -> "Entrega":
        if self.desde > self.hasta:
            raise ValueError("El rango termina antes de empezar")
        return self


@dataclass
class ResultadoHistorico:
    entregas: int = 0
    movimientos: int = 0
    parciales: int = 0
    rechazadas: int = 0


def por_semanas(entrega: Entrega) -> tuple[list[Semana], int]:
    """Reparte las filas en semanas ISO. Devuelve además cuántas no se pudieron ubicar."""
    semanas: dict[str, Semana] = {}
    rechazadas = 0
    for fila in entrega.filas:
        numero, dia = leer_numero(fila.expediente), fila.fecha_derivacion or fila.fecha_ingreso
        fuera = fila.fecha_derivacion and not entrega.desde <= fila.fecha_derivacion <= entrega.hasta
        if numero is None or dia is None or fuera:
            rechazadas += 1
            continue
        identificador = semana_iso(dia)
        semana = semanas.setdefault(identificador, Semana(id=identificador, huella=""))
        remitente, destino = leer_texto(fila.remitente), leer_texto(fila.destino)
        documento, especialista = leer_texto(fila.tipo_documento), leer_texto(fila.especialista)
        semana.anotar(numero, leer_texto(fila.asunto), remitente, fila.fecha_ingreso)
        base = "|".join(
            str(v or "")
            for v in (
                *(fila.expediente, fila.etapa, fila.tipo_documento, fila.fecha_derivacion, fila.fecha_ingreso),
                *(fila.destino, fila.remitente),
            )
        ).upper()
        clave = hashlib.sha256(base.encode()).hexdigest()
        semana.movimientos[clave] = Movimiento(
            clave=clave,
            numero=numero,
            especialista_id=fila.persona_id,
            etapa=leer_texto(fila.etapa),
            tipo_documento=documento,
            fecha_ingreso=fila.fecha_ingreso,
            fecha_derivacion=fila.fecha_derivacion,
            destino=destino,
            oficina_remitente=remitente,
            especialista=especialista,
        )
        if documento is None or fila.categoria is None:
            continue
        previo = semana.documentos.get(documento.upper())
        # El mismo documento sale en varias etapas: se atribuye a la primera persona del equipo que aparece.
        if previo is None or (previo.especialista_id is None and fila.persona_id is not None):
            semana.documentos[documento.upper()] = DocumentoEmitido(
                documento=documento.upper(),
                categoria=fila.categoria,
                numero=numero,
                especialista_id=fila.persona_id,
                asunto=leer_texto(fila.asunto_respuesta),
                fecha_derivacion=fila.fecha_derivacion,
                destino=destino,
                especialista=especialista,
            )
    return list(semanas.values()), rechazadas


async def _guardar(conexion: Conexion, objeto: str, entrega: Entrega) -> ResultadoHistorico:
    semanas, rechazadas = por_semanas(entrega)
    if rechazadas:
        _registro.warning("Filas del portal sin datos suficientes", extra={"objeto": objeto, "rechazadas": rechazadas})
    rango = {"desde": entrega.desde, "hasta": entrega.hasta}
    total = sum(len(s.movimientos) for s in semanas)
    async with conexion.transaction():
        cursor = await conexion.execute(
            "SELECT count(*) AS total FROM movimientos WHERE fecha_derivacion BETWEEN %(desde)s AND %(hasta)s", rango
        )
        previos = (await cursor.fetchone() or {"total": 0})["total"]
        # Una exportación incompleta no debe borrar lo que ya se tenía: se agrega lo nuevo y se avisa.
        parcial = previos - total > max(_FALTANTES_TOLERADOS, previos * _PROPORCION_TOLERADA)
        if parcial:
            _registro.error(
                "Una entrega del portal trae menos filas que las guardadas. No se borró nada",
                extra={"objeto": objeto, "guardadas": previos, "recibidas": total},
            )
        else:
            for tabla in ("movimientos", "documentos_emitidos"):
                await conexion.execute(
                    f"DELETE FROM {tabla} WHERE fecha_derivacion BETWEEN %(desde)s AND %(hasta)s",  # noqa: S608
                    rango,
                )
        await _insertar(conexion, semanas)
        async with conexion.cursor() as varios:
            await varios.executemany(
                """
                INSERT INTO carpetas_expediente (numero, url)
                SELECT %(numero)s, %(url)s WHERE EXISTS (SELECT FROM expedientes WHERE numero = %(numero)s)
                ON CONFLICT (numero) DO UPDATE SET url = EXCLUDED.url, actualizado_en = now()
                WHERE carpetas_expediente.url <> EXCLUDED.url
                """,
                _carpetas(entrega.carpetas),
            )
        await conexion.execute(
            "INSERT INTO entregas_esinad (objeto, desde, hasta, filas, estado) "
            "VALUES (%(objeto)s, %(desde)s, %(hasta)s, %(filas)s, %(estado)s)",
            rango | {"objeto": objeto, "filas": len(entrega.filas), "estado": "parcial" if parcial else "cargada"},
        )
    return ResultadoHistorico(entregas=1, movimientos=total, parciales=int(parcial))


async def _insertar(conexion: Conexion, semanas: Iterable[Semana]) -> None:
    for semana in semanas:
        await guardar_expedientes(conexion, semana)
        await conexion.execute(
            "INSERT INTO semanas_esinad (semana, huella, movimientos, documentos, rechazados) VALUES (%s, '', 0, 0, 0) "
            "ON CONFLICT (semana) DO UPDATE SET sincronizado_en = now()",
            (semana.id,),
        )
        await insertar(conexion, semana, "portal")


def _carpetas(carpetas: dict[str, str]) -> list[dict[str, str]]:
    return [
        {"numero": numero, "url": url}
        for crudo, url in carpetas.items()
        if (numero := leer_numero(crudo)) and url.startswith("https://")
    ]


async def cargar_historico(conexion: Conexion, deposito: Deposito, *, desde_cero: bool = False) -> ResultadoHistorico:
    """Carga las entregas que faltan, de la más antigua a la más reciente."""
    resultado = ResultadoHistorico()
    if not await tomar_turno(conexion):
        return resultado
    if desde_cero:
        await conexion.execute("DELETE FROM entregas_esinad")
    cursor = await conexion.execute("SELECT objeto FROM entregas_esinad")
    leidas = {f["objeto"] for f in await cursor.fetchall()}
    rutas = sorted(a.ruta for a in await deposito.listar(_PREFIJO) if a.ruta.endswith(".json"))
    for ruta in rutas:  # el nombre empieza con el momento de la entrega
        if ruta in leidas:
            continue
        try:
            entrega = Entrega.model_validate_json(await deposito.leer(ruta))
        except ValidationError as error:
            _registro.error("Entrega del portal ilegible", extra={"objeto": ruta, "errores": error.error_count()})
            await conexion.execute("INSERT INTO entregas_esinad (objeto, estado) VALUES (%s, 'rechazada')", (ruta,))
            resultado.rechazadas += 1
            continue
        parte = await _guardar(conexion, ruta, entrega)
        for campo, valor in asdict(parte).items():
            setattr(resultado, campo, getattr(resultado, campo) + valor)
    return resultado
