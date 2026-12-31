"""Consultas y cambios sobre las actividades, en el formato que lee la web actual."""

import uuid
from collections import Counter
from collections.abc import Mapping, Sequence
from datetime import date
from typing import Any

from google.cloud import firestore
from pydantic import Field

from agebatp.actividades.modelos import (
    DetalleActividad,
    Estado,
    Prioridad,
    ResumenActividad,
    TipoActividad,
    calcular_avance,
    conservar_marcas,
    estado_por_avance,
    leer_acciones,
    leer_asignados,
    leer_detalle,
    leer_estado,
    leer_resumen,
    separar_horario,
)
from agebatp.actividades.planificacion import Cruce, Frecuencia, buscar_cruces, fechas_repetidas
from agebatp.consulta import Fuente, Modelo, Pagina, mas_reciente
from agebatp.datos.firestore import ACTIVIDADES, EVIDENCIAS, Documento, en_transaccion, id_valido
from agebatp.errores import Conflicto, ErrorNegocio, NoEncontrado
from agebatp.personas.modelos import Persona
from agebatp.privacidad import normalizar
from agebatp.tiempo import hoy_lima

_MAXIMO_ACCIONES = 30
MAXIMO_POR_LOTE = 50
MAXIMO_POR_REASIGNACION = 100
_ABIERTAS = frozenset({Estado.PENDIENTE, Estado.EN_PROCESO})


class FiltroActividades(Modelo):
    inicio: date | None = None
    fin: date | None = None
    texto: str | None = None
    tipo: TipoActividad | None = None
    estado: Estado | None = None
    prioridad: Prioridad | None = None
    especialista_id: int | None = None
    solo_atrasadas: bool = False


class ResultadoActividades(Modelo):
    fuente: Fuente
    por_estado: dict[str, int] = Field(description="Conteo por estado de todo lo que cumple los filtros")
    atrasadas: int
    actividades: Pagina[ResumenActividad]


class CambiosActividad(Modelo):
    """Campos que se pueden escribir. Los que quedan vacíos no cambian."""

    titulo: str | None = None
    tipo: TipoActividad | None = None
    fecha_inicio: date | None = None
    fecha_fin: date | None = None
    horario: str | None = None
    lugar: str | None = None
    prioridad: Prioridad | None = None
    descripcion: str | None = None
    especialistas: list[int] | None = None
    acciones: list[str] | None = None


class CambioAplicado(Modelo):
    actividad: DetalleActividad
    cambios: dict[str, tuple[Any, Any]] = Field(description="Valor anterior y nuevo de cada campo modificado")


class LoteActividades(Modelo):
    """Lo que se crearía, sin haber creado nada."""

    actividades: list[ResumenActividad]
    repetidas: list[str] = Field(description="Ya existe una igual en esa fecha, o está dos veces en la lista")
    cruces: list[Cruce] = Field(description="Personas que quedarían con dos actividades a la misma hora")


class Reasignacion(Modelo):
    reasignadas: list[str]
    omitidas: dict[str, str] = Field(description="Id y motivo de las que cambiaron desde la vista previa")


def _validar_fechas(inicio: date | None, fin: date | None) -> None:
    if inicio and fin and fin < inicio:
        raise ErrorNegocio("La fecha de fin no puede ser anterior a la de inicio.")


def _a_documento(cambios: CambiosActividad) -> Documento:
    """Nombres de campo de la web actual."""
    campos: Documento = {}
    directos = {"titulo": "title", "lugar": "location", "descripcion": "description"}
    for origen, destino in directos.items():
        if (valor := getattr(cambios, origen)) is not None:
            campos[destino] = valor.strip()
    if cambios.tipo is not None:
        campos["type"] = str(cambios.tipo)
    if cambios.prioridad is not None:
        campos["priority"] = str(cambios.prioridad)
    if cambios.fecha_inicio is not None:
        campos["date"] = cambios.fecha_inicio.isoformat()
    if cambios.fecha_fin is not None:
        campos["endDate"] = cambios.fecha_fin.isoformat()
    if cambios.horario is not None:
        inicio, fin = separar_horario(cambios.horario)
        campos |= {"time": " - ".join(h for h in (inicio, fin) if h), "timeStart": inicio, "timeEnd": fin}
    if cambios.especialistas is not None:
        campos["assigned"] = sorted(set(cambios.especialistas))
    if cambios.acciones is not None:
        campos["actions"] = [texto.strip() for texto in cambios.acciones if texto.strip()]
    return campos


def _documento_base(campos: Documento) -> Documento:
    return {
        "type": str(TipoActividad.GESTION),
        "priority": str(Prioridad.MEDIA),
        "endDate": campos["date"],
        "time": "",
        "timeStart": "",
        "timeEnd": "",
        "location": "",
        "description": "",
        "assigned": [],
        "attachments": [],
        **campos,
        "checklist": {},
        "progress": 0,
        "progreso": 0,
        "status": str(Estado.PENDIENTE),
        "estado": str(Estado.PENDIENTE),
    }


def _documento_nuevo(persona: Persona, campos: Documento) -> tuple[str, Documento]:
    identificador = f"ACT-{uuid.uuid4().hex[:16]}"
    return identificador, _documento_base(campos) | {
        "id": identificador,
        "created_by": persona.nombre,
        "creadoPorPersona": str(persona.id),
        "createdAt": firestore.SERVER_TIMESTAMP,
        "updatedAt": firestore.SERVER_TIMESTAMP,
    }


def repetir(cambios: CambiosActividad, frecuencia: Frecuencia, hasta: date) -> list[CambiosActividad]:
    """La misma actividad en cada fecha, con la misma duración."""
    if cambios.fecha_inicio is None:
        raise ErrorNegocio("Para repetir una actividad indica su fecha de inicio.")
    if hasta < cambios.fecha_inicio:
        raise ErrorNegocio("La fecha final de la repetición es anterior a la primera actividad.")
    duracion = (cambios.fecha_fin or cambios.fecha_inicio) - cambios.fecha_inicio
    return [
        cambios.model_copy(update={"fecha_inicio": dia, "fecha_fin": dia + duracion if cambios.fecha_fin else None})
        for dia in fechas_repetidas(cambios.fecha_inicio, frecuencia, hasta, MAXIMO_POR_LOTE)
    ]


class ServicioActividades:
    def __init__(self, cliente: firestore.AsyncClient) -> None:
        self._cliente = cliente
        self._coleccion = cliente.collection(ACTIVIDADES)

    async def _leer(self, inicio: date | None, fin: date | None) -> list[tuple[str, Documento]]:
        consulta = self._coleccion.order_by("date")
        if fin is not None:
            consulta = consulta.where(filter=firestore.FieldFilter("date", "<=", fin.isoformat()))
        limite = inicio.isoformat() if inicio else ""
        return [
            (documento.id, datos)
            async for documento in consulta.stream()
            if (datos := documento.to_dict()) is not None
            if str(datos.get("endDate") or datos.get("date") or "") >= limite
        ]

    async def buscar(
        self, filtro: FiltroActividades, nombres: Mapping[int, str], desde: int, limite: int
    ) -> ResultadoActividades:
        """Incluye las actividades que coinciden aunque sea un día con el periodo pedido."""
        _validar_fechas(filtro.inicio, filtro.fin)
        hoy = hoy_lima()
        texto = normalizar(filtro.texto or "")
        elegidas: list[ResumenActividad] = []
        documentos: list[Documento] = []
        for identificador, datos in await self._leer(filtro.inicio, filtro.fin):
            actividad = leer_resumen(identificador, datos, nombres, hoy)
            if texto and texto not in normalizar(f"{actividad.titulo} {datos.get('description') or ''}"):
                continue
            if filtro.tipo and actividad.tipo != filtro.tipo:
                continue
            if filtro.estado and actividad.estado is not filtro.estado:
                continue
            if filtro.prioridad and actividad.prioridad != filtro.prioridad:
                continue
            if filtro.especialista_id and filtro.especialista_id not in {
                a.especialista_id for a in actividad.asignados
            }:
                continue
            if filtro.solo_atrasadas and not actividad.atrasada:
                continue
            elegidas.append(actividad)
            documentos.append(datos)
        return ResultadoActividades(
            fuente=Fuente(
                sistema="Planificador",
                origen=f"Firestore/{ACTIVIDADES}",
                actualizado_en=mas_reciente(documentos, "updatedAt", "createdAt"),
            ),
            por_estado=dict(Counter(str(a.estado) for a in elegidas)),
            atrasadas=sum(a.atrasada for a in elegidas),
            actividades=Pagina[ResumenActividad].cortar(elegidas, desde, limite),
        )

    async def obtener(self, identificador: str, nombres: Mapping[int, str]) -> DetalleActividad:
        referencia = self._referencia(identificador)
        documento = await referencia.get()
        if not documento.exists:
            raise NoEncontrado(f"No existe la actividad {identificador}.")
        evidencias = [e.to_dict() or {} async for e in referencia.collection(EVIDENCIAS).stream()]
        return leer_detalle(identificador, documento.to_dict() or {}, evidencias, nombres, hoy_lima())

    async def crear(
        self, persona: Persona, cambios: CambiosActividad, nombres: Mapping[int, str], *, permitir_repetida: bool
    ) -> DetalleActividad:
        self._validar_nueva(cambios, nombres)
        campos = _a_documento(cambios)
        if not permitir_repetida:
            await self._rechazar_repetida(campos["title"], campos["date"])
        identificador, documento = _documento_nuevo(persona, campos)
        await self._referencia(identificador).create(documento)
        return await self.obtener(identificador, nombres)

    async def revisar_lote(self, pedidas: Sequence[CambiosActividad], nombres: Mapping[int, str]) -> LoteActividades:
        """Valida cada una y compara con lo que ya está en la agenda. No escribe nada."""
        if not 1 <= len(pedidas) <= MAXIMO_POR_LOTE:
            raise ErrorNegocio(f"Se pueden crear entre 1 y {MAXIMO_POR_LOTE} actividades a la vez.")
        hoy = hoy_lima()
        nuevas = []
        for posicion, pedida in enumerate(pedidas, 1):
            try:
                self._validar_nueva(pedida, nombres)
            except ErrorNegocio as error:
                raise ErrorNegocio(f"Actividad {posicion}: {error}") from error
            nuevas.append(leer_resumen("", _documento_base(_a_documento(pedida)), nombres, hoy))
        inicio = min(n.fecha_inicio for n in nuevas if n.fecha_inicio)
        fin = max(n.fecha_fin for n in nuevas if n.fecha_fin)
        existentes = [leer_resumen(i, d, nombres, hoy) for i, d in await self._leer(inicio, fin)]
        vistas = {(normalizar(a.titulo), a.fecha_inicio) for a in existentes}
        repetidas = []
        for nueva in nuevas:
            clave = (normalizar(nueva.titulo), nueva.fecha_inicio)
            if clave in vistas:
                repetidas.append(f"{nueva.titulo}, {nueva.fecha_inicio}")
            vistas.add(clave)
        return LoteActividades(actividades=nuevas, repetidas=repetidas, cruces=buscar_cruces(existentes, entre=nuevas))

    async def crear_lote(
        self, persona: Persona, pedidas: Sequence[CambiosActividad], nombres: Mapping[int, str]
    ) -> list[str]:
        """Las crea todas o ninguna."""
        lote = self._cliente.batch()
        creadas = []
        for pedida in pedidas:
            self._validar_nueva(pedida, nombres)
            identificador, documento = _documento_nuevo(persona, _a_documento(pedida))
            lote.create(self._referencia(identificador), documento)
            creadas.append(identificador)
        await lote.commit()
        return creadas

    async def de_la_persona(
        self, especialista: int, nombres: Mapping[int, str], desde: date | None
    ) -> list[ResumenActividad]:
        """Las que tiene abiertas, incluidas las atrasadas si no se indica una fecha."""
        hoy = hoy_lima()
        actividades = [leer_resumen(i, d, nombres, hoy) for i, d in await self._leer(desde, None)]
        return [
            a
            for a in actividades
            if a.estado in _ABIERTAS and any(x.especialista_id == especialista for x in a.asignados)
        ]

    async def reasignar(self, ids: Sequence[str], de: int, a: int) -> Reasignacion:
        """Reemplaza a una persona por otra y conserva a las demás. Se aplica en todas a la vez."""
        referencias = [self._referencia(i) for i in ids]

        async def aplicar(transaccion: firestore.AsyncTransaction) -> Reasignacion:
            documentos = [d async for d in self._cliente.get_all(referencias, transaction=transaccion)]
            hechas, omitidas = [], {}
            for documento in documentos:
                datos = documento.to_dict() or {}
                asignados = leer_asignados(datos)
                if not documento.exists:
                    omitidas[documento.id] = "Ya no existe"
                elif de not in asignados:
                    omitidas[documento.id] = "Ya no la tenía a su cargo"
                elif leer_estado(datos) not in _ABIERTAS:
                    omitidas[documento.id] = "Ya se completó o se canceló"
                else:
                    transaccion.update(
                        documento.reference,
                        {
                            "assigned": sorted({a if x == de else x for x in asignados}),
                            "updatedAt": firestore.SERVER_TIMESTAMP,
                        },
                    )
                    hechas.append(documento.id)
            return Reasignacion(reasignadas=sorted(hechas), omitidas=omitidas)

        return await en_transaccion(self._cliente, aplicar)

    async def cruces(
        self, inicio: date, fin: date, nombres: Mapping[int, str], especialista: int | None = None
    ) -> list[Cruce]:
        _validar_fechas(inicio, fin)
        hoy = hoy_lima()
        actividades = [leer_resumen(i, d, nombres, hoy) for i, d in await self._leer(inicio, fin)]
        return [
            c
            for c in buscar_cruces(actividades)
            if (especialista is None or c.especialista_id == especialista) and inicio <= c.fecha <= fin
        ]

    async def cruces_de(self, actividad: ResumenActividad, nombres: Mapping[int, str]) -> list[Cruce]:
        if not (actividad.horario and actividad.asignados and actividad.fecha_inicio):
            return []
        hoy = hoy_lima()
        otras = [
            leer_resumen(i, d, nombres, hoy)
            for i, d in await self._leer(actividad.fecha_inicio, actividad.fecha_fin)
            if i != actividad.id
        ]
        return buscar_cruces(otras, entre=[actividad])

    async def editar(self, identificador: str, cambios: CambiosActividad, nombres: Mapping[int, str]) -> CambioAplicado:
        self._validar_contenido(cambios, nombres)
        campos = _a_documento(cambios)
        if not campos:
            raise ErrorNegocio("Indica al menos un campo por cambiar.")

        async def preparar(datos: Documento, evidencias: int) -> Documento:
            nuevos = dict(campos)
            inicio, fin = nuevos.get("date", datos.get("date")), nuevos.get("endDate", datos.get("endDate"))
            if "date" in nuevos and "endDate" not in nuevos and fin in (None, datos.get("date")):
                nuevos["endDate"] = fin = inicio  # una actividad de un día sigue siendo de un día
            if inicio and fin and fin < inicio:
                raise ErrorNegocio("La fecha de fin no puede ser anterior a la de inicio.")
            if "actions" in nuevos:
                marcas = conservar_marcas(leer_acciones(datos), nuevos["actions"])
                nuevos |= {"checklist": marcas}
                nuevos |= self._campos_avance(calcular_avance(len(marcas), evidencias, len(nuevos["actions"])))
            return nuevos

        return await self._modificar(identificador, preparar, nombres)

    async def registrar_avance(
        self,
        identificador: str,
        nombres: Mapping[int, str],
        *,
        hechas: list[int],
        pendientes: list[int],
        porcentaje: int | None,
    ) -> CambioAplicado:
        async def preparar(datos: Documento, evidencias: int) -> Documento:
            acciones = leer_acciones(datos)
            if leer_estado(datos) is Estado.CANCELADO:
                raise Conflicto("La actividad está cancelada; no admite avance.")
            if porcentaje is not None:
                if acciones:
                    raise ErrorNegocio("Esta actividad mide su avance por acciones. Indica qué acciones se hicieron.")
                return self._campos_avance(porcentaje)
            validas = {accion.numero for accion in acciones}
            if desconocidas := sorted((set(hechas) | set(pendientes)) - validas):
                raise ErrorNegocio(f"No existen las acciones {desconocidas}. La actividad tiene {len(acciones)}.")
            marcadas = ({a.numero for a in acciones if a.hecha} | set(hechas)) - set(pendientes)
            marcas = {str(numero - 1): True for numero in sorted(marcadas)}
            return {"checklist": marcas} | self._campos_avance(calcular_avance(len(marcas), evidencias, len(acciones)))

        if set(hechas) & set(pendientes):
            raise ErrorNegocio("Una acción no puede estar hecha y pendiente a la vez.")
        if porcentaje is None and not hechas and not pendientes:
            raise ErrorNegocio("Indica las acciones hechas o pendientes, o un porcentaje.")
        return await self._modificar(identificador, preparar, nombres)

    def _referencia(self, identificador: str) -> firestore.AsyncDocumentReference:
        if not id_valido(identificador):
            raise NoEncontrado(f"No existe la actividad {identificador}.")
        return self._coleccion.document(identificador)

    @staticmethod
    def _campos_avance(avance: int) -> Documento:
        estado = str(estado_por_avance(avance))
        return {"progress": avance, "progreso": avance, "status": estado, "estado": estado}

    def _validar_nueva(self, cambios: CambiosActividad, nombres: Mapping[int, str]) -> None:
        if not (cambios.titulo and cambios.titulo.strip() and cambios.fecha_inicio and cambios.acciones):
            raise ErrorNegocio("Para crear una actividad indica título, fecha de inicio y al menos una acción.")
        _validar_fechas(cambios.fecha_inicio, cambios.fecha_fin)
        self._validar_contenido(cambios, nombres)

    @staticmethod
    def _validar_contenido(cambios: CambiosActividad, nombres: Mapping[int, str]) -> None:
        if cambios.titulo is not None and not cambios.titulo.strip():
            raise ErrorNegocio("El título no puede quedar vacío.")
        if cambios.acciones is not None:
            utiles = [texto for texto in cambios.acciones if texto.strip()]
            if not 1 <= len(utiles) <= _MAXIMO_ACCIONES:
                raise ErrorNegocio(f"Una actividad tiene entre 1 y {_MAXIMO_ACCIONES} acciones.")
        if desconocidos := sorted(set(cambios.especialistas or []) - set(nombres)):
            raise ErrorNegocio(f"No hay personas del equipo con el número {desconocidos}. Usa consultar_equipo.")

    async def _rechazar_repetida(self, titulo: str, fecha: str) -> None:
        consulta = self._coleccion.where(filter=firestore.FieldFilter("date", "==", fecha))
        async for documento in consulta.stream():
            if normalizar(str((documento.to_dict() or {}).get("title") or "")) == normalizar(titulo):
                raise Conflicto(
                    f"Ya existe esa actividad en la misma fecha ({documento.id}). "
                    "Edítala, o usa permitir_repetida si de verdad son dos."
                )

    async def _modificar(self, identificador: str, preparar: Any, nombres: Mapping[int, str]) -> CambioAplicado:
        referencia = self._referencia(identificador)

        async def aplicar(transaccion: firestore.AsyncTransaction) -> dict[str, tuple[Any, Any]]:
            documento = await referencia.get(transaction=transaccion)
            if not documento.exists:
                raise NoEncontrado(f"No existe la actividad {identificador}.")
            datos = documento.to_dict() or {}
            evidencias = [e async for e in referencia.collection(EVIDENCIAS).stream(transaction=transaccion)]
            nuevos = await preparar(datos, len(evidencias))
            cambios = {c: (datos.get(c), v) for c, v in nuevos.items() if datos.get(c) != v}
            if cambios:
                transaccion.update(
                    referencia, {c: v for c, (_, v) in cambios.items()} | {"updatedAt": firestore.SERVER_TIMESTAMP}
                )
            return cambios

        cambios = await en_transaccion(self._cliente, aplicar)
        return CambioAplicado(actividad=await self.obtener(identificador, nombres), cambios=cambios)
