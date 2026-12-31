"""Reclamos: quién los atiende y cuándo vencen.

Los datos de quien reclama se quedan en Firestore y solo los ven, en la web, la administración, la jefatura y la persona
responsable. No salen en avisos, registros ni consultas de un modelo, que recibe solo códigos y plazos.
"""

from datetime import date, datetime
from typing import Annotated, Any, Final, Literal
from uuid import UUID

from google.cloud import firestore
from pydantic import Field

from agebatp.avisos.bandeja import NuevoAviso, TipoAviso, crear_avisos
from agebatp.consulta import Modelo
from agebatp.datos.firestore import RECLAMOS, en_transaccion
from agebatp.datos.postgres import Conexion, Piscina
from agebatp.errores import Conflicto, ErrorNegocio, NoEncontrado
from agebatp.personas.modelos import Persona
from agebatp.personas.permisos import Permiso, exigir, puede
from agebatp.semantica.contrato import leer_contratos
from agebatp.tiempo import ahora, leer_fecha

CERRADOS: Final = frozenset({"atendida", "desestimada"})
ENLACE: Final = "/?modulo=reclamos"

_CAMPOS: Final = (
    "SELECT r.codigo, r.tipo, r.registrado_el, r.vence_el, r.cerrado_en, r.responsable_id, p.nombre AS responsable, "
    "r.cerrado_en IS NULL AND r.vence_el < hoy_lima() AS vencido "
    "FROM atenciones_reclamo r LEFT JOIN personas p ON p.id = r.responsable_id"
)


class ResumenReclamo(Modelo):
    codigo: str
    tipo: str | None
    registrado_el: date
    vence_el: Annotated[date | None, Field(description="Vacío si falta registrar los feriados del año")]
    vencido: bool | None
    responsable_id: UUID | None
    responsable: str | None
    cerrado_en: datetime | None


class DetalleReclamo(ResumenReclamo):
    estado: str
    contenido: Annotated[dict[str, Any], Field(description="Lo que escribió la persona, con sus datos de contacto")]


class RespuestaReclamo(Modelo):
    resultado: Literal["atendida", "desestimada"]
    respuesta: Annotated[str, Field(min_length=20, max_length=5_000, description="Lo que se comunicó a la persona")]


def plazo_de_reclamos() -> int:
    """Días hábiles para responder, según la definición oficial del área."""
    return leer_contratos()["reclamo_vencido"].parametros["plazo"]


def _fecha(valor: date | None) -> str:
    return valor.strftime("%d/%m/%Y") if valor else "sin calcular"


async def registrar_nuevos(conexion: Conexion, cliente: firestore.AsyncClient, plazo: int) -> int:
    """Anota los reclamos que todavía no tienen control de plazo y avisa a la administración.

    La primera revisión solo los anota: los antiguos aparecen en el resumen diario de plazos.
    """
    cursor = await conexion.execute(
        "INSERT INTO vigilancias (fuente) VALUES ('reclamos') ON CONFLICT DO NOTHING RETURNING fuente"
    )
    primera_vez = await cursor.fetchone() is not None
    cursor = await conexion.execute("SELECT documento_id, cerrado_en FROM atenciones_reclamo")
    conocidos = {f["documento_id"]: f["cerrado_en"] for f in await cursor.fetchall()}
    cursor = await conexion.execute("SELECT id FROM personas WHERE activo AND rol = 'admin'")
    administracion = [f["id"] for f in await cursor.fetchall()]
    nuevos = 0
    async for documento in cliente.collection(RECLAMOS).stream():
        datos = documento.to_dict() or {}
        registrado = leer_fecha(datos.get("createdAt")) or leer_fecha(datos.get("fecha"))
        cerrado = str(datos.get("estado") or "pendiente") in CERRADOS
        if documento.id in conocidos:
            if cerrado and conocidos[documento.id] is None:
                await conexion.execute(
                    "UPDATE atenciones_reclamo SET cerrado_en = now() WHERE documento_id = %s AND cerrado_en IS NULL",
                    (documento.id,),
                )
            continue
        if registrado is None:
            continue
        async with conexion.transaction():
            cursor = await conexion.execute(
                "INSERT INTO atenciones_reclamo (codigo, documento_id, tipo, registrado_el, vence_el, cerrado_en) "
                "VALUES (%(codigo)s, %(id)s, %(tipo)s, %(dia)s, "
                "CASE WHEN calendario_cubre(%(dia)s::date, %(plazo)s) "
                "THEN sumar_dias_habiles(%(dia)s::date, %(plazo)s) END, "
                "CASE WHEN %(cerrado)s THEN now() END) ON CONFLICT DO NOTHING RETURNING codigo, vence_el",
                {
                    "codigo": str(datos.get("codigo") or documento.id),
                    "id": documento.id,
                    "tipo": str(datos.get("tipo") or "").strip().lower() or None,
                    "dia": registrado,
                    "plazo": plazo,
                    "cerrado": cerrado,
                },
            )
            fila = await cursor.fetchone()
            if fila is None or cerrado or primera_vez:
                continue
            nuevos += 1
            await crear_avisos(
                conexion,
                [
                    NuevoAviso(
                        persona_id=persona,
                        clave=f"reclamo/{fila['codigo']}/nuevo",
                        tipo=TipoAviso.RECLAMO,
                        titulo=f"Reclamo nuevo: {fila['codigo']}",
                        cuerpo=f"Vence el {_fecha(fila['vence_el'])}. Asigna a una persona responsable.",
                        enlace=ENLACE,
                    )
                    for persona in administracion
                ],
            )
    return nuevos


class ServicioReclamos:
    def __init__(self, piscina: Piscina, cliente: firestore.AsyncClient) -> None:
        self._piscina = piscina
        self._cliente = cliente

    async def listar(self, persona: Persona, *, solo_abiertos: bool) -> list[ResumenReclamo]:
        """La administración y la jefatura ven todos. Las demás personas, los que tienen a su cargo."""
        async with self._piscina.connection() as conexion:
            cursor = await conexion.execute(
                f"{_CAMPOS} WHERE (%(todos)s OR r.responsable_id = %(persona)s) "
                "AND (NOT %(abiertos)s OR r.cerrado_en IS NULL) "
                "ORDER BY r.cerrado_en IS NOT NULL, r.vence_el NULLS FIRST, r.codigo LIMIT 500",
                {
                    "todos": puede(persona, Permiso.RECLAMOS_LEER),
                    "persona": persona.id,
                    "abiertos": solo_abiertos,
                },
            )
            return [ResumenReclamo.model_validate(f) for f in await cursor.fetchall()]

    async def _leer(self, conexion: Conexion, persona: Persona, codigo: str) -> tuple[ResumenReclamo, str]:
        cursor = await conexion.execute(
            f"SELECT x.*, a.documento_id FROM ({_CAMPOS}) x JOIN atenciones_reclamo a USING (codigo) "  # noqa: S608
            "WHERE x.codigo = %s",
            (codigo,),
        )
        fila = await cursor.fetchone()
        # Quien no lo tiene a su cargo recibe la misma respuesta que si no existiera.
        if fila is None or not (puede(persona, Permiso.RECLAMOS_LEER) or fila["responsable_id"] == persona.id):
            raise NoEncontrado(f"No existe el reclamo {codigo}.")
        return ResumenReclamo.model_validate(fila), fila["documento_id"]

    async def obtener(self, persona: Persona, codigo: str) -> DetalleReclamo:
        async with self._piscina.connection() as conexion:
            resumen, documento_id = await self._leer(conexion, persona, codigo)
        documento = await self._cliente.collection(RECLAMOS).document(documento_id).get()
        datos = documento.to_dict() or {}
        contenido = {
            c: v.isoformat() if isinstance(v, datetime) else v for c, v in datos.items() if v not in (None, "")
        }
        return DetalleReclamo(
            **resumen.model_dump(), estado=str(datos.get("estado") or "pendiente"), contenido=contenido
        )

    async def asignar(self, persona: Persona, codigo: str, responsable: UUID) -> ResumenReclamo:
        exigir(persona, Permiso.RECLAMOS_ASIGNAR)
        async with self._piscina.connection() as conexion, conexion.transaction():
            actual, _ = await self._leer(conexion, persona, codigo)
            if actual.cerrado_en:
                raise Conflicto("Ese reclamo ya está cerrado.")
            cursor = await conexion.execute(
                "UPDATE atenciones_reclamo SET responsable_id = p.id, asignado_por = %s, asignado_en = now() "
                "FROM personas p WHERE codigo = %s AND p.id = %s AND p.activo AND p.rol <> 'director' "
                "RETURNING asignado_en",
                (persona.id, codigo, responsable),
            )
            fila = await cursor.fetchone()
            if fila is None:
                raise ErrorNegocio("Esa persona no es parte del equipo.")
            await crear_avisos(
                conexion,
                [
                    NuevoAviso(
                        persona_id=responsable,
                        clave=f"reclamo/{codigo}/asignado/{fila['asignado_en'].isoformat()}",
                        tipo=TipoAviso.RECLAMO,
                        titulo=f"Tienes a tu cargo el reclamo {codigo}",
                        cuerpo=f"La respuesta vence el {_fecha(actual.vence_el)}.",
                        enlace=ENLACE,
                    )
                ],
            )
            return (await self._leer(conexion, persona, codigo))[0]

    async def cerrar(self, persona: Persona, codigo: str, respuesta: RespuestaReclamo) -> DetalleReclamo:
        """Registra la respuesta que ya se comunicó. No envía nada a quien reclamó."""
        async with self._piscina.connection() as conexion:
            resumen, documento_id = await self._leer(conexion, persona, codigo)
        if resumen.responsable_id != persona.id:
            exigir(persona, Permiso.RECLAMOS_ASIGNAR)  # ver un reclamo no autoriza a responderlo
        referencia = self._cliente.collection(RECLAMOS).document(documento_id)

        async def aplicar(transaccion: firestore.AsyncTransaction) -> None:
            datos = (await referencia.get(transaction=transaccion)).to_dict() or {}
            if str(datos.get("estado") or "") in CERRADOS:
                raise Conflicto("Ese reclamo ya está cerrado.")
            transaccion.update(
                referencia,
                {
                    "estado": respuesta.resultado,
                    "respuesta": respuesta.respuesta,
                    "atendidoPor": persona.nombre,
                    "atendidoEn": ahora(),
                    "updatedAt": firestore.SERVER_TIMESTAMP,
                },
            )

        await en_transaccion(self._cliente, aplicar)
        async with self._piscina.connection() as conexion:
            await conexion.execute("UPDATE atenciones_reclamo SET cerrado_en = now() WHERE codigo = %s", (codigo,))
        return await self.obtener(persona, codigo)
