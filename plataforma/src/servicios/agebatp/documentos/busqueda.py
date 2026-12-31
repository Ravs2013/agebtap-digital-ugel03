"""Búsqueda en documentos: por significado, por palabras y por códigos, ordenada por relevancia y con cita."""

import asyncio
import logging
import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from typing import Annotated, Any, Final, Protocol
from uuid import UUID

from pydantic import Field

from agebatp.consulta import Modelo
from agebatp.datos.postgres import Conexion, Piscina
from agebatp.documentos.ingesta import Vectorizador, como_vector
from agebatp.documentos.modelos import Acceso, TipoDocumento, accesos_de
from agebatp.errores import NoEncontrado
from agebatp.personas.modelos import Persona

_POR_VIA: Final = 40
_PARA_ORDENAR: Final = 40
_CONSTANTE_RRF: Final = 60
_POR_DOCUMENTO: Final = 4
_SEGUNDOS_VECTOR: Final = 8
_CODIGO: Final = re.compile(r"(?=[^\s]*\d)[A-Za-z0-9][A-Za-z0-9./-]{3,58}[A-Za-z0-9]")

_registro = logging.getLogger(__name__)


class Ordenador(Protocol):
    async def puntuar(self, consulta: str, textos: Sequence[tuple[str, str]]) -> list[float]: ...


class FragmentoEncontrado(Modelo):
    documento_id: UUID
    orden: Annotated[int, Field(description="Posición en el documento; sirve para leer_documento")]
    titulo: str
    tipo: TipoDocumento
    fecha: date | None
    seccion: str | None
    pagina_inicio: int | None
    pagina_fin: int | None
    texto: str
    relevancia: Annotated[float | None, Field(description="De 0 a 1; vacía si no se pudo ordenar por relevancia")]
    cita: Annotated[str, Field(description="Escríbela junto a lo que afirmes con este fragmento")]


class ResultadoDocumentos(Modelo):
    encontrados: int
    fragmentos: list[FragmentoEncontrado]
    avisos: list[str]


class ParteDocumento(Modelo):
    orden: int
    seccion: str | None
    pagina_inicio: int | None
    pagina_fin: int | None
    texto: str


class LecturaDocumento(Modelo):
    documento_id: UUID
    titulo: str
    tipo: TipoDocumento
    fecha: date | None
    expedientes: list[str]
    paginas: int | None
    paginas_ocr: Annotated[int, Field(description="Páginas escaneadas; su texto puede tener errores de lectura")]
    avisos: list[str]
    total_de_partes: int
    siguiente: Annotated[int | None, Field(description="Valor de `desde` para seguir leyendo")]
    partes: list[ParteDocumento]


@dataclass(frozen=True)
class FiltroDocumentos:
    tipo: TipoDocumento | None = None
    documento_id: UUID | None = None
    expediente: str | None = None


_FILTRO: Final = """d.acceso = ANY(%(accesos)s)
      AND (%(tipo)s::text IS NULL OR d.tipo = %(tipo)s)
      AND (%(documento_id)s::uuid IS NULL OR d.id = %(documento_id)s)
      AND (%(expediente)s::text IS NULL OR upper(%(expediente)s) = ANY(d.expedientes))"""

# El acceso se filtra dentro de cada vía: un fragmento que la persona no puede leer nunca sale de la base.
_VIA_SIGNIFICADO: Final = f"""
    SELECT f.id FROM fragmentos f JOIN documentos d ON d.id = f.documento_id
    WHERE {_FILTRO} AND d.modelo = %(modelo)s
    ORDER BY f.vector <=> %(vector)s::vector LIMIT %(por_via)s"""
_VIA_PALABRAS: Final = f"""
    SELECT f.id FROM fragmentos f JOIN documentos d ON d.id = f.documento_id,
         (SELECT replace(plainto_tsquery('espanol', %(consulta)s)::text, '&', '|')::tsquery AS q) c
    WHERE {_FILTRO} AND f.palabras @@ c.q
    ORDER BY ts_rank_cd(f.palabras, c.q, 1) DESC, f.id LIMIT %(por_via)s"""
_VIA_CODIGOS: Final = f"""
    SELECT f.id FROM fragmentos f JOIN documentos d ON d.id = f.documento_id
    WHERE {_FILTRO} AND upper(f.texto) LIKE ANY(%(codigos)s)
    ORDER BY d.fecha DESC NULLS LAST, f.id LIMIT %(por_via)s"""


def codigos_de(consulta: str) -> list[str]:
    """Números de norma, oficio o expediente. Se buscan tal cual, porque por significado no se distinguen."""
    encontrados = [c for c in _CODIGO.findall(consulta) if sum(x.isdigit() for x in c) >= 2]
    return [f"%{re.sub(r'([%_\\])', r'\\\1', c.upper())}%" for c in dict.fromkeys(encontrados)][:5]


def fundir(vias: Sequence[Sequence[int]]) -> list[int]:
    """Une las listas por posición (RRF): lo que aparece arriba en varias queda primero."""
    puntos: Counter[int] = Counter()
    for via in vias:
        for posicion, identificador in enumerate(via, 1):
            puntos[identificador] += 1 / (_CONSTANTE_RRF + posicion)  # type: ignore[assignment]
    return sorted(puntos, key=lambda i: (-puntos[i], i))


def citar(titulo: str, seccion: str | None, inicio: int | None, fin: int | None) -> str:
    paginas = None if inicio is None else f"p. {inicio}" if inicio == fin else f"pp. {inicio}-{fin}"
    return ", ".join(p for p in (titulo, seccion, paginas) if p)


class ServicioDocumentos:
    def __init__(
        self, piscina: Piscina, vectores: Vectorizador, ordenador: Ordenador | None, relevancia_minima: float
    ) -> None:
        self._piscina = piscina
        self._vectores = vectores
        self._ordenador = ordenador
        self._minima = relevancia_minima

    async def buscar(
        self, persona: Persona, consulta: str, filtro: FiltroDocumentos, limite: int
    ) -> ResultadoDocumentos:
        return await self.buscar_con_acceso(accesos_de(persona), consulta, filtro, limite)

    async def buscar_con_acceso(
        self, accesos: Sequence[Acceso], consulta: str, filtro: FiltroDocumentos, limite: int, *, ordenar: bool = True
    ) -> ResultadoDocumentos:
        avisos: list[str] = []
        vector: list[float] | None = None
        try:
            vector = await asyncio.wait_for(self._vectores.de_consulta(consulta), _SEGUNDOS_VECTOR)
        except Exception:
            # Una caída del modelo no debe dejar sin búsqueda: quedan las palabras y los códigos.
            _registro.exception("No se pudo calcular el vector de la consulta")
            avisos.append("La búsqueda por significado no responde. Estos resultados son solo por palabras.")

        async with self._piscina.connection() as conexion:
            candidatos = await self._candidatos(conexion, accesos, consulta, filtro, vector)
        puntajes: list[float | None] = [None] * len(candidatos)
        if ordenar and candidatos and self._ordenador is not None:
            try:
                calculados = await self._ordenador.puntuar(
                    consulta, [(citar(c["titulo"], c["seccion"], None, None), c["texto"]) for c in candidatos]
                )
                pares = sorted(zip(calculados, candidatos, strict=True), key=lambda p: -p[0])
                pares = [p for p in pares if p[0] >= self._minima]
                candidatos, puntajes = [c for _, c in pares], [round(p, 3) for p, _ in pares]
            except Exception:
                _registro.exception("No se pudo ordenar por relevancia")
                avisos.append("No se pudo medir la relevancia. Comprueba que cada fragmento responda la pregunta.")
        elegidos = self._elegir(candidatos, puntajes, filtro, limite)
        if not elegidos:
            avisos.append("No hay evidencia en los documentos cargados. Dilo así, sin responder de memoria.")
        if any(c["estado"] == "revision" for c, _ in elegidos):
            avisos.append("Algún documento citado tiene páginas que no se pudieron leer.")
        return ResultadoDocumentos(
            encontrados=len(candidatos),
            fragmentos=[
                FragmentoEncontrado(
                    **{k: v for k, v in c.items() if k not in {"id", "estado"}},
                    relevancia=p,
                    cita=citar(c["titulo"], c["seccion"], c["pagina_inicio"], c["pagina_fin"]),
                )
                for c, p in elegidos
            ],
            avisos=avisos,
        )

    @staticmethod
    def _elegir(
        candidatos: Sequence[dict[str, Any]], puntajes: Sequence[float | None], filtro: FiltroDocumentos, limite: int
    ) -> list[tuple[dict[str, Any], float | None]]:
        """Limita cuántos fragmentos aporta cada documento, para que uno largo no tape a los demás."""
        por_documento: Counter[UUID] = Counter()
        elegidos = []
        for candidato, puntaje in zip(candidatos, puntajes, strict=True):
            documento = candidato["documento_id"]
            if filtro.documento_id is None and por_documento[documento] >= _POR_DOCUMENTO:
                continue
            por_documento[documento] += 1
            elegidos.append((candidato, puntaje))
            if len(elegidos) == limite:
                break
        return elegidos

    async def _candidatos(
        self,
        conexion: Conexion,
        accesos: Sequence[Acceso],
        consulta: str,
        filtro: FiltroDocumentos,
        vector: list[float] | None,
    ) -> list[dict[str, Any]]:
        parametros: dict[str, Any] = {
            "accesos": list(accesos),
            "tipo": filtro.tipo,
            "documento_id": filtro.documento_id,
            "expediente": filtro.expediente,
            "consulta": consulta,
            "codigos": codigos_de(consulta),
            "modelo": self._vectores.modelo,
            "vector": como_vector(vector) if vector else None,
            "por_via": _POR_VIA,
        }
        consultas = [_VIA_PALABRAS]
        if vector:
            consultas.append(_VIA_SIGNIFICADO)
        if parametros["codigos"]:
            consultas.append(_VIA_CODIGOS)
        # Con filtros, el índice sigue buscando hasta completar los resultados en vez de devolver menos.
        await conexion.execute("SET LOCAL hnsw.iterative_scan = 'strict_order'")
        await conexion.execute("SET LOCAL hnsw.ef_search = 100")
        vias = []
        for sentencia in consultas:
            cursor = await conexion.execute(sentencia, parametros)
            vias.append([f["id"] for f in await cursor.fetchall()])
        orden = fundir(vias)[:_PARA_ORDENAR]
        cursor = await conexion.execute(
            "SELECT f.id, f.documento_id, f.orden, d.titulo, d.tipo, d.fecha, d.estado, f.seccion, f.pagina_inicio, "
            "f.pagina_fin, f.texto FROM fragmentos f JOIN documentos d ON d.id = f.documento_id WHERE f.id = ANY(%s)",
            (orden,),
        )
        filas = {f["id"]: f for f in await cursor.fetchall()}
        return [filas[i] for i in orden if i in filas]

    async def leer(self, persona: Persona, documento: UUID, desde: int, limite: int) -> LecturaDocumento:
        async with self._piscina.connection() as conexion:
            cursor = await conexion.execute(
                "SELECT d.id AS documento_id, d.titulo, d.tipo, d.fecha, d.expedientes, d.paginas, d.paginas_ocr, "
                "d.avisos, (SELECT count(*) FROM fragmentos f WHERE f.documento_id = d.id) AS total_de_partes "
                "FROM documentos d WHERE d.id = %s AND d.acceso = ANY(%s)",
                (documento, accesos_de(persona)),
            )
            datos = await cursor.fetchone()
            if datos is None or not datos["total_de_partes"]:
                raise NoEncontrado("No existe ese documento, o tu rol no permite leerlo.")
            cursor = await conexion.execute(
                "SELECT orden, seccion, pagina_inicio, pagina_fin, texto FROM fragmentos "
                "WHERE documento_id = %s AND orden >= %s ORDER BY orden LIMIT %s",
                (documento, desde, limite),
            )
            partes = [ParteDocumento.model_validate(f) for f in await cursor.fetchall()]
        ultima = partes[-1].orden if partes else 0
        return LecturaDocumento(
            **datos, partes=partes, siguiente=ultima + 1 if partes and ultima < datos["total_de_partes"] else None
        )
