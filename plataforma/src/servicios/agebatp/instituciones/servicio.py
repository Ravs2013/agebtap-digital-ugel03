"""Consultas y cambios sobre el directorio institucional."""

import asyncio
from collections.abc import Mapping
from datetime import datetime
from typing import Annotated, Any, Final

from google.cloud import firestore
from pydantic import Field

from agebatp.cache import CacheBreve
from agebatp.consulta import Fuente, Modelo, Pagina, mas_reciente
from agebatp.datos.firestore import INSTITUCIONES, Documento, en_transaccion, id_valido
from agebatp.errores import ErrorNegocio, NoEncontrado
from agebatp.personas.modelos import Persona, Rol, TipoInstitucion
from agebatp.personas.permisos import Permiso, exigir_institucion
from agebatp.privacidad import depurar, normalizar

CODIGOS: Final = ("codigoModular", "codigoModularAvanzado", "codigoModularInicialIntermedio", "codigoLocal")


class ResumenInstitucion(Modelo):
    tipo: TipoInstitucion
    id: str
    nombre: str
    gestion: str | None
    distrito: str | None
    director: str | None
    alumnos: int | None
    docentes: int | None
    ficha_pendiente: bool


class DetalleInstitucion(ResumenInstitucion):
    codigos: dict[str, str]
    direccion: str | None
    cargo_director: str | None
    correo_institucional: str | None
    telefono_institucional: str | None
    celular_director: str | None
    turnos: str | None
    docentes_nombrados: int | None
    docentes_contratados: int | None
    observaciones: str | None
    actualizado_en: datetime | None


class ResultadoInstituciones(Modelo):
    fuente: Fuente
    por_tipo: dict[str, int]
    alumnos: Annotated[int, Field(description="Suma de alumnos de las instituciones que informan ese dato")]
    sin_dato_de_alumnos: int
    instituciones: Pagina[ResumenInstitucion]


class CambiosInstitucion(Modelo):
    """Campos que se pueden escribir. Los que quedan vacíos no cambian."""

    direccion: Annotated[str | None, Field(max_length=300)] = None
    correo_institucional: Annotated[str | None, Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")] = None
    telefono_institucional: Annotated[str | None, Field(pattern=r"^[\d\s()+-]{6,20}$")] = None
    celular_director: Annotated[str | None, Field(pattern=r"^[\d\s+]{9,15}$")] = None
    turnos: Annotated[str | None, Field(max_length=120)] = None
    alumnos: Annotated[int | None, Field(ge=0, le=20_000)] = None
    docentes_nombrados: Annotated[int | None, Field(ge=0, le=2_000)] = None
    docentes_contratados: Annotated[int | None, Field(ge=0, le=2_000)] = None
    observaciones: Annotated[str | None, Field(max_length=2_000)] = None


_CAMPOS: Final = {
    "direccion": "direccion",
    "correo_institucional": "correoInstitucional",
    "telefono_institucional": "telefonoInstitucional",
    "celular_director": "celular",
    "turnos": "turnos",
    "alumnos": "alumnosCenso",
    "docentes_nombrados": "docentesNombrados",
    "docentes_contratados": "docentesContratados",
    "observaciones": "observaciones",
}


def _texto(valor: object) -> str | None:
    return str(valor).strip() or None if valor is not None else None


def _numero(valor: object) -> int | None:
    if isinstance(valor, bool) or valor is None:
        return None
    try:
        return int(float(str(valor).replace(",", "")))
    except ValueError:
        return None


def _director(datos: Mapping[str, Any]) -> str | None:
    completo = _texto(datos.get("directorNombreCompleto"))
    partes = (datos.get("nombres"), datos.get("apellidoPaterno"), datos.get("apellidoMaterno"))
    return completo or " ".join(str(p) for p in partes if p) or None


def leer_institucion(tipo: TipoInstitucion, identificador: str, datos: Mapping[str, Any]) -> ResumenInstitucion:
    return ResumenInstitucion(
        tipo=tipo,
        id=identificador,
        nombre=_texto(datos.get("nombre")) or "Sin nombre",
        gestion=_texto(datos.get("tipoGestion")),
        distrito=_texto(datos.get("distrito")),
        director=_director(datos),
        alumnos=_numero(datos.get("alumnosCenso")),
        docentes=_numero(datos.get("totalDocentes")),
        ficha_pendiente=bool(datos.get("fichaPendiente")),
    )


def _detalle(tipo: TipoInstitucion, identificador: str, datos: Mapping[str, Any]) -> DetalleInstitucion:
    actualizado = datos.get("updatedAt") or datos.get("actualizadoEn")
    turnos = datos.get("turnos")
    return DetalleInstitucion(
        **leer_institucion(tipo, identificador, datos).model_dump(),
        codigos={campo: str(datos[campo]) for campo in CODIGOS if datos.get(campo)},
        direccion=_texto(datos.get("direccion")),
        cargo_director=_texto(datos.get("cargo")),
        correo_institucional=_texto(datos.get("correoInstitucional")),
        telefono_institucional=_texto(datos.get("telefonoInstitucional")),
        celular_director=_texto(datos.get("celular")),
        turnos=", ".join(str(t) for t in turnos) if isinstance(turnos, list) else _texto(turnos),
        docentes_nombrados=_numero(datos.get("docentesNombrados")),
        docentes_contratados=_numero(datos.get("docentesContratados")),
        observaciones=depurar(datos.get("observaciones")),
        actualizado_en=actualizado if isinstance(actualizado, datetime) else None,
    )


class ServicioInstituciones:
    def __init__(self, cliente: firestore.AsyncClient) -> None:
        self._cliente = cliente
        self._cache: CacheBreve[TipoInstitucion, list[tuple[str, Documento]]] = CacheBreve(segundos=60)

    async def _leer(self, tipo: TipoInstitucion) -> list[tuple[str, Documento]]:
        async def cargar() -> list[tuple[str, Documento]]:
            return [(d.id, d.to_dict() or {}) async for d in self._cliente.collection(INSTITUCIONES[tipo]).stream()]

        return await self._cache.obtener(tipo, cargar)

    async def buscar(
        self,
        persona: Persona,
        *,
        tipo: TipoInstitucion | None = None,
        texto: str | None = None,
        distrito: str | None = None,
        gestion: str | None = None,
        solo_pendientes: bool = False,
        desde: int = 0,
        limite: int = 25,
    ) -> ResultadoInstituciones:
        """Para una dirección, el directorio contiene solo su institución."""
        tipos: list[TipoInstitucion] = [tipo] if tipo else ["CEBA", "CETPRO"]
        listas = await asyncio.gather(*(self._leer(t) for t in tipos))
        elegidas: list[ResumenInstitucion] = []
        documentos: list[Documento] = []
        for clase, lista in zip(tipos, listas, strict=True):
            for identificador, datos in lista:
                propia = (clase, identificador) == (persona.institucion_tipo, persona.institucion_id)
                if persona.rol is Rol.DIRECTOR and not propia:
                    continue
                institucion = leer_institucion(clase, identificador, datos)
                codigos = " ".join(str(datos.get(c) or "") for c in CODIGOS)
                if texto and normalizar(texto) not in normalizar(
                    f"{institucion.nombre} {institucion.director or ''} {codigos}"
                ):
                    continue
                if distrito and normalizar(distrito) != normalizar(institucion.distrito or ""):
                    continue
                if gestion and normalizar(gestion) not in normalizar(institucion.gestion or ""):
                    continue
                if solo_pendientes and not institucion.ficha_pendiente:
                    continue
                elegidas.append(institucion)
                documentos.append(datos)
        elegidas.sort(key=lambda i: normalizar(i.nombre))
        return ResultadoInstituciones(
            fuente=Fuente(
                sistema="Directorio institucional",
                origen=", ".join(f"Firestore/{INSTITUCIONES[t]}" for t in tipos),
                actualizado_en=mas_reciente(documentos, "updatedAt", "actualizadoEn"),
            ),
            por_tipo={t: sum(i.tipo == t for i in elegidas) for t in tipos},
            alumnos=sum(i.alumnos or 0 for i in elegidas),
            sin_dato_de_alumnos=sum(i.alumnos is None for i in elegidas),
            instituciones=Pagina[ResumenInstitucion].cortar(elegidas, desde, limite),
        )

    async def obtener(self, persona: Persona, tipo: TipoInstitucion, identificador: str) -> DetalleInstitucion:
        exigir_institucion(persona, Permiso.INSTITUCIONES_LEER, tipo, identificador)
        documento = await self._referencia(tipo, identificador).get()
        if not documento.exists:
            raise NoEncontrado(f"No existe el {tipo} {identificador}.")
        return _detalle(tipo, identificador, documento.to_dict() or {})

    async def editar(
        self, persona: Persona, tipo: TipoInstitucion, identificador: str, cambios: CambiosInstitucion
    ) -> tuple[DetalleInstitucion, dict[str, tuple[Any, Any]]]:
        exigir_institucion(persona, Permiso.INSTITUCIONES_ESCRIBIR, tipo, identificador)
        pedidos = {_CAMPOS[c]: v for c, v in cambios.model_dump(exclude_none=True).items()}
        if not pedidos:
            raise ErrorNegocio("Indica al menos un campo por cambiar.")
        referencia = self._referencia(tipo, identificador)

        async def aplicar(transaccion: firestore.AsyncTransaction) -> dict[str, tuple[Any, Any]]:
            documento = await referencia.get(transaction=transaccion)
            if not documento.exists:
                raise NoEncontrado(f"No existe el {tipo} {identificador}.")
            datos = documento.to_dict() or {}
            nuevos = dict(pedidos)
            if {"docentesNombrados", "docentesContratados"} & nuevos.keys():
                partes = ("docentesNombrados", "docentesContratados", "directivosJerarquicos")
                nuevos["totalDocentes"] = sum(_numero(nuevos.get(p, datos.get(p))) or 0 for p in partes)
                if tipo == "CETPRO":
                    nuevos["docentesCenso"] = nuevos["totalDocentes"]  # la web lee este espejo
            diferencias = {c: (datos.get(c), v) for c, v in nuevos.items() if datos.get(c) != v}
            if diferencias:
                transaccion.update(
                    referencia,
                    {c: v for c, (_, v) in diferencias.items()}
                    | {
                        "actualizadoPor": persona.nombre,
                        "actualizadoEn": firestore.SERVER_TIMESTAMP,
                        "updatedAt": firestore.SERVER_TIMESTAMP,
                    },
                )
            return diferencias

        diferencias = await en_transaccion(self._cliente, aplicar)
        self._cache.olvidar(tipo)
        return await self.obtener(persona, tipo, identificador), diferencias

    def _referencia(self, tipo: TipoInstitucion, identificador: str) -> firestore.AsyncDocumentReference:
        if not id_valido(identificador):
            raise NoEncontrado(f"No existe el {tipo} {identificador}.")
        return self._cliente.collection(INSTITUCIONES[tipo]).document(identificador)
