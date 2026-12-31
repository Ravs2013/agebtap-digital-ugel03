"""Herramientas que cambian datos. Todo cambio queda auditado y se puede revertir."""

from datetime import date, datetime
from typing import Annotated, Any, Literal, cast
from uuid import UUID

from pydantic import Field

from agebatp.actividades.modelos import DetalleActividad, Prioridad, ResumenActividad, TipoActividad
from agebatp.actividades.planificacion import Cruce, Frecuencia
from agebatp.actividades.servicio import (
    MAXIMO_POR_LOTE,
    MAXIMO_POR_REASIGNACION,
    CambiosActividad,
    LoteActividades,
    Reasignacion,
    repetir,
)
from agebatp.consulta import Modelo
from agebatp.errores import ErrorNegocio
from agebatp.expedientes.servicio import DetalleExpediente, Seguimiento
from agebatp.herramientas import CATALOGO
from agebatp.herramientas.sesion import Sesion
from agebatp.instituciones.servicio import CambiosInstitucion, DetalleInstitucion
from agebatp.operacion.papelera import ElementoEliminable, ElementoEliminado, TipoEliminable
from agebatp.personas.modelos import TipoInstitucion
from agebatp.personas.permisos import Permiso

_ELIMINAR = "eliminar"
_CREAR_LOTE = "crear actividades"
_REASIGNAR = "reasignar actividades"

type Horario = Annotated[str, Field(pattern=r"^\d{2}:\d{2}( - \d{2}:\d{2})?$", description="09:00 - 11:00")]
type Titulo = Annotated[str, Field(min_length=3, max_length=200)]
type AccionNueva = Annotated[str, Field(max_length=300)]


class Cambio(Modelo):
    campo: str
    antes: Any
    ahora: Any


def _listar(cambios: dict[str, tuple[Any, Any]]) -> list[Cambio]:
    return [Cambio(campo=campo, antes=antes, ahora=ahora) for campo, (antes, ahora) in cambios.items()]


class ActividadGuardada(Modelo):
    creada: bool
    cambios: Annotated[list[Cambio], Field(description="Valores anteriores, por si hay que revertir")]
    actividad: DetalleActividad
    cruces: list[Cruce] = Field(
        default_factory=list, description="Personas con otra actividad a la misma hora; avísalo"
    )


@CATALOGO.herramienta("Guardar actividad", efecto="cambio", permiso=Permiso.ACTIVIDADES_ESCRIBIR)
async def guardar_actividad(
    sesion: Sesion,
    id: Annotated[str | None, Field(description="Vacío para crear; con valor, edita esa actividad")] = None,
    titulo: Titulo | None = None,
    tipo: TipoActividad | None = None,
    fecha_inicio: date | None = None,
    fecha_fin: Annotated[date | None, Field(description="Vacío si dura un solo día")] = None,
    horario: Horario | None = None,
    lugar: Annotated[str | None, Field(max_length=200)] = None,
    prioridad: Prioridad | None = None,
    descripcion: Annotated[str | None, Field(max_length=2_000)] = None,
    especialistas: Annotated[list[int] | None, Field(description="Reemplaza la lista de personas asignadas")] = None,
    acciones: Annotated[
        list[AccionNueva] | None,
        Field(description="Reemplaza la lista de acciones; las ya hechas que se mantengan siguen hechas"),
    ] = None,
    permitir_repetida: Annotated[bool, Field(description="Crear aunque exista otra igual en la misma fecha")] = False,
) -> ActividadGuardada:
    """Crea una actividad, o edita solo los campos indicados de una existente: reprogramar, asignar o corregir.

    Para crear hacen falta título, fecha de inicio y al menos una acción.
    """
    cambios = CambiosActividad(
        titulo=titulo,
        tipo=tipo,
        fecha_inicio=fecha_inicio,
        fecha_fin=fecha_fin,
        horario=horario,
        lugar=lugar,
        prioridad=prioridad,
        descripcion=descripcion,
        especialistas=especialistas,
        acciones=acciones,
    )
    servicio, nombres = sesion.servicios.actividades, await sesion.servicios.nombres()
    if id is None:
        creada = await servicio.crear(sesion.persona, cambios, nombres, permitir_repetida=permitir_repetida)
        sesion.anotar("actividad", creada.id, accion="crear")
        cruces = await servicio.cruces_de(creada, nombres)
        return ActividadGuardada(creada=True, cambios=[], actividad=creada, cruces=cruces)
    aplicado = await servicio.editar(id, cambios, nombres)
    sesion.anotar("actividad", id, accion="editar", cambios=aplicado.cambios)
    return ActividadGuardada(
        creada=False,
        cambios=_listar(aplicado.cambios),
        actividad=aplicado.actividad,
        cruces=await servicio.cruces_de(aplicado.actividad, nombres),
    )


@CATALOGO.herramienta("Registrar avance", efecto="cambio", permiso=Permiso.ACTIVIDADES_ESCRIBIR)
async def registrar_avance(
    sesion: Sesion,
    actividad_id: Annotated[str, Field(min_length=1)],
    acciones_hechas: Annotated[list[int] | None, Field(description="Números de acción que ya se hicieron")] = None,
    acciones_pendientes: Annotated[list[int] | None, Field(description="Números que vuelven a pendiente")] = None,
    porcentaje: Annotated[
        int | None, Field(ge=0, le=100, description="Solo para actividades sin lista de acciones")
    ] = None,
) -> ActividadGuardada:
    """Marca acciones de una actividad. El avance y el estado se calculan solos, igual que en la web."""
    aplicado = await sesion.servicios.actividades.registrar_avance(
        actividad_id,
        await sesion.servicios.nombres(),
        hechas=acciones_hechas or [],
        pendientes=acciones_pendientes or [],
        porcentaje=porcentaje,
    )
    sesion.anotar("actividad", actividad_id, accion="avance", cambios=aplicado.cambios)
    return ActividadGuardada(creada=False, cambios=_listar(aplicado.cambios), actividad=aplicado.actividad)


class ActividadNueva(Modelo):
    titulo: Titulo
    fecha_inicio: date
    acciones: Annotated[list[AccionNueva], Field(min_length=1)]
    fecha_fin: Annotated[date | None, Field(description="Vacío si dura un solo día")] = None
    horario: Horario | None = None
    lugar: Annotated[str | None, Field(max_length=200)] = None
    tipo: TipoActividad | None = None
    prioridad: Prioridad | None = None
    descripcion: Annotated[str | None, Field(max_length=2_000)] = None
    especialistas: Annotated[list[int] | None, Field(description="Números según consultar_equipo")] = None


class LotePreparado(LoteActividades):
    confirmacion_id: UUID
    vence_en: datetime
    indicacion: str = (
        "Todavía no se creó nada. Muestra la lista, las repetidas y los cruces. Llama a confirmar_cambio_masivo solo "
        "si la persona lo aprueba."
    )


@CATALOGO.herramienta("Preparar actividades", efecto="cambio", prepara=True, permiso=Permiso.ACTIVIDADES_ESCRIBIR)
async def preparar_actividades(
    sesion: Sesion,
    actividades: Annotated[list[ActividadNueva], Field(min_length=1, max_length=MAXIMO_POR_LOTE)],
    repetir_cada: Annotated[Frecuencia | None, Field(description="Repite cada una desde su fecha de inicio")] = None,
    hasta: Annotated[date | None, Field(description="Último día de la repetición")] = None,
) -> LotePreparado:
    """Muestra varias actividades por crear, sin crearlas: un plan, un Excel que compartió la persona o una serie.

    Avisa cuáles ya existen y quién quedaría con dos a la misma hora. Hasta 50 en total. Para una sola usa
    guardar_actividad.
    """
    if (repetir_cada is None) != (hasta is None):
        raise ErrorNegocio("Para repetir indica cada cuánto y hasta qué día.")
    pedidas = [CambiosActividad.model_validate(a.model_dump()) for a in actividades]
    if repetir_cada is not None and hasta is not None:
        pedidas = [copia for p in pedidas for copia in repetir(p, repetir_cada, hasta)]
    lote = await sesion.servicios.actividades.revisar_lote(pedidas, await sesion.servicios.nombres())
    confirmacion = await sesion.servicios.controles.pedir_confirmacion(
        sesion.persona, _CREAR_LOTE, {"actividades": [p.model_dump(mode="json", exclude_none=True) for p in pedidas]}
    )
    return LotePreparado(**dict(lote), confirmacion_id=confirmacion.id, vence_en=confirmacion.vence_en)


class ReasignacionPreparada(Modelo):
    confirmacion_id: UUID
    vence_en: datetime
    de: str
    a: str
    actividades: list[ResumenActividad]
    indicacion: str = "Todavía no se cambió nada. Llama a confirmar_cambio_masivo solo si la persona lo aprueba."


@CATALOGO.herramienta("Preparar reasignación", efecto="cambio", prepara=True, permiso=Permiso.ACTIVIDADES_ESCRIBIR)
async def preparar_reasignacion(
    sesion: Sesion,
    de: Annotated[int, Field(ge=1, description="Quién las deja, aunque ya no esté en el equipo")],
    a: Annotated[int, Field(ge=1, description="Quién las recibe, según consultar_equipo")],
    desde: Annotated[date | None, Field(description="Vacío: todas las abiertas, también las atrasadas")] = None,
) -> ReasignacionPreparada:
    """Muestra las actividades abiertas que pasarían de una persona a otra, sin cambiarlas.

    Sirve para vacaciones, licencias o cambios de personal. Las demás personas asignadas se mantienen.
    """
    nombres = await sesion.servicios.nombres()
    if a not in nombres:
        raise ErrorNegocio(f"No hay una persona del equipo con el número {a}. Usa consultar_equipo.")
    if de == a:
        raise ErrorNegocio("Indica dos personas distintas.")
    actividades = await sesion.servicios.actividades.de_la_persona(de, nombres, desde)
    if not actividades:
        raise ErrorNegocio("Esa persona no tiene actividades abiertas en ese periodo.")
    if len(actividades) > MAXIMO_POR_REASIGNACION:
        raise ErrorNegocio(
            f"Son {len(actividades)} actividades y el máximo es {MAXIMO_POR_REASIGNACION}. Indica una fecha en `desde`."
        )
    confirmacion = await sesion.servicios.controles.pedir_confirmacion(
        sesion.persona, _REASIGNAR, {"ids": [x.id for x in actividades], "de": de, "a": a}
    )
    return ReasignacionPreparada(
        confirmacion_id=confirmacion.id,
        vence_en=confirmacion.vence_en,
        de=nombres.get(de, f"Persona {de}"),
        a=nombres[a],
        actividades=actividades,
    )


class CambioMasivo(Modelo):
    creadas: list[str] = Field(default_factory=list, description="Ids de las actividades creadas")
    reasignacion: Reasignacion | None = None


@CATALOGO.herramienta("Confirmar cambio masivo", efecto="cambio", permiso=Permiso.ACTIVIDADES_ESCRIBIR)
async def confirmar_cambio_masivo(sesion: Sesion, confirmacion_id: UUID) -> CambioMasivo:
    """Aplica lo que mostró preparar_actividades o preparar_reasignacion. Úsala solo después de que la persona lo
    apruebe.
    """
    servicios = sesion.servicios
    confirmacion = await servicios.controles.usar_confirmacion(sesion.persona, confirmacion_id)
    datos = confirmacion.datos
    if confirmacion.accion == _CREAR_LOTE:
        pedidas = [CambiosActividad.model_validate(a) for a in datos["actividades"]]
        creadas = await servicios.actividades.crear_lote(sesion.persona, pedidas, await servicios.nombres())
        sesion.anotar("actividad", f"{len(creadas)} nuevas", accion="crear", ids=creadas)
        return CambioMasivo(creadas=creadas)
    if confirmacion.accion == _REASIGNAR:
        hecha = await servicios.actividades.reasignar(datos["ids"], datos["de"], datos["a"])
        sesion.anotar(
            "actividad",
            f"{len(hecha.reasignadas)} reasignadas",
            accion="reasignar",
            de=datos["de"],
            a=datos["a"],
            ids=hecha.reasignadas,
            omitidas=hecha.omitidas,
        )
        return CambioMasivo(reasignacion=hecha)
    raise ErrorNegocio("Esa confirmación es de otra acción.")


class SeguimientoGuardado(Modelo):
    cambios: list[Cambio]
    expediente: DetalleExpediente


@CATALOGO.herramienta("Dar seguimiento a un expediente", efecto="cambio", permiso=Permiso.EXPEDIENTES_SEGUIR)
async def dar_seguimiento_expediente(
    sesion: Sesion,
    numero: Annotated[str, Field(min_length=1, max_length=60)],
    estado: Seguimiento | None = None,
    responsable_id: Annotated[int | None, Field(ge=1, description="`especialista_id` según consultar_equipo")] = None,
    nota: Annotated[str | None, Field(max_length=1_000)] = None,
) -> SeguimientoGuardado:
    """Asigna responsable, estado interno o nota a un expediente. No modifica E-SINAD."""
    responsable: UUID | None = None
    if responsable_id is not None:
        equipo = await sesion.servicios.equipo()
        responsable = next((p.id for p in equipo if p.especialista_id == responsable_id), None)
        if responsable is None:
            raise ErrorNegocio(f"No hay una persona del equipo con el número {responsable_id}. Usa consultar_equipo.")
    expediente, cambios = await sesion.servicios.expedientes.dar_seguimiento(
        sesion.persona, numero, estado=estado, responsable=responsable, nota=nota
    )
    sesion.anotar("expediente", expediente.numero, cambios=cambios)
    return SeguimientoGuardado(cambios=_listar(cambios), expediente=expediente)


class InstitucionGuardada(Modelo):
    cambios: Annotated[list[Cambio], Field(description="Valores anteriores, por si hay que revertir")]
    institucion: DetalleInstitucion


@CATALOGO.herramienta("Actualizar institución", efecto="cambio", permiso=Permiso.INSTITUCIONES_ESCRIBIR)
async def actualizar_institucion(
    sesion: Sesion,
    tipo: TipoInstitucion,
    id: Annotated[str, Field(min_length=1, max_length=200)],
    cambios: CambiosInstitucion,
) -> InstitucionGuardada:
    """Corrige datos de contacto, turnos, alumnos o docentes de una institución.

    No crea instituciones ni cambia a la persona que la dirige.
    """
    institucion, diferencias = await sesion.servicios.instituciones.editar(sesion.persona, tipo, id, cambios)
    sesion.anotar("institucion", f"{tipo}/{id}", cambios=diferencias)
    return InstitucionGuardada(cambios=_listar(diferencias), institucion=institucion)


class EliminacionPreparada(Modelo):
    confirmacion_id: UUID
    vence_en: datetime
    elementos: list[ElementoEliminable]
    indicacion: str = "Muestra esta lista a la persona. Llama a confirmar_eliminacion solo si ella lo aprueba."


@CATALOGO.herramienta("Preparar eliminación", efecto="cambio", prepara=True, permiso=Permiso.ACTIVIDADES_ESCRIBIR)
async def preparar_eliminacion(
    sesion: Sesion,
    tipo: Literal["actividad", "informe"],
    ids: Annotated[list[str], Field(min_length=1, max_length=20)],
    motivo: Annotated[str, Field(min_length=5, max_length=300)],
) -> EliminacionPreparada:
    """Muestra qué se eliminaría, sin eliminar nada. Devuelve una confirmación que vence en 10 minutos."""
    unicos = list(dict.fromkeys(ids))
    elementos = [await sesion.servicios.papelera.revisar(sesion.persona, tipo, i) for i in unicos]
    confirmacion = await sesion.servicios.controles.pedir_confirmacion(
        sesion.persona, _ELIMINAR, {"tipo": tipo, "ids": unicos, "motivo": motivo}
    )
    return EliminacionPreparada(confirmacion_id=confirmacion.id, vence_en=confirmacion.vence_en, elementos=elementos)


class EliminacionHecha(Modelo):
    eliminados: list[ElementoEliminado]
    errores: Annotated[dict[str, str], Field(description="Id y motivo de lo que no se pudo eliminar")]


@CATALOGO.herramienta("Confirmar eliminación", efecto="eliminacion", permiso=Permiso.ACTIVIDADES_ESCRIBIR)
async def confirmar_eliminacion(sesion: Sesion, confirmacion_id: UUID) -> EliminacionHecha:
    """Envía a la papelera lo que mostró preparar_eliminacion. Úsala solo después de que la persona lo apruebe."""
    confirmacion = await sesion.servicios.controles.usar_confirmacion(sesion.persona, confirmacion_id)
    if confirmacion.accion != _ELIMINAR:
        raise ErrorNegocio("Esa confirmación es de otra acción.")
    datos = confirmacion.datos
    tipo = cast(TipoEliminable, datos["tipo"])
    eliminados: list[ElementoEliminado] = []
    errores: dict[str, str] = {}
    for identificador in datos["ids"]:
        try:
            eliminados.append(
                await sesion.servicios.papelera.eliminar(sesion.persona, tipo, identificador, datos["motivo"])
            )
        except ErrorNegocio as error:
            errores[identificador] = str(error)
    sesion.anotar(
        tipo,
        ", ".join(e.id for e in eliminados) or "ninguno",
        accion="eliminar",
        motivo=datos["motivo"],
        papelera=[e.papelera_id for e in eliminados],
        errores=errores,
    )
    return EliminacionHecha(eliminados=eliminados, errores=errores)


@CATALOGO.herramienta("Restaurar elemento", efecto="cambio", permiso=Permiso.ACTIVIDADES_ESCRIBIR)
async def restaurar_elemento(
    sesion: Sesion, papelera_id: Annotated[str, Field(min_length=1, max_length=64)]
) -> ElementoEliminado:
    """Devuelve a su lugar un elemento de la papelera, con sus evidencias."""
    restaurado = await sesion.servicios.papelera.restaurar(sesion.persona, papelera_id)
    sesion.anotar(restaurado.tipo, restaurado.id, accion="restaurar", papelera=papelera_id)
    return restaurado
