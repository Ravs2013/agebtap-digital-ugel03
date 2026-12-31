"""Producción semanal del equipo: lo que registra la web para cada semana ISO."""

from collections import defaultdict
from datetime import timedelta
from typing import Annotated, Any, Final

from google.cloud import firestore
from google.cloud.firestore_v1.field_path import FieldPath
from pydantic import Field

from agebatp.consulta import Fuente, Modelo, mas_reciente
from agebatp.datos.firestore import PRODUCCION, Documento
from agebatp.errores import ErrorNegocio
from agebatp.tiempo import es_semana, rango_semana, semana_iso

_MAXIMO_SEMANAS: Final = 53


class Conteo(Modelo):
    procesados: Annotated[int, Field(description="Movimientos de E-SINAD atendidos")] = 0
    informes: int = 0
    oficios: int = 0
    oficios_multiples: int = 0
    memorandums: int = 0

    @property
    def documentos(self) -> int:
        return self.informes + self.oficios + self.oficios_multiples + self.memorandums

    def __add__(self, otro: "Conteo") -> "Conteo":
        return Conteo(**{campo: getattr(self, campo) + getattr(otro, campo) for campo in Conteo.model_fields})


class ProduccionPersona(Modelo):
    especialista_id: int
    nombre: str | None
    conteo: Conteo
    documentos: Annotated[int, Field(description="Informes + oficios + oficios múltiples + memorándums")]


class ProduccionSemana(Modelo):
    semana: str
    conteo: Conteo
    documentos: int


class ResultadoProduccion(Modelo):
    fuente: Fuente
    semana_inicio: str
    semana_fin: str
    semanas_sin_registro: list[str]
    total: Conteo
    total_documentos: int
    por_persona: list[ProduccionPersona]
    por_semana: list[ProduccionSemana]


def _entero(valor: Any) -> int:
    return int(valor) if isinstance(valor, int | float) and not isinstance(valor, bool) else 0


def _conteo(entrada: Documento) -> Conteo:
    return Conteo(
        procesados=_entero(entrada.get("procesados")),
        informes=_entero(entrada.get("informes")),
        oficios=_entero(entrada.get("oficios")),
        oficios_multiples=_entero(entrada.get("oficiosMultiples")),
        memorandums=_entero(entrada.get("memorandums")),
    )


def _semanas_entre(inicio: str, fin: str) -> list[str]:
    lunes, ultimo = rango_semana(inicio)[0], rango_semana(fin)[0]
    semanas = []
    while lunes <= ultimo:
        semanas.append(semana_iso(lunes))
        lunes += timedelta(days=7)
    return semanas


class ServicioProduccion:
    def __init__(self, cliente: firestore.AsyncClient) -> None:
        self._cliente = cliente

    async def consultar(self, inicio: str, fin: str, especialista_id: int | None) -> ResultadoProduccion:
        if not (es_semana(inicio) and es_semana(fin)):
            raise ErrorNegocio("Escribe las semanas en formato ISO, por ejemplo 2026-W23.")
        semanas = _semanas_entre(inicio, fin)
        if not 1 <= len(semanas) <= _MAXIMO_SEMANAS:
            raise ErrorNegocio(f"El periodo debe tener entre 1 y {_MAXIMO_SEMANAS} semanas, en orden.")

        coleccion = self._cliente.collection(PRODUCCION)
        consulta = (
            coleccion.order_by(FieldPath.document_id())
            .start_at({FieldPath.document_id(): coleccion.document(inicio)})
            .end_at({FieldPath.document_id(): coleccion.document(fin)})
        )
        personas: dict[int, Conteo] = defaultdict(Conteo)
        nombres: dict[int, str] = {}
        por_semana: list[ProduccionSemana] = []
        documentos: list[Documento] = []
        async for documento in consulta.stream():
            datos = documento.to_dict() or {}
            documentos.append(datos)
            subtotal = Conteo()
            for entrada in datos.get("entries") or []:
                identificador = _entero(entrada.get("personId"))
                if especialista_id is not None and identificador != especialista_id:
                    continue
                conteo = _conteo(entrada)
                personas[identificador] += conteo
                subtotal += conteo
                if entrada.get("nombre"):
                    nombres[identificador] = str(entrada["nombre"])
            por_semana.append(ProduccionSemana(semana=documento.id, conteo=subtotal, documentos=subtotal.documentos))

        total = sum(personas.values(), Conteo())
        registradas = {s.semana for s in por_semana}
        return ResultadoProduccion(
            fuente=Fuente(
                sistema="Producción semanal",
                origen=f"Firestore/{PRODUCCION}",
                actualizado_en=mas_reciente(documentos, "updatedAt"),
            ),
            semana_inicio=inicio,
            semana_fin=fin,
            semanas_sin_registro=[s for s in semanas if s not in registradas],
            total=total,
            total_documentos=total.documentos,
            por_persona=[
                ProduccionPersona(especialista_id=i, nombre=nombres.get(i), conteo=c, documentos=c.documentos)
                for i, c in sorted(personas.items())
            ],
            por_semana=por_semana,
        )
