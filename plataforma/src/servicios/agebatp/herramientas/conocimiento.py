"""Herramientas de la capa semántica y de los documentos."""

from datetime import date, datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field

from agebatp.consulta import Modelo
from agebatp.documentos.busqueda import FiltroDocumentos, LecturaDocumento, ResultadoDocumentos
from agebatp.documentos.modelos import TipoDocumento
from agebatp.errores import ErrorNegocio
from agebatp.herramientas import CATALOGO
from agebatp.herramientas.sesion import Sesion
from agebatp.personas.permisos import Permiso
from agebatp.semantica.calculo import Pedido
from agebatp.semantica.catalogo import Decision
from agebatp.semantica.servicio import CalidadConcepto, DetalleConcepto, ResultadoIndicador, ResumenConcepto

_DECIDIR = "decidir_concepto"

type Concepto = Annotated[
    str, Field(pattern=r"^[a-z][a-z0-9_]{2,59}$", description="`id` según consultar_conceptos, como expediente_vencido")
]


class ResultadoConceptos(Modelo):
    conceptos: list[ResumenConcepto]
    detalle: Annotated[DetalleConcepto | None, Field(description="Solo si se pidió un concepto por su id")] = None
    indicacion: str | None = None


@CATALOGO.herramienta("Consultar definiciones", permiso=Permiso.CONCEPTOS_LEER)
async def consultar_conceptos(
    sesion: Sesion,
    texto: Annotated[str | None, Field(min_length=2, max_length=120, description="Palabras del nombre")] = None,
    concepto: Annotated[Concepto | None, Field(description="Id exacto, para ver su regla y sus fuentes")] = None,
) -> ResultadoConceptos:
    """Qué significa cada término del área, con una sola definición: vencido, atrasada, cobertura, matrícula y otros.

    Sin argumentos lista todos. Con `concepto` muestra la regla exacta, los campos que usa, quién la aprobó y qué falta
    decidir. La cifra se pide con consultar_indicador.
    """
    if concepto:
        detalle = await sesion.servicios.semantica.detallar(concepto)
        sesion.detalle |= {"concepto": concepto, "encontrados": 1}
        return ResultadoConceptos(conceptos=[], detalle=detalle)
    conceptos = await sesion.servicios.semantica.buscar(texto)
    sesion.detalle |= {"texto": texto, "encontrados": len(conceptos)}
    return ResultadoConceptos(
        conceptos=conceptos,
        indicacion=None
        if conceptos
        else "Ese término no tiene una definición. Dilo así y no inventes una. Sin argumentos se listan todos.",
    )


@CATALOGO.herramienta("Consultar indicador", permiso=Permiso.CONCEPTOS_LEER)
async def consultar_indicador(
    sesion: Sesion,
    concepto: Concepto,
    inicio: Annotated[date | None, Field(description="Primer día del periodo")] = None,
    fin: Annotated[date | None, Field(description="Último día del periodo")] = None,
    filtros: Annotated[
        dict[str, str] | None, Field(description='Dimensión y valor, por ejemplo {"distrito": "Breña"}')
    ] = None,
    desglosar_por: Annotated[str | None, Field(description="Una dimensión del concepto")] = None,
    ejemplos: Annotated[int, Field(ge=0, le=50, description="Cuántos registros mostrar de los que cumplen")] = 5,
) -> ResultadoIndicador:
    """Calcula una cifra del área con su definición única, su fuente y la fecha de los datos.

    Úsala para cuántos, qué porcentaje o qué promedio: expedientes vencidos, actividades atrasadas, cobertura de
    monitoreo, matrícula y otros. Sin periodo toma todo lo registrado.
    """
    resultado = await sesion.servicios.semantica.consultar(
        sesion.persona,
        concepto,
        Pedido(inicio=inicio, fin=fin, filtros=filtros or {}, desglose=desglosar_por, ejemplos=ejemplos),
        await sesion.servicios.nombres(),
    )
    sesion.detalle |= {
        "concepto": concepto,
        "version": resultado.version,
        "oficial": resultado.oficial,
        "valor": resultado.valor,
    }
    return resultado


class ResultadoCalidad(Modelo):
    conceptos: list[CalidadConcepto]


@CATALOGO.herramienta("Consultar calidad de los datos", permiso=Permiso.CONCEPTOS_LEER)
async def consultar_calidad(sesion: Sesion, concepto: Concepto | None = None) -> ResultadoCalidad:
    """Datos por corregir que afectan a los indicadores: fechas que faltan, valores imposibles o registros incompletos.

    Muestra cuántos registros incumplen cada regla y el id de los primeros, para corregirlos en su sistema de origen.
    """
    return ResultadoCalidad(
        conceptos=await sesion.servicios.semantica.calidad(sesion.persona, concepto, await sesion.servicios.nombres())
    )


class RevisionConcepto(Modelo):
    concepto: DetalleConcepto
    decidido: bool
    cifra_de_hoy: Annotated[ResultadoIndicador | None, Field(description="Vacía si tu rol no lee esa fuente")] = None
    cifra_anterior: Annotated[ResultadoIndicador | None, Field(description="Con la versión que reemplazaría")] = None
    confirmacion_id: UUID | None = None
    vence_en: datetime | None = None
    indicacion: str | None = None


@CATALOGO.herramienta("Revisar una definición", efecto="cambio", prepara=True, permiso=Permiso.CONCEPTOS_APROBAR)
async def revisar_concepto(
    sesion: Sesion,
    concepto: Concepto,
    decision: Annotated[
        Literal["aprobado", "rechazado"] | None, Field(description="Vacío para solo ver la versión por decidir")
    ] = None,
    comentario: Annotated[
        str | None, Field(max_length=500, description="Obligatorio al rechazar: qué hay que cambiar")
    ] = None,
    confirmacion_id: Annotated[UUID | None, Field(description="La que devolvió la llamada anterior")] = None,
) -> RevisionConcepto:
    """Aprueba o rechaza una definición propuesta, en dos pasos.

    Primero, con `decision`, muestra la definición, la cifra que da hoy y a qué otros conceptos afecta, sin decidir
    nada. Después de que la persona lo apruebe, se llama otra vez con `confirmacion_id` y se registra.
    """
    servicios, persona = sesion.servicios, sesion.persona
    if confirmacion_id is not None:
        confirmacion = await servicios.controles.usar_confirmacion(persona, confirmacion_id)
        datos = confirmacion.datos
        if confirmacion.accion != _DECIDIR or datos["concepto"] != concepto:
            raise ErrorNegocio("Esa confirmación es de otra acción.")
        detalle = await servicios.semantica.decidir(persona, **datos)
        sesion.anotar("concepto", concepto, version=datos["version"], decision=datos["decision"])
        return RevisionConcepto(concepto=detalle, decidido=True)

    if decision == "rechazado" and not comentario:
        raise ErrorNegocio("Para rechazar, escribe en `comentario` qué hay que cambiar.")
    detalle, version, cifra, anterior = await servicios.semantica.por_decidir(
        persona, concepto, await servicios.nombres()
    )
    if decision is None:
        return RevisionConcepto(concepto=detalle, decidido=False, cifra_de_hoy=cifra, cifra_anterior=anterior)
    elegida: Decision = decision
    pedida = await servicios.controles.pedir_confirmacion(
        persona,
        _DECIDIR,
        {
            "concepto": concepto,
            "version": version.version,
            "huella": version.huella,
            "decision": elegida,
            "comentario": comentario,
        },
    )
    return RevisionConcepto(
        concepto=detalle,
        decidido=False,
        cifra_de_hoy=cifra,
        cifra_anterior=anterior,
        confirmacion_id=pedida.id,
        vence_en=pedida.vence_en,
        indicacion="Muestra la definición, su regla y la cifra. Confirma solo si la persona lo aprueba.",
    )


@CATALOGO.herramienta("Buscar en documentos", permiso=Permiso.DOCUMENTOS_LEER, texto_ajeno=True)
async def buscar_documentos(
    sesion: Sesion,
    consulta: Annotated[
        str, Field(min_length=3, max_length=500, description="La pregunta completa, no solo palabras sueltas")
    ],
    tipo: TipoDocumento | None = None,
    expediente: Annotated[str | None, Field(max_length=60, description="Solo documentos que citan ese número")] = None,
    documento_id: Annotated[UUID | None, Field(description="Buscar dentro de un solo documento")] = None,
    limite: Annotated[int, Field(ge=1, le=15)] = 6,
) -> ResultadoDocumentos:
    """Busca en el contenido de normas, guías, oficios, actas e informes, también en los escaneados.

    Devuelve los fragmentos que responden la pregunta, con su documento, sección y página para citarlos. Entiende
    sinónimos y también encuentra números exactos de norma o de expediente.
    """
    resultado = await sesion.servicios.documentos.buscar(
        sesion.persona, consulta, FiltroDocumentos(tipo=tipo, documento_id=documento_id, expediente=expediente), limite
    )
    sesion.detalle |= {
        "fragmentos": len(resultado.fragmentos),
        "documentos": sorted({str(f.documento_id) for f in resultado.fragmentos}),
    }
    return resultado


@CATALOGO.herramienta("Leer documento", permiso=Permiso.DOCUMENTOS_LEER, texto_ajeno=True)
async def leer_documento(
    sesion: Sesion,
    documento_id: UUID,
    desde: Annotated[int, Field(ge=1, description="Parte inicial: usa `orden` o `siguiente`")] = 1,
    limite: Annotated[int, Field(ge=1, le=20)] = 8,
) -> LecturaDocumento:
    """Lee un documento en orden, por partes, para ver el contexto de un fragmento o resumirlo completo."""
    lectura = await sesion.servicios.documentos.leer(sesion.persona, documento_id, desde, limite)
    sesion.detalle["consultado"] = f"documento/{documento_id}"
    return lectura
