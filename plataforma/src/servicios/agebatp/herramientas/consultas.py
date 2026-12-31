"""Herramientas de solo lectura."""

import asyncio
from datetime import date, timedelta
from typing import Annotated, Literal

from pydantic import Field

from agebatp.actividades.modelos import DetalleActividad, Estado, Prioridad, TipoActividad
from agebatp.actividades.planificacion import Cruce
from agebatp.actividades.servicio import FiltroActividades, ResultadoActividades
from agebatp.concursos import Concurso, ResultadoConcurso
from agebatp.consulta import LIMITE_MAXIMO, Fuente, Modelo, Pagina
from agebatp.errores import ErrorNegocio
from agebatp.expedientes.servicio import DetalleExpediente, ResultadoExpedientes, Seguimiento, Situacion
from agebatp.herramientas import CATALOGO
from agebatp.herramientas.sesion import Sesion
from agebatp.instituciones.servicio import DetalleInstitucion, ResultadoInstituciones
from agebatp.monitoreo.fichas import (
    DetalleFicha,
    DetalleInforme,
    EstadoInforme,
    Programa,
    ResultadoFichas,
    ResultadoInformes,
    Sujeto,
)
from agebatp.monitoreo.produccion import ResultadoProduccion
from agebatp.operacion.auditoria import Evento
from agebatp.operacion.papelera import ElementoEliminado
from agebatp.personas.modelos import TipoInstitucion
from agebatp.personas.permisos import MATRIZ, Permiso, exigir, puede
from agebatp.tiempo import PATRON_SEMANA, hoy_lima, semana_iso

type Desde = Annotated[int, Field(ge=0, description="Posición inicial; usa `siguiente` para pedir más")]
type Limite = Annotated[int, Field(ge=1, le=LIMITE_MAXIMO)]
type Texto = Annotated[str, Field(min_length=2, max_length=120)]
type SemanaISO = Annotated[str, Field(pattern=PATRON_SEMANA, description="Semana ISO, por ejemplo 2026-W23")]
type EspecialistaId = Annotated[int, Field(ge=1, description="Número de la persona según consultar_equipo")]


class MiAcceso(Modelo):
    nombre: str
    correo: str
    rol: str
    permisos: list[str]
    alcance: str
    puede_escribir: bool
    especialista_id: int | None
    hoy: date
    semana: str


@CATALOGO.herramienta("Mi acceso")
async def consultar_mi_acceso(sesion: Sesion) -> MiAcceso:
    """Quién es la persona conectada, qué puede hacer y qué fecha y semana es hoy en Lima.

    Úsala para resolver "yo", "mis actividades", "hoy" o "esta semana".
    """
    p, hoy = sesion.persona, hoy_lima()
    propia = p.institucion_id and p.rol == "director"
    return MiAcceso(
        nombre=p.nombre,
        correo=p.correo,
        rol=p.rol,
        permisos=sorted(MATRIZ[p.rol]),
        alcance=f"Solo el {p.institucion_tipo} {p.institucion_id}" if propia else "Toda el área",
        puede_escribir=sesion.puede_escribir,
        especialista_id=p.especialista_id,
        hoy=hoy,
        semana=semana_iso(hoy),
    )


class Coincidencia(Modelo):
    tipo: str
    id: Annotated[str, Field(description="Sirve para ver_detalle")]
    titulo: str
    contexto: str | None


class GrupoCoincidencias(Modelo):
    tipo: str
    total: int
    primeras: list[Coincidencia]


class ResultadoBusqueda(Modelo):
    grupos: list[GrupoCoincidencias]


@CATALOGO.herramienta("Buscar en todo el sistema")
async def buscar(sesion: Sesion, texto: Texto) -> ResultadoBusqueda:
    """Busca un nombre, asunto o número en actividades, expedientes, instituciones e informes a la vez.

    Úsala cuando no sepas dónde está el dato. Devuelve el total y las cinco primeras coincidencias de cada tipo.
    Para el contenido de normas, guías y oficios usa buscar_documentos.
    """
    servicios, persona, tope = sesion.servicios, sesion.persona, 5

    async def actividades() -> GrupoCoincidencias:
        filtro = FiltroActividades(texto=texto)
        pagina = (await servicios.actividades.buscar(filtro, await servicios.nombres(), 0, tope)).actividades
        return GrupoCoincidencias(
            tipo="actividad",
            total=pagina.total,
            primeras=[
                Coincidencia(tipo="actividad", id=a.id, titulo=a.titulo, contexto=f"{a.fecha_inicio}, {a.estado}")
                for a in pagina.elementos
            ],
        )

    async def expedientes() -> GrupoCoincidencias:
        pagina = (await servicios.expedientes.buscar(texto=texto, limite=tope)).expedientes
        return GrupoCoincidencias(
            tipo="expediente",
            total=pagina.total,
            primeras=[
                Coincidencia(
                    tipo="expediente", id=e.numero, titulo=e.asunto or "Sin asunto registrado", contexto=e.situacion
                )
                for e in pagina.elementos
            ],
        )

    async def instituciones() -> GrupoCoincidencias:
        pagina = (await servicios.instituciones.buscar(persona, texto=texto, limite=tope)).instituciones
        return GrupoCoincidencias(
            tipo="institucion",
            total=pagina.total,
            primeras=[
                Coincidencia(tipo=i.tipo, id=i.id, titulo=i.nombre, contexto=i.distrito) for i in pagina.elementos
            ],
        )

    async def informes() -> GrupoCoincidencias:
        resultado = await servicios.monitoreo.buscar_informes(
            inicio=None, fin=None, texto=texto, programa=None, estado=None, desde=0, limite=tope
        )
        return GrupoCoincidencias(
            tipo="informe",
            total=resultado.informes.total,
            primeras=[
                Coincidencia(
                    tipo="informe", id=i.id, titulo=i.asunto or i.institucion or "Sin asunto", contexto=i.estado
                )
                for i in resultado.informes.elementos
            ],
        )

    fuentes = [
        (Permiso.ACTIVIDADES_LEER, actividades),
        (Permiso.EXPEDIENTES_LEER, expedientes),
        (Permiso.INSTITUCIONES_LEER, instituciones),
        (Permiso.MONITOREO_LEER, informes),
    ]
    grupos = await asyncio.gather(*(consultar() for permiso, consultar in fuentes if puede(persona, permiso)))
    return ResultadoBusqueda(grupos=list(grupos))


type TipoDetalle = Literal["actividad", "expediente", "CEBA", "CETPRO", "ficha", "informe"]
type Detalle = DetalleActividad | DetalleExpediente | DetalleInstitucion | DetalleFicha | DetalleInforme


class ResultadoDetalle(Modelo):
    tipo: TipoDetalle
    detalle: Detalle


@CATALOGO.herramienta("Ver detalle")
async def ver_detalle(
    sesion: Sesion,
    tipo: TipoDetalle,
    id: Annotated[str, Field(min_length=1, max_length=200, description="Id, o número si es un expediente")],
) -> ResultadoDetalle:
    """Todo lo registrado de un elemento: acciones de una actividad, movimientos de un expediente, ficha o informe.

    Los DNI salen ocultos y las firmas se omiten.
    """
    servicios, persona = sesion.servicios, sesion.persona
    detalle: Detalle
    match tipo:
        case "actividad":
            exigir(persona, Permiso.ACTIVIDADES_LEER)
            detalle = await servicios.actividades.obtener(id, await servicios.nombres())
        case "expediente":
            exigir(persona, Permiso.EXPEDIENTES_LEER)
            detalle = await servicios.expedientes.obtener(id)
        case "CEBA" | "CETPRO":
            detalle = await servicios.instituciones.obtener(persona, tipo, id)
        case "ficha":
            exigir(persona, Permiso.MONITOREO_LEER)
            detalle = await servicios.monitoreo.obtener_ficha(id)
        case "informe":
            exigir(persona, Permiso.MONITOREO_LEER)
            detalle = await servicios.monitoreo.obtener_informe(id)
    sesion.detalle["consultado"] = f"{tipo}/{id}"
    return ResultadoDetalle(tipo=tipo, detalle=detalle)


@CATALOGO.herramienta("Consultar actividades", permiso=Permiso.ACTIVIDADES_LEER)
async def consultar_actividades(
    sesion: Sesion,
    inicio: Annotated[date | None, Field(description="Primer día del periodo")] = None,
    fin: Annotated[date | None, Field(description="Último día del periodo")] = None,
    texto: Texto | None = None,
    tipo: TipoActividad | None = None,
    estado: Estado | None = None,
    prioridad: Prioridad | None = None,
    especialista_id: EspecialistaId | None = None,
    solo_atrasadas: bool = False,
    desde: Desde = 0,
    limite: Limite = 25,
) -> ResultadoActividades:
    """Agenda, calendario, pendientes y atrasos del planificador, con conteo por estado.

    Incluye las actividades que tocan el periodo aunque empiecen antes. Los conteos abarcan todos los resultados,
    no solo la página.
    """
    filtro = FiltroActividades(
        inicio=inicio,
        fin=fin,
        texto=texto,
        tipo=tipo,
        estado=estado,
        prioridad=prioridad,
        especialista_id=especialista_id,
        solo_atrasadas=solo_atrasadas,
    )
    return await sesion.servicios.actividades.buscar(filtro, await sesion.servicios.nombres(), desde, limite)


class ResultadoCruces(Modelo):
    inicio: date
    fin: date
    cruces: Pagina[Cruce]
    criterio: str = "Compara solo actividades con horario. Las que no lo tienen y las canceladas no cuentan."


@CATALOGO.herramienta("Consultar cruces de horario", permiso=Permiso.ACTIVIDADES_LEER)
async def consultar_cruces(
    sesion: Sesion,
    inicio: Annotated[date | None, Field(description="Por defecto, hoy")] = None,
    fin: Annotated[date | None, Field(description="Por defecto, 30 días después del inicio")] = None,
    especialista_id: EspecialistaId | None = None,
    desde: Desde = 0,
    limite: Limite = 25,
) -> ResultadoCruces:
    """Personas del equipo con dos actividades a la misma hora."""
    inicio = inicio or hoy_lima()
    fin = fin or inicio + timedelta(days=30)
    cruces = await sesion.servicios.actividades.cruces(inicio, fin, await sesion.servicios.nombres(), especialista_id)
    return ResultadoCruces(inicio=inicio, fin=fin, cruces=Pagina[Cruce].cortar(cruces, desde, limite))


@CATALOGO.herramienta("Consultar expedientes", permiso=Permiso.EXPEDIENTES_LEER)
async def consultar_expedientes(
    sesion: Sesion,
    texto: Annotated[Texto | None, Field(description="Número, asunto o remitente")] = None,
    situacion: Situacion | None = None,
    seguimiento: Seguimiento | None = None,
    especialista_id: EspecialistaId | None = None,
    ingreso_inicio: date | None = None,
    ingreso_fin: date | None = None,
    dias_minimos: Annotated[int | None, Field(ge=1, description="Días calendario mínimos desde el ingreso")] = None,
    desde: Desde = 0,
    limite: Limite = 25,
) -> ResultadoExpedientes:
    """Expedientes de E-SINAD con su último movimiento y el seguimiento del área.

    `especialista_id` filtra por la persona responsable o, si no hay, por quien hizo el último movimiento.
    Los de años anteriores, desde 2023, solo salen al buscar por `texto` o por fecha de ingreso.
    Para el historial completo usa ver_detalle.
    """
    return await sesion.servicios.expedientes.buscar(
        texto=texto,
        situacion=situacion,
        seguimiento=seguimiento,
        especialista_id=especialista_id,
        ingreso_inicio=ingreso_inicio,
        ingreso_fin=ingreso_fin,
        dias_minimos=dias_minimos,
        desde=desde,
        limite=limite,
    )


@CATALOGO.herramienta("Consultar producción", permiso=Permiso.PRODUCCION_LEER)
async def consultar_produccion(
    sesion: Sesion,
    semana_inicio: SemanaISO,
    semana_fin: SemanaISO | None = None,
    especialista_id: EspecialistaId | None = None,
) -> ResultadoProduccion:
    """Movimientos procesados y documentos emitidos por persona y por semana ISO, hasta 53 semanas.

    Para un acumulado anual pide desde la W01 hasta la última semana de ese año. Avisa qué semanas no tienen registro.
    """
    return await sesion.servicios.produccion.consultar(semana_inicio, semana_fin or semana_inicio, especialista_id)


@CATALOGO.herramienta("Consultar instituciones", permiso=Permiso.INSTITUCIONES_LEER)
async def consultar_instituciones(
    sesion: Sesion,
    tipo: TipoInstitucion | None = None,
    texto: Annotated[Texto | None, Field(description="Nombre, director o código")] = None,
    distrito: Texto | None = None,
    gestion: Annotated[Texto | None, Field(description="Estatal, convenio o parroquial")] = None,
    solo_ficha_pendiente: bool = False,
    desde: Desde = 0,
    limite: Limite = 25,
) -> ResultadoInstituciones:
    """Directorio de CEBA y CETPRO, con totales de instituciones y alumnos."""
    return await sesion.servicios.instituciones.buscar(
        sesion.persona,
        tipo=tipo,
        texto=texto,
        distrito=distrito,
        gestion=gestion,
        solo_pendientes=solo_ficha_pendiente,
        desde=desde,
        limite=limite,
    )


@CATALOGO.herramienta("Consultar monitoreos", permiso=Permiso.MONITOREO_LEER)
async def consultar_monitoreos(
    sesion: Sesion,
    sujeto: Annotated[Sujeto, Field(description="A quién se monitoreó")],
    programa: Programa | None = None,
    inicio: date | None = None,
    fin: date | None = None,
    institucion: Texto | None = None,
    persona: Annotated[Texto | None, Field(description="Nombre de quien fue monitoreado o de quien monitoreó")] = None,
    nivel: Literal["I", "II", "III", "IV"] | None = None,
    desde: Desde = 0,
    limite: Limite = 25,
) -> ResultadoFichas:
    """Fichas de monitoreo con promedio general y distribución por nivel de logro."""
    return await sesion.servicios.monitoreo.buscar_fichas(
        sujeto=sujeto,
        programa=programa,
        inicio=inicio,
        fin=fin,
        institucion=institucion,
        persona=persona,
        nivel=nivel,
        desde=desde,
        limite=limite,
    )


@CATALOGO.herramienta("Consultar informes", permiso=Permiso.MONITOREO_LEER)
async def consultar_informes(
    sesion: Sesion,
    inicio: date | None = None,
    fin: date | None = None,
    texto: Annotated[Texto | None, Field(description="Asunto, institución o responsable")] = None,
    programa: Programa | None = None,
    estado: EstadoInforme | None = None,
    desde: Desde = 0,
    limite: Limite = 25,
) -> ResultadoInformes:
    """Informes de monitoreo, de directivos y de asistencia técnica. Su contenido se lee con ver_detalle."""
    return await sesion.servicios.monitoreo.buscar_informes(
        inicio=inicio, fin=fin, texto=texto, programa=programa, estado=estado, desde=desde, limite=limite
    )


class PlazoReclamo(Modelo):
    """Sin nada que identifique a quien reclama."""

    codigo: str
    tipo: str | None
    registrado_el: date
    vence_el: Annotated[date | None, Field(description="Vacío si falta registrar los feriados del año")]
    vencido: bool | None
    responsable: str | None
    cerrado: bool


class ResultadoReclamos(Modelo):
    fuente: Fuente
    vencidos: int
    sin_responsable: int
    reclamos: Pagina[PlazoReclamo]
    aclaracion: str = "El contenido y los datos de quien reclama solo se ven en la web, en Reclamos."


@CATALOGO.herramienta("Consultar reclamos", permiso=Permiso.RECLAMOS_ATENDER)
async def consultar_reclamos(
    sesion: Sesion, solo_abiertos: bool = True, desde: Desde = 0, limite: Limite = 25
) -> ResultadoReclamos:
    """Reclamos del Libro de Reclamaciones: código, plazo y responsable.

    La administración y la jefatura ven todos; las demás personas, los que tienen a su cargo. Asignar y responder se
    hace en la web.
    """
    reclamos = [
        PlazoReclamo(**r.model_dump(include=set(PlazoReclamo.model_fields)), cerrado=r.cerrado_en is not None)
        for r in await sesion.servicios.reclamos.listar(sesion.persona, solo_abiertos=solo_abiertos)
    ]
    return ResultadoReclamos(
        fuente=Fuente(sistema="Libro de Reclamaciones", origen="PostgreSQL/atenciones_reclamo"),
        vencidos=sum(bool(r.vencido) for r in reclamos),
        sin_responsable=sum(r.responsable is None and not r.cerrado for r in reclamos),
        reclamos=Pagina[PlazoReclamo].cortar(reclamos, desde, limite),
    )


@CATALOGO.herramienta("Consultar concursos", permiso=Permiso.CONCURSOS_LEER)
async def consultar_concursos(sesion: Sesion, concurso: Concurso) -> ResultadoConcurso:
    """Avance de la evaluación y resultados oficiales de Juegos Florales, Eureka, Crea y Emprende o COPAE.

    Da los ganadores solo cuando el jurado cerró el acta. Calificar, desempatar, sortear y firmar se hace en la web.
    """
    return await sesion.servicios.concursos.consultar(concurso)


class CargaPersona(Modelo):
    especialista_id: int | None
    nombre: str
    rol: str
    actividades_abiertas: int
    actividades_atrasadas: int
    actividades_completadas: int


class ResultadoEquipo(Modelo):
    fuente: Fuente
    inicio: date
    fin: date
    personas: list[CargaPersona]


@CATALOGO.herramienta("Consultar equipo", permiso=Permiso.PERSONAL_LEER)
async def consultar_equipo(
    sesion: Sesion,
    inicio: Annotated[date | None, Field(description="Por defecto, 1 de enero")] = None,
    fin: Annotated[date | None, Field(description="Por defecto, 31 de diciembre")] = None,
) -> ResultadoEquipo:
    """Personas del área, su `especialista_id` y su carga de actividades en el periodo."""
    hoy = hoy_lima()
    inicio, fin = inicio or date(hoy.year, 1, 1), fin or date(hoy.year, 12, 31)
    servicios = sesion.servicios
    resultado = await servicios.actividades.buscar(
        FiltroActividades(inicio=inicio, fin=fin), await servicios.nombres(), 0, limite=100_000
    )
    personas = []
    for p in await servicios.equipo():
        propias = [
            a
            for a in resultado.actividades.elementos
            if p.especialista_id is not None and any(x.especialista_id == p.especialista_id for x in a.asignados)
        ]
        personas.append(
            CargaPersona(
                especialista_id=p.especialista_id,
                nombre=p.nombre,
                rol=p.rol,
                actividades_abiertas=sum(a.estado in {Estado.PENDIENTE, Estado.EN_PROCESO} for a in propias),
                actividades_atrasadas=sum(a.atrasada for a in propias),
                actividades_completadas=sum(a.estado is Estado.COMPLETADO for a in propias),
            )
        )
    return ResultadoEquipo(fuente=resultado.fuente, inicio=inicio, fin=fin, personas=personas)


class ResultadoPapelera(Modelo):
    elementos: list[ElementoEliminado]


@CATALOGO.herramienta("Consultar papelera", permiso=Permiso.ACTIVIDADES_ESCRIBIR)
async def consultar_papelera(sesion: Sesion, limite: Limite = 25) -> ResultadoPapelera:
    """Elementos eliminados que la persona puede restaurar con restaurar_elemento."""
    return ResultadoPapelera(elementos=await sesion.servicios.papelera.listar(sesion.persona, limite))


@CATALOGO.herramienta("Consultar auditoría", permiso=Permiso.AUDITORIA_LEER)
async def consultar_auditoria(
    sesion: Sesion,
    inicio: Annotated[date | None, Field(description="Por defecto, hace 7 días")] = None,
    fin: Annotated[date | None, Field(description="Por defecto, hoy")] = None,
    correo: str | None = None,
    operacion: Annotated[str | None, Field(description="Nombre de una herramienta")] = None,
    solo_cambios: bool = True,
    desde: Desde = 0,
    limite: Limite = 25,
) -> Pagina[Evento]:
    """Quién consultó o cambió algo desde una IA, cuándo y con qué valores."""
    fin = fin or hoy_lima()
    inicio = inicio or fin - timedelta(days=7)
    if inicio > fin:
        raise ErrorNegocio("La fecha de inicio no puede ser posterior a la de fin.")
    return await sesion.servicios.auditoria.consultar(
        inicio=inicio,
        fin=fin,
        correo=correo,
        operacion=operacion,
        solo_cambios=solo_cambios,
        desde=desde,
        limite=limite,
    )
