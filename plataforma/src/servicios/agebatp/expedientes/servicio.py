"""Consultas de expedientes y seguimiento propio del área."""

from datetime import date, datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import Field

from agebatp.consulta import Fuente, Modelo, Pagina
from agebatp.datos.postgres import Conexion, Piscina
from agebatp.errores import ErrorNegocio, NoEncontrado
from agebatp.personas.modelos import Persona
from agebatp.privacidad import depurar, normalizar
from agebatp.tiempo import hoy_lima

type Situacion = Literal["en_tramite", "archivado"]
type Seguimiento = Literal["pendiente", "en_atencion", "atendido"]

_ACLARACION = (
    "La situación sale del último movimiento de E-SINAD; el seguimiento lo registra el área. "
    "`dias_desde_ingreso` son días calendario. Para saber cuáles están vencidos usa consultar_indicador."
)


class ResumenExpediente(Modelo):
    numero: str
    asunto: str | None
    remitente: str | None
    fecha_ingreso: date | None
    dias_desde_ingreso: Annotated[int | None, Field(description="Días calendario desde el ingreso")]
    situacion: Situacion
    ultima_derivacion: date | None
    ultimo_destino: str | None
    ultimo_especialista: str | None
    seguimiento: Seguimiento | None
    responsable: str | None


class ResultadoExpedientes(Modelo):
    fuente: Fuente
    aclaracion: str = _ACLARACION
    ultima_semana_cargada: str | None
    incluye_historico: Annotated[bool, Field(description="Si se buscó también en los expedientes de años anteriores")]
    por_situacion: dict[str, int]
    expedientes: Pagina[ResumenExpediente]


class MovimientoExpediente(Modelo):
    semana: str
    fecha_derivacion: date | None
    etapa: str | None
    tipo_documento: str | None
    destino: str | None
    oficina_remitente: str | None
    especialista: str | None


class DocumentoExpediente(Modelo):
    documento: str
    categoria: str
    asunto: str | None
    fecha_derivacion: date | None
    destino: str | None
    especialista: str | None


class DetalleExpediente(ResumenExpediente):
    aclaracion: str = _ACLARACION
    nota: str | None
    seguimiento_en: datetime | None
    carpeta_disponible: Annotated[bool, Field(description="Tiene documentos en Drive, que se abren desde la web")]
    movimientos: list[MovimientoExpediente]
    documentos: list[DocumentoExpediente]


_RESUMEN = """
    SELECT e.numero, e.asunto, e.remitente, e.fecha_ingreso, %(hoy)s::date - e.fecha_ingreso AS dias_desde_ingreso,
           e.situacion, e.ultima_derivacion, e.ultimo_destino,
           COALESCE(u.nombre, e.ultimo_especialista) AS ultimo_especialista, e.seguimiento,
           r.nombre AS responsable, e.nota, e.seguimiento_en,
           EXISTS (SELECT FROM carpetas_expediente c WHERE c.numero = e.numero) AS carpeta_disponible
    FROM expedientes_actuales e
    LEFT JOIN personas u ON u.especialista_id = e.ultimo_especialista_id
    LEFT JOIN personas r ON r.id = e.responsable_id
"""
_FILTRO = """
    WHERE (%(con_historico)s OR NOT e.historico)
      AND (%(texto)s::text IS NULL OR e.texto_busqueda LIKE %(texto)s)
      AND (%(situacion)s::text IS NULL OR e.situacion = %(situacion)s)
      AND (%(seguimiento)s::text IS NULL OR e.seguimiento = %(seguimiento)s)
      AND (%(especialista)s::integer IS NULL
           OR COALESCE(r.especialista_id, e.ultimo_especialista_id) = %(especialista)s)
      AND (%(inicio)s::date IS NULL OR e.fecha_ingreso >= %(inicio)s)
      AND (%(fin)s::date IS NULL OR e.fecha_ingreso <= %(fin)s)
      AND (%(dias)s::integer IS NULL OR %(hoy)s::date - e.fecha_ingreso >= %(dias)s)
"""


def _patron(texto: str | None) -> str | None:
    if not texto or not (limpio := normalizar(texto)):
        return None
    escapado = limpio.replace("\\", r"\\").replace("%", r"\%").replace("_", r"\_")
    return f"%{escapado}%"


def _resumen(fila: dict[str, Any]) -> ResumenExpediente:
    return ResumenExpediente.model_validate({c: depurar(v) if c == "asunto" else v for c, v in fila.items()})


class ServicioExpedientes:
    def __init__(self, piscina: Piscina) -> None:
        self._piscina = piscina

    async def buscar(
        self,
        *,
        texto: str | None = None,
        situacion: Situacion | None = None,
        seguimiento: Seguimiento | None = None,
        especialista_id: int | None = None,
        ingreso_inicio: date | None = None,
        ingreso_fin: date | None = None,
        dias_minimos: int | None = None,
        desde: int = 0,
        limite: int = 25,
    ) -> ResultadoExpedientes:
        parametros = {
            "hoy": hoy_lima(),
            "texto": _patron(texto),
            "situacion": situacion,
            "seguimiento": seguimiento,
            "especialista": especialista_id,
            "inicio": ingreso_inicio,
            "fin": ingreso_fin,
            "dias": dias_minimos,
            "desde": desde,
            "limite": limite,
        }
        # Lo de años anteriores no es trabajo pendiente: aparece cuando se busca por texto o por fecha de ingreso.
        con_historico = bool(parametros["texto"] or ingreso_inicio or ingreso_fin)
        parametros["con_historico"] = con_historico
        filtradas = f"{_RESUMEN} {_FILTRO}"
        async with self._piscina.connection() as conexion:
            cursor = await conexion.execute(
                f"SELECT situacion, count(*) AS total FROM ({filtradas}) f GROUP BY situacion",  # noqa: S608
                parametros,
            )
            conteos = {fila["situacion"]: fila["total"] for fila in await cursor.fetchall()}
            cursor = await conexion.execute(
                f"{filtradas} ORDER BY e.fecha_ingreso DESC NULLS LAST, e.numero LIMIT %(limite)s OFFSET %(desde)s",
                parametros,
            )
            filas = await cursor.fetchall()
            cursor = await conexion.execute(
                "SELECT max(sincronizado_en) AS fecha, max(semana) AS semana FROM semanas_esinad"
            )
            carga = await cursor.fetchone() or {}
        return ResultadoExpedientes(
            fuente=Fuente(
                sistema="E-SINAD",
                origen="PostgreSQL/expedientes_actuales",
                actualizado_en=carga.get("fecha"),
            ),
            ultima_semana_cargada=carga.get("semana"),
            incluye_historico=con_historico,
            por_situacion=conteos,
            expedientes=Pagina[ResumenExpediente].crear([_resumen(f) for f in filas], sum(conteos.values()), desde),
        )

    async def obtener(self, numero: str) -> DetalleExpediente:
        numero = numero.strip().upper()
        async with self._piscina.connection() as conexion:
            cursor = await conexion.execute(
                f"{_RESUMEN} WHERE e.numero = %(numero)s", {"hoy": hoy_lima(), "numero": numero}
            )
            fila = await cursor.fetchone()
            if fila is None:
                raise NoEncontrado(f"No existe el expediente {numero} en las semanas cargadas de E-SINAD.")
            return DetalleExpediente(
                **_resumen(fila).model_dump(),
                nota=fila["nota"],
                seguimiento_en=fila["seguimiento_en"],
                carpeta_disponible=fila["carpeta_disponible"],
                movimientos=await self._movimientos(conexion, numero),
                documentos=await self._documentos(conexion, numero),
            )

    async def carpeta(self, numero: str) -> str:
        """Enlace a la carpeta con los documentos. Solo para la web: el agente nunca lo recibe."""
        async with self._piscina.connection() as conexion:
            cursor = await conexion.execute(
                "SELECT url FROM carpetas_expediente WHERE numero = %s", (numero.strip().upper(),)
            )
            fila = await cursor.fetchone()
        if fila is None:
            raise NoEncontrado("Ese expediente todavía no tiene una carpeta con documentos.")
        return str(fila["url"])

    async def dar_seguimiento(
        self,
        persona: Persona,
        numero: str,
        *,
        estado: Seguimiento | None,
        responsable: UUID | None,
        nota: str | None,
    ) -> tuple[DetalleExpediente, dict[str, tuple[Any, Any]]]:
        """Guarda el seguimiento sin tocar lo que viene de E-SINAD."""
        if estado is None and responsable is None and nota is None:
            raise ErrorNegocio("Indica el estado, la persona responsable o una nota.")
        numero = numero.strip().upper()
        async with self._piscina.connection() as conexion, conexion.transaction():
            cursor = await conexion.execute("SELECT 1 FROM expedientes WHERE numero = %s", (numero,))
            if await cursor.fetchone() is None:
                raise NoEncontrado(f"No existe el expediente {numero} en las semanas cargadas de E-SINAD.")
            await conexion.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (numero,))
            cursor = await conexion.execute(
                "SELECT estado, responsable_id::text, nota FROM seguimientos WHERE numero = %s", (numero,)
            )
            previo = await cursor.fetchone() or {"estado": None, "responsable_id": None, "nota": None}
            nuevo = {
                "estado": estado or previo["estado"] or "pendiente",
                "responsable_id": str(responsable) if responsable else previo["responsable_id"],
                "nota": nota if nota is not None else previo["nota"],
            }
            await conexion.execute(
                """
                INSERT INTO seguimientos (numero, estado, responsable_id, nota, actualizado_por)
                VALUES (%(numero)s, %(estado)s, %(responsable_id)s, %(nota)s, %(persona)s)
                ON CONFLICT (numero) DO UPDATE SET
                    estado = EXCLUDED.estado, responsable_id = EXCLUDED.responsable_id, nota = EXCLUDED.nota,
                    actualizado_por = EXCLUDED.actualizado_por, actualizado_en = now()
                """,
                nuevo | {"numero": numero, "persona": persona.id},
            )
        cambios = {campo: (previo[campo], valor) for campo, valor in nuevo.items() if previo[campo] != valor}
        return await self.obtener(numero), cambios

    @staticmethod
    async def _movimientos(conexion: Conexion, numero: str) -> list[MovimientoExpediente]:
        cursor = await conexion.execute(
            """
            SELECT m.semana, m.fecha_derivacion, m.etapa, m.tipo_documento, m.destino, m.oficina_remitente,
                   COALESCE(p.nombre, m.especialista) AS especialista
            FROM movimientos m LEFT JOIN personas p ON p.especialista_id = m.especialista_id
            WHERE m.numero = %s ORDER BY m.fecha_derivacion NULLS FIRST, m.semana, m.id
            """,
            (numero,),
        )
        return [MovimientoExpediente.model_validate(fila) for fila in await cursor.fetchall()]

    @staticmethod
    async def _documentos(conexion: Conexion, numero: str) -> list[DocumentoExpediente]:
        cursor = await conexion.execute(
            """
            SELECT d.documento, d.categoria, d.asunto, d.fecha_derivacion, d.destino,
                   COALESCE(p.nombre, d.especialista) AS especialista
            FROM documentos_emitidos d LEFT JOIN personas p ON p.especialista_id = d.especialista_id
            WHERE d.numero = %s ORDER BY d.fecha_derivacion NULLS FIRST, d.id
            """,
            (numero,),
        )
        return [
            DocumentoExpediente.model_validate(fila | {"asunto": depurar(fila["asunto"])})
            for fila in await cursor.fetchall()
        ]
