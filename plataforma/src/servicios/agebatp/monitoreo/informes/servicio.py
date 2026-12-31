"""Recorrido de un informe: recibir las fichas, prepararlo aparte, revisarlo y aprobarlo."""

import asyncio
import contextlib
import json
import logging
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import PurePath
from typing import Annotated, Any, Final, Literal, Protocol
from uuid import UUID

from google.cloud import firestore
from psycopg.types.json import Jsonb
from pydantic import Field

from agebatp.avisos.bandeja import NuevoAviso, TipoAviso, crear_avisos
from agebatp.consulta import Modelo
from agebatp.datos.firestore import INFORMES, en_transaccion, id_valido
from agebatp.datos.postgres import Piscina
from agebatp.documentos.extraccion import ArchivoNoAdmitido, LectorOptico, extraer, imagen_a_pdf
from agebatp.errores import Conflicto, ErrorNegocio, NoEncontrado
from agebatp.monitoreo.fichas import Programa
from agebatp.monitoreo.informes.documento import TIPO, generar_word
from agebatp.monitoreo.informes.fichas import (
    FichaComprobada,
    FichaLeida,
    Observacion,
    a_docente_web,
    comprobar_conjunto,
    comprobar_ficha,
)
from agebatp.monitoreo.informes.redaccion import Redactor, armar_informe, interpretar, textos_de
from agebatp.personas.modelos import Persona, Rol
from agebatp.personas.permisos import Permiso, exigir
from agebatp.tiempo import hoy_lima

_registro = logging.getLogger(__name__)
FICHAS_MAXIMAS: Final = 15
BYTES_MAXIMOS: Final = 25 * 1024 * 1024
_INTENTOS: Final = 3
_SIN_PROCESAR: Final = "No se pudieron procesar las fichas. Vuelve a enviarlas."
_EXTENSIONES: Final = frozenset({".pdf", ".jpg", ".jpeg", ".png"})
_TIPOS: Final[dict[Programa, str]] = {"EBA": "CEBA", "ETP": "CETPRO"}
_CARGO_JEFATURA: Final = "Jefatura del Área de Gestión de la Educación Básica Alternativa y Técnico Productiva"

type EstadoPreparacion = Literal["recibido", "en_proceso", "listo", "fallido"]


class Almacen(Protocol):
    async def leer(self, ruta: str) -> bytes: ...
    async def guardar(self, ruta: str, contenido: bytes, tipo: str) -> None: ...


class LectorFichas(Protocol):
    async def leer(self, pdf: bytes, programa: Programa) -> FichaLeida: ...


class Cola(Protocol):
    async def encolar(self, preparacion: UUID) -> None:
        """Repetir una preparación que ya está en la cola no hace nada."""


@dataclass(frozen=True)
class ArchivoRecibido:
    nombre: str
    contenido: bytes


class Preparacion(Modelo):
    id: UUID
    programa: Programa
    estado: EstadoPreparacion
    observaciones: Annotated[list[Observacion], Field(description="Lo que hay que revisar en las fichas originales")]
    informe_id: str | None
    error: str | None
    creada_en: datetime
    fichas_archivadas_en: Annotated[
        datetime | None, Field(description="Cuándo pasaron las fichas al Drive de la jefatura")
    ]


class InformeAprobado(Modelo):
    informe_id: str
    documento: Annotated[str, Field(description="Nombre del archivo de Word")]


# Lo que la persona revisa y aprueba. Queda en PostgreSQL aunque el informe cambie después.
_REVISADO: Final = ("programa", "institucionNombre", "codigoModular", "fecha", "docentes", "informe", "oficio")
_CAMPOS: Final = (
    "id, programa, estado, observaciones, informe_id, error, creada_en, fichas_borradas_en AS fichas_archivadas_en"
)


def _a_json(datos: Any) -> str:
    return json.dumps(datos, ensure_ascii=False, default=str)


def _ruta_word(informe_id: str) -> str:
    return f"informes/{informe_id}.docx"


class ServicioInformes:
    """Lo que hace la persona desde la web."""

    def __init__(self, piscina: Piscina, cliente: firestore.AsyncClient, almacen: Almacen, cola: Cola) -> None:
        self._piscina = piscina
        self._cliente = cliente
        self._almacen = almacen
        self._cola = cola

    async def recibir(
        self, persona: Persona, identificador: UUID, programa: Programa, archivos: Sequence[ArchivoRecibido]
    ) -> Preparacion:
        exigir(persona, Permiso.INFORMES_PREPARAR)
        if not 1 <= len(archivos) <= FICHAS_MAXIMAS:
            raise ErrorNegocio(f"Envía entre 1 y {FICHAS_MAXIMAS} fichas, un archivo por docente.")
        if sum(len(a.contenido) for a in archivos) > BYTES_MAXIMOS:
            raise ErrorNegocio(f"Las fichas pesan más de {BYTES_MAXIMOS // 1024 // 1024} MB en total.")
        for archivo in archivos:
            if PurePath(archivo.nombre).suffix.lower() not in _EXTENSIONES or not archivo.contenido:
                raise ErrorNegocio(f"«{archivo.nombre}» no se puede leer. Usa PDF, JPG o PNG.")
        with contextlib.suppress(NoEncontrado):
            previa = await self.consultar(persona, identificador)
            if previa.estado != "recibido":
                return previa  # un reenvío no vuelve a guardar fichas que ya se leyeron o se archivaron
        guardados = []
        for i, archivo in enumerate(archivos, 1):
            extension = PurePath(archivo.nombre).suffix.lower()
            ruta = f"fichas/{persona.id}/{identificador}/{i:02d}{extension}"
            await self._almacen.guardar(ruta, archivo.contenido, "application/octet-stream")
            guardados.append({"nombre": PurePath(archivo.nombre).name[:150], "ruta": ruta})
        async with self._piscina.connection() as conexion:
            await conexion.execute(
                "INSERT INTO preparaciones_informe (id, persona_id, programa, archivos) VALUES (%s, %s, %s, %s) "
                "ON CONFLICT (id) DO NOTHING",
                (identificador, persona.id, programa, Jsonb(guardados)),
            )
        preparacion = await self.consultar(persona, identificador)
        if preparacion.estado == "recibido":
            await self._cola.encolar(identificador)
        return preparacion

    async def consultar(self, persona: Persona, identificador: UUID) -> Preparacion:
        async with self._piscina.connection() as conexion:
            cursor = await conexion.execute(
                f"SELECT {_CAMPOS} FROM preparaciones_informe WHERE id = %s AND persona_id = %s",  # noqa: S608
                (identificador, persona.id),
            )
            fila = await cursor.fetchone()
        if fila is None:
            raise NoEncontrado("No existe ese pedido de informe.")
        return Preparacion.model_validate(fila)

    async def listar(self, persona: Persona) -> list[Preparacion]:
        async with self._piscina.connection() as conexion:
            cursor = await conexion.execute(
                f"SELECT {_CAMPOS} FROM preparaciones_informe WHERE persona_id = %s "  # noqa: S608
                "ORDER BY creada_en DESC LIMIT 50",
                (persona.id,),
            )
            return [Preparacion.model_validate(f) for f in await cursor.fetchall()]

    async def aprobar(self, persona: Persona, informe_id: str) -> InformeAprobado:
        """Congela el borrador que revisó la persona y genera el Word con ese mismo texto."""
        exigir(persona, Permiso.INFORMES_PREPARAR)
        referencia = self._referencia(informe_id)
        datos = await self._leer(persona, informe_id)
        faltan = _faltan(datos)
        if faltan:
            raise ErrorNegocio(f"Antes de aprobar completa: {', '.join(faltan)}.")
        contenido = await asyncio.to_thread(generar_word, datos, hoy_lima())
        await self._almacen.guardar(_ruta_word(informe_id), contenido, TIPO)
        # Con esto guardado y el informe finalizado, la tarea `archivar` pasa las fichas al Drive de la jefatura.
        revisado = {c: datos.get(c) for c in _REVISADO}
        async with self._piscina.connection() as conexion:
            await conexion.execute(
                "UPDATE preparaciones_informe SET revisado = %s WHERE informe_id = %s",
                (Jsonb(revisado, dumps=_a_json), informe_id),
            )

        async def finalizar(transaccion: firestore.AsyncTransaction) -> None:
            actual = (await referencia.get(transaction=transaccion)).to_dict() or {}
            if any(actual.get(c) != datos.get(c) for c in _REVISADO):
                raise Conflicto("El informe cambió mientras se aprobaba. Revísalo y vuelve a aprobarlo.")
            transaccion.update(
                referencia,
                {
                    "estado": "finalizado",
                    "aprobadoPor": str(persona.id),
                    "aprobadoPorNombre": persona.nombre,
                    "aprobadoEn": firestore.SERVER_TIMESTAMP,
                    "updatedAt": firestore.SERVER_TIMESTAMP,
                },
            )

        await en_transaccion(self._cliente, finalizar)
        return InformeAprobado(informe_id=informe_id, documento=f"{informe_id}.docx")

    async def descargar(self, persona: Persona, informe_id: str) -> bytes:
        datos = await self._leer(persona, informe_id)
        if datos.get("estado") != "finalizado" or not datos.get("aprobadoPor"):
            raise Conflicto("El Word se genera al aprobar el informe.")
        return await self._almacen.leer(_ruta_word(informe_id))

    def _referencia(self, informe_id: str) -> firestore.AsyncDocumentReference:
        if not id_valido(informe_id):
            raise NoEncontrado(f"No existe el informe {informe_id}.")
        return self._cliente.collection(INFORMES).document(informe_id)

    async def _leer(self, persona: Persona, informe_id: str) -> dict[str, Any]:
        datos: dict[str, Any] | None = (await self._referencia(informe_id).get()).to_dict()
        propios = {str(persona.id), persona.uid_firebase} - {None}
        autores = {(datos or {}).get("creadoPorPersona"), (datos or {}).get("creadoPor")}
        if datos is None or not (propios & autores or persona.rol in {Rol.JEFATURA, Rol.ADMIN}):
            raise NoEncontrado(f"No existe el informe {informe_id}.")
        return datos


def _faltan(datos: dict[str, Any]) -> list[str]:
    informe = datos.get("informe")
    if not isinstance(informe, dict):
        return ["el informe"]
    faltan = [
        nombre
        for campo, nombre in (
            ("asunto", "el asunto"),
            ("antecedentes", "los antecedentes"),
            ("analisis", "el análisis"),
            ("recomendaciones", "las recomendaciones"),
        )
        if not informe.get(campo)
    ]
    if not datos.get("docentes"):
        faltan.append("los docentes")
    sin_nota = [d.get("nombre") or "un docente" for d in datos.get("docentes") or [] if not d.get("promedioGeneral")]
    return faltan + [f"la calificación de {nombre}" for nombre in sin_nota]


class PreparadorInformes:
    """Trabajo que corre aparte: lee las fichas y deja el borrador en la web."""

    def __init__(
        self,
        piscina: Piscina,
        cliente: firestore.AsyncClient,
        almacen: Almacen,
        lector: LectorFichas,
        redactor: Redactor,
        optico: LectorOptico | None,
    ) -> None:
        self._piscina = piscina
        self._cliente = cliente
        self._almacen = almacen
        self._lector = lector
        self._redactor = redactor
        self._optico = optico

    async def preparar(self, identificador: UUID) -> None:
        """Se puede llamar más de una vez con el mismo pedido: solo una ejecución lo procesa."""
        async with self._piscina.connection() as conexion:
            cursor = await conexion.execute(
                "UPDATE preparaciones_informe SET estado = 'en_proceso', intentos = intentos + 1, "
                "actualizada_en = now() WHERE id = %s AND (estado = 'recibido' "
                "OR (estado = 'en_proceso' AND actualizada_en < now() - interval '20 minutes')) "
                "RETURNING persona_id, programa, archivos, intentos",
                (identificador,),
            )
            pedido = await cursor.fetchone()
            if pedido is None:
                cursor = await conexion.execute(
                    "SELECT 1 FROM preparaciones_informe WHERE id = %s AND estado = 'en_proceso'", (identificador,)
                )
                if await cursor.fetchone():
                    # Otra ejecución lo tiene, o se cayó a la mitad. La cola insiste hasta saber cuál de las dos.
                    raise Conflicto("Ese informe ya se está preparando.")
                return
        if pedido["intentos"] > _INTENTOS:
            await self._terminar(identificador, pedido, "fallido", error=_SIN_PROCESAR)
            return
        try:
            informe_id, observaciones = await self._procesar(identificador, pedido)
        except ErrorNegocio as error:
            await self._terminar(identificador, pedido, "fallido", error=str(error))
        except Exception:
            _registro.exception("Falló la preparación de un informe", extra={"preparacion": str(identificador)})
            if pedido["intentos"] >= _INTENTOS:
                await self._terminar(identificador, pedido, "fallido", error=_SIN_PROCESAR)
                return
            async with self._piscina.connection() as conexion:
                await conexion.execute(
                    "UPDATE preparaciones_informe SET estado = 'recibido', actualizada_en = now() WHERE id = %s",
                    (identificador,),
                )
            raise  # la cola lo repite más tarde
        else:
            await self._terminar(identificador, pedido, "listo", informe_id=informe_id, observaciones=observaciones)

    async def _leer_ficha(
        self, archivo: dict[str, str], programa: Programa
    ) -> tuple[FichaComprobada, list[Observacion]]:
        nombre, ruta = archivo["nombre"], archivo["ruta"]
        contenido = await self._almacen.leer(ruta)
        if PurePath(ruta).suffix != ".pdf":
            contenido = await asyncio.to_thread(imagen_a_pdf, contenido)
        try:
            extraccion = await extraer("ficha.pdf", contenido, self._optico)
        except ArchivoNoAdmitido as error:
            raise ErrorNegocio(f"«{nombre}»: {error}") from error
        texto = "\n".join(b.texto for b in extraccion.bloques)
        leida = await self._lector.leer(contenido, programa)
        return comprobar_ficha(nombre, leida, texto, hay_texto=not extraccion.avisos)

    async def _procesar(self, identificador: UUID, pedido: dict[str, Any]) -> tuple[str, list[Observacion]]:
        programa: Programa = pedido["programa"]
        tareas = [asyncio.create_task(self._leer_ficha(a, programa)) for a in pedido["archivos"]]
        try:
            lecturas = await asyncio.gather(*tareas)
        finally:
            for tarea in tareas:  # si una falla, no se siguen pagando las demás
                tarea.cancel()
        fichas = [f for f, _ in lecturas]
        async with self._piscina.connection() as conexion:
            await conexion.execute(
                "UPDATE preparaciones_informe SET lecturas = %s WHERE id = %s",
                (Jsonb([f.model_dump(mode="json") for f in fichas]), identificador),
            )
        observaciones = [o for _, lista in lecturas for o in lista] + comprobar_conjunto(fichas)
        interpretacion, redactada = await interpretar(self._redactor, fichas, programa)
        if not redactada:
            observaciones.append(
                Observacion(archivo="informe", campo="análisis", detalle="Salió con un texto mínimo. Complétalo.")
            )
        fechas = [f.fecha for f in fichas if f.fecha]
        anio = max(fechas).year if fechas else hoy_lima().year
        textos = textos_de(anio)
        if textos is None:
            observaciones.append(
                Observacion(
                    archivo="informe",
                    campo="antecedentes",
                    detalle=f"No hay base legal aprobada para {anio}. Escríbela antes de aprobar.",
                )
            )
        tipo = _TIPOS[programa]
        informe, oficio = armar_informe(fichas, programa, interpretacion, textos, tipo)
        async with self._piscina.connection() as conexion:
            cursor = await conexion.execute(
                "SELECT nombre, uid_firebase, especialista_id FROM personas WHERE id = %s", (pedido["persona_id"],)
            )
            autor = await cursor.fetchone() or {}
            cursor = await conexion.execute(
                "SELECT nombre FROM personas WHERE activo AND rol = 'jefatura' ORDER BY creado_en LIMIT 1"
            )
            jefatura = await cursor.fetchone() or {}
        primera = fichas[0].datos
        informe_id = f"INF-{identificador.hex[:16]}"
        referencia = self._cliente.collection(INFORMES).document(informe_id)
        if not (await referencia.get()).exists:  # una repetición no pisa lo que la persona ya corrigió
            await referencia.set(
                {
                    "id": informe_id,
                    "tipoMonitoreo": "docente",
                    "tipo": "consolidado_ie",
                    "programa": programa,
                    "estado": "borrador",
                    "paso": 4,
                    "especialistaId": autor.get("especialista_id"),
                    "especialistaNombre": autor.get("nombre") or "",
                    "especialistaCargo": "Especialista de Educación Básica Alternativa"
                    if programa == "EBA"
                    else "Especialista de Educación Técnico-Productiva",
                    "jefaturaNombre": jefatura.get("nombre") or "",
                    "jefaturaCargo": _CARGO_JEFATURA,
                    "institucionTipo": tipo,
                    "institucionNombre": primera.institucion or "",
                    "codigoModular": primera.codigo_modular or "",
                    "fecha": max(fechas).isoformat() if fechas else "",
                    "horaInicio": primera.hora_inicio or "",
                    "horaFin": primera.hora_fin or "",
                    "docentes": [a_docente_web(f, programa) for f in fichas],
                    "informe": informe,
                    "oficio": oficio,
                    "creadoPor": autor.get("uid_firebase") or "",
                    "creadoPorPersona": str(pedido["persona_id"]),
                    "preparadoConIA": True,
                    "createdAt": firestore.SERVER_TIMESTAMP,
                    "updatedAt": firestore.SERVER_TIMESTAMP,
                }
            )
        return informe_id, observaciones

    async def _terminar(
        self,
        identificador: UUID,
        pedido: dict[str, Any],
        estado: EstadoPreparacion,
        *,
        informe_id: str | None = None,
        observaciones: Sequence[Observacion] = (),
        error: str | None = None,
    ) -> None:
        if estado == "listo":
            titulo = "Tu informe de monitoreo está listo para revisar"
            cuerpo = "Revisa el borrador y apruébalo."
            if observaciones:
                cuerpo += f" Hay {len(observaciones)} puntos que debes comparar con las fichas."
        else:
            titulo, cuerpo = "No se pudo preparar tu informe de monitoreo", error or ""
        async with self._piscina.connection() as conexion, conexion.transaction():
            await conexion.execute(
                "UPDATE preparaciones_informe SET estado = %s, informe_id = %s, observaciones = %s, error = %s, "
                "actualizada_en = now() WHERE id = %s",
                (
                    estado,
                    informe_id,
                    Jsonb([json.loads(o.model_dump_json()) for o in observaciones]),
                    error,
                    identificador,
                ),
            )
            await crear_avisos(
                conexion,
                [
                    NuevoAviso(
                        persona_id=pedido["persona_id"],
                        clave=f"informe/{identificador}/{estado}",
                        tipo=TipoAviso.INFORME,
                        titulo=titulo,
                        cuerpo=cuerpo,
                        enlace=f"/?informe={informe_id}" if informe_id else "/?modulo=monitoreo",
                    )
                ],
            )
