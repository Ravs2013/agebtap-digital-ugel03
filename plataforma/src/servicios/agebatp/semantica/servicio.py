"""Consulta, comprobación y aprobación de conceptos para cualquier canal: MCP, tareas y línea de comandos."""

import re
from collections.abc import Mapping, Sequence
from datetime import date, datetime, timedelta
from typing import Annotated, Any

from google.cloud import firestore
from pydantic import Field

from agebatp.consulta import Modelo
from agebatp.datos.postgres import Conexion, Piscina
from agebatp.errores import ErrorNegocio, NoEncontrado
from agebatp.personas.modelos import Persona
from agebatp.personas.permisos import Permiso, exigir, puede
from agebatp.privacidad import normalizar
from agebatp.semantica.calculo import (
    Calculo,
    FuenteConsultada,
    Lecturas,
    Pedido,
    ResultadoValidacion,
    acepta_periodo,
    calcular,
    fuentes_de,
)
from agebatp.semantica.catalogo import Catalogo, Decision, Estado, Version, decidir
from agebatp.semantica.contrato import Contrato
from agebatp.semantica.fuentes import FUENTES
from agebatp.tiempo import ahora

_SIN_APROBAR = "Definición propuesta, sin aprobar. Sirve para trabajar, pero no la presentes como cifra oficial."


class ResumenConcepto(Modelo):
    id: str
    nombre: str
    area: str
    definicion: str
    unidad: str
    version: int
    oficial: Annotated[bool, Field(description="Aprobado, junto con todos los conceptos de los que depende")]


class Aprobacion(Modelo):
    estado: Estado
    por: str | None
    en: datetime | None
    comentario: str | None


class CampoUsado(Modelo):
    fuente: str
    campo: str
    descripcion: str
    origen: Annotated[str, Field(description="Tabla o colección, y el campo físico")]


class DetalleConcepto(ResumenConcepto):
    sinonimos: list[str]
    base_legal: str | None
    conflicto: Annotated[str | None, Field(description="Versiones distintas que esta definición reemplaza")]
    por_decidir: str | None
    calculo: str
    poblacion: str
    regla: Annotated[str, Field(description="Regla exacta que se ejecuta")]
    valor: str | None
    parametros: dict[str, int]
    dimensiones: list[str]
    acepta_periodo: bool
    depende_de: list[str]
    lo_usan: list[str]
    campos: list[CampoUsado]
    validaciones: list[str]
    aprobacion: Aprobacion
    version_pendiente: Annotated[int | None, Field(description="Versión más nueva que espera decisión")]


class ResultadoIndicador(Calculo):
    concepto: str
    nombre: str
    version: int
    oficial: bool
    avisos: Annotated[list[str], Field(description="Explícalos junto con la cifra")]
    definicion: str
    unidad: str
    base_legal: str | None
    inicio: date | None
    fin: date | None
    filtros: dict[str, str]
    desglosado_por: str | None
    fuentes: list[FuenteConsultada]
    calculado_en: datetime


class CalidadConcepto(Modelo):
    concepto: str
    nombre: str
    evaluados: int
    sin_dato: int
    validaciones: list[ResultadoValidacion]


def _campos(contrato: Contrato, catalogo: Mapping[str, Contrato]) -> list[CampoUsado]:
    """Campos que nombra el contrato o cualquiera de los conceptos de los que depende."""
    texto = " ".join(
        contrato.expresiones() + [e for d in contrato.depende_de if d in catalogo for e in catalogo[d].expresiones()]
    )
    palabras = set(re.findall(r"\w+", texto))
    return [
        CampoUsado(
            fuente=nombre,
            campo=campo,
            descripcion=columna.descripcion,
            origen=f"{FUENTES[nombre].sistema}: {FUENTES[nombre].origen} ({columna.campo})",
        )
        for nombre in contrato.fuentes
        for campo, columna in FUENTES[nombre].columnas.items()
        if campo in palabras
    ]


def avisos_de(oficial: bool, contrato: Contrato, resultado: Calculo, fuentes: Sequence[FuenteConsultada]) -> list[str]:
    avisos = [] if oficial else [_SIN_APROBAR]
    if resultado.valor is None:
        avisos.append("No hay registros con los que calcular este valor. No es lo mismo que cero.")
    if resultado.sin_dato:
        avisos.append(f"A {resultado.sin_dato} registros les falta un dato y no se pudo saber si cumplen.")
    if resultado.sin_fecha:
        avisos.append(f"{resultado.sin_fecha} registros no tienen fecha y quedaron fuera del periodo.")
    if incumplen := [v for v in resultado.validaciones if v.incumplen]:
        detalle = "; ".join(f"{v.descripcion}: {v.incumplen} no cumplen" for v in incumplen)
        avisos.append(f"Hay datos por corregir. {detalle}.")
    limite = ahora() - timedelta(hours=contrato.antiguedad_maxima_horas)
    for nombre, fuente in zip(contrato.fuentes, fuentes, strict=True):
        if FUENTES[nombre].sincronizacion and (fuente.ultima_copia is None or fuente.ultima_copia < limite):
            avisos.append(f"La copia de {fuente.sistema} tiene más de {contrato.antiguedad_maxima_horas} horas.")
    return avisos


class ServicioSemantico:
    def __init__(self, piscina: Piscina, cliente: firestore.AsyncClient) -> None:
        self._piscina = piscina
        self._cliente = cliente

    async def catalogo(self) -> Catalogo:
        async with self._piscina.connection() as conexion:
            return await Catalogo.leer(conexion)

    @staticmethod
    def _resumen(catalogo: Catalogo, version: Version) -> dict[str, Any]:
        contrato = version.contrato
        return {
            **contrato.model_dump(include={"id", "nombre", "area", "definicion", "unidad"}),
            "version": version.version,
            "oficial": catalogo.oficial(version),
        }

    async def buscar(self, texto: str | None) -> list[ResumenConcepto]:
        """Conceptos que contienen todas las palabras; los que coinciden en el nombre o un sinónimo van primero."""
        catalogo = await self.catalogo()
        palabras = [p.rstrip("s") for p in normalizar(texto or "").replace("_", " ").split() if len(p) > 2]
        encontrados: list[tuple[int, ResumenConcepto]] = []
        for version in catalogo.vigentes.values():
            c = version.contrato
            nombres = normalizar(" ".join([c.id.replace("_", " "), c.nombre, *c.sinonimos]))
            todo = f"{nombres} {normalizar(f'{c.area} {c.definicion}')}"
            if all(p in todo for p in palabras):
                orden = 0 if all(p in nombres for p in palabras) else 1
                encontrados.append((orden, ResumenConcepto(**self._resumen(catalogo, version))))
        return [c for _, c in sorted(encontrados, key=lambda e: (e[0], e[1].area, e[1].nombre))]

    async def detallar(self, identificador: str) -> DetalleConcepto:
        catalogo = await self.catalogo()
        version = catalogo.obtener(identificador)
        return self.describir(catalogo, version)

    def describir(self, catalogo: Catalogo, version: Version) -> DetalleConcepto:
        contrato = version.contrato
        pendiente = catalogo.conceptos[contrato.id].pendiente
        return DetalleConcepto(
            **self._resumen(catalogo, version),
            **contrato.model_dump(
                include={
                    "sinonimos",
                    "base_legal",
                    "conflicto",
                    "por_decidir",
                    "calculo",
                    "poblacion",
                    "regla",
                    "valor",
                    "parametros",
                }
            ),
            depende_de=contrato.depende_de,
            lo_usan=catalogo.dependientes(contrato.id),
            dimensiones=list(contrato.dimensiones),
            acepta_periodo=acepta_periodo(contrato),
            campos=_campos(contrato, catalogo.contratos),
            validaciones=[v.descripcion for v in contrato.validaciones],
            aprobacion=Aprobacion(
                estado=version.estado, por=version.decidido_por, en=version.decidido_en, comentario=version.comentario
            ),
            version_pendiente=pendiente.version if pendiente and pendiente.version != version.version else None,
        )

    async def consultar(
        self, persona: Persona, identificador: str, pedido: Pedido, nombres: Mapping[int, str]
    ) -> ResultadoIndicador:
        async with self._piscina.connection() as conexion:
            catalogo = await Catalogo.leer(conexion)
        version = catalogo.obtener(identificador)
        for fuente in version.contrato.fuentes:
            exigir(persona, FUENTES[fuente].permiso)
        return await self._calcular(catalogo, version, pedido, Lecturas(self._cliente, nombres))

    async def _calcular(
        self, catalogo: Catalogo, version: Version, pedido: Pedido, lecturas: Lecturas
    ) -> ResultadoIndicador:
        contrato = version.contrato
        # Firestore se lee antes de tomar una conexión, para no retenerla mientras tanto.
        for fuente in contrato.fuentes:
            await lecturas.obtener(fuente)
        async with self._piscina.connection() as conexion:
            resultado = await calcular(conexion, contrato, catalogo.contratos, pedido, lecturas)
            fuentes = await fuentes_de(conexion, contrato.fuentes, lecturas)
        oficial = catalogo.oficial(version)
        return ResultadoIndicador(
            **resultado.model_dump(),
            concepto=contrato.id,
            nombre=contrato.nombre,
            version=version.version,
            oficial=oficial,
            avisos=avisos_de(oficial, contrato, resultado, fuentes),
            definicion=contrato.definicion,
            unidad=contrato.unidad,
            base_legal=contrato.base_legal,
            inicio=pedido.inicio,
            fin=pedido.fin,
            filtros=dict(pedido.filtros),
            desglosado_por=pedido.desglose,
            fuentes=fuentes,
            calculado_en=ahora(),
        )

    async def calidad(
        self, persona: Persona, identificador: str | None, nombres: Mapping[int, str]
    ) -> list[CalidadConcepto]:
        """Validaciones de los conceptos que la persona puede consultar, con los registros por corregir."""
        catalogo = await self.catalogo()
        if identificador:
            elegidos = [catalogo.obtener(identificador)]
            for fuente in elegidos[0].contrato.fuentes:
                exigir(persona, FUENTES[fuente].permiso)
        else:
            elegidos = [
                v
                for v in catalogo.calculables
                if v.contrato.validaciones and all(puede(persona, FUENTES[f].permiso) for f in v.contrato.fuentes)
            ]
        lecturas = Lecturas(self._cliente, nombres)
        revisados = []
        for version in elegidos:
            r = await self._calcular(catalogo, version, Pedido(), lecturas)
            revisados.append(
                CalidadConcepto(
                    concepto=r.concepto,
                    nombre=r.nombre,
                    evaluados=r.evaluados,
                    sin_dato=r.sin_dato,
                    validaciones=r.validaciones,
                )
            )
        return revisados

    async def por_decidir(
        self, persona: Persona, identificador: str, nombres: Mapping[int, str]
    ) -> tuple[DetalleConcepto, Version, ResultadoIndicador | None, ResultadoIndicador | None]:
        """La versión que espera decisión, su cifra de hoy y la de la versión que reemplazaría."""
        catalogo = await self.catalogo()
        concepto = catalogo.conceptos.get(identificador)
        if concepto is None:
            raise NoEncontrado(f"No hay un concepto «{identificador}». Búscalo con consultar_conceptos.")
        if (nueva := concepto.pendiente) is None:
            raise ErrorNegocio(f"«{identificador}» no tiene una versión por decidir.")
        if faltan := [d for d in nueva.contrato.depende_de if not catalogo.completo(d)]:
            raise ErrorNegocio(f"Antes hay que corregir la definición de {', '.join(faltan)}, que fue rechazada.")
        actual = concepto.vigente
        cifra = anterior = None
        if all(puede(persona, FUENTES[f].permiso) for f in nueva.contrato.fuentes):
            lecturas = Lecturas(self._cliente, nombres)
            cifra = await self._calcular(catalogo, nueva, Pedido(), lecturas)
            if actual is not None and actual.version != nueva.version:
                anterior = await self._calcular(catalogo, actual, Pedido(), lecturas)
        return self.describir(catalogo, nueva), nueva, cifra, anterior

    async def decidir(
        self, persona: Persona, *, concepto: str, version: int, huella: str, decision: Decision, comentario: str | None
    ) -> DetalleConcepto:
        exigir(persona, Permiso.CONCEPTOS_APROBAR)
        async with self._piscina.connection() as conexion:
            await decidir(
                conexion,
                concepto=concepto,
                version=version,
                huella=huella,
                decision=decision,
                persona=persona.id,
                comentario=comentario,
            )
            catalogo = await Catalogo.leer(conexion)
        decidida = next(v for v in catalogo.conceptos[concepto].versiones if v.version == version)
        return self.describir(catalogo, decidida)


async def nombres_del_equipo(conexion: Conexion) -> dict[int, str]:
    cursor = await conexion.execute("SELECT especialista_id, nombre FROM personas WHERE especialista_id IS NOT NULL")
    return {f["especialista_id"]: f["nombre"] for f in await cursor.fetchall()}
