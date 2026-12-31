"""Lectura de las semanas de E-SINAD que guarda la web.

La web guarda de cada movimiento solo la persona y una clave con siete campos unidos por barras verticales.
Aquí se recuperan esos campos, porque sin ellos no hay expediente que consultar.
"""

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Final

from agebatp.privacidad import normalizar
from agebatp.tiempo import leer_fecha

_CAMPOS_CLAVE: Final = (
    "expediente",
    "etapa",
    "tipoDocumento",
    "fechaDerivacion",
    "fechaIngreso",
    "destino",
    "remiteOficina",
)


@dataclass(frozen=True)
class Movimiento:
    clave: str
    numero: str
    especialista_id: int | None
    etapa: str | None
    tipo_documento: str | None
    fecha_ingreso: date | None
    fecha_derivacion: date | None
    destino: str | None
    oficina_remitente: str | None
    especialista: str | None = None  # como lo escribe E-SINAD; la web no lo guarda


@dataclass(frozen=True)
class DocumentoEmitido:
    documento: str
    categoria: str
    numero: str | None
    especialista_id: int | None
    asunto: str | None
    fecha_derivacion: date | None
    destino: str | None
    especialista: str | None = None


@dataclass
class DatosExpediente:
    numero: str
    asunto: str | None = None
    remitente: str | None = None
    fecha_ingreso: date | None = None

    @property
    def texto_busqueda(self) -> str:
        return normalizar(" ".join(filter(None, (self.numero, self.asunto, self.remitente))))


@dataclass
class Semana:
    id: str
    huella: str
    movimientos: dict[str, Movimiento] = field(default_factory=dict)
    documentos: dict[str, DocumentoEmitido] = field(default_factory=dict)
    expedientes: dict[str, DatosExpediente] = field(default_factory=dict)
    rechazados: int = 0

    def anotar(self, numero: str, asunto: str | None, remitente: str | None, ingreso: date | None) -> None:
        dato = self.expedientes.setdefault(numero, DatosExpediente(numero))
        dato.asunto = dato.asunto or asunto
        dato.remitente = dato.remitente or remitente
        if ingreso and (dato.fecha_ingreso is None or ingreso < dato.fecha_ingreso):
            dato.fecha_ingreso = ingreso


def leer_texto(valor: object) -> str | None:
    texto = " ".join(str(valor or "").split())
    return texto if texto not in {"", "-"} else None


def leer_numero(valor: object) -> str | None:
    texto = leer_texto(valor)
    return texto.upper() if texto else None


def _persona(valor: object) -> int | None:
    return int(str(valor)) if str(valor).isdigit() else None


def _campos_movimiento(movimiento: Mapping[str, Any]) -> dict[str, Any] | None:
    if movimiento.get("expediente"):
        return dict(movimiento)
    partes = str(movimiento.get("hash") or "").split("|")
    return dict(zip(_CAMPOS_CLAVE, partes, strict=True)) if len(partes) == len(_CAMPOS_CLAVE) else None


def leer_semana(identificador: str, datos: Mapping[str, Any]) -> Semana:
    movimientos = datos.get("movimientos") or []
    documentos = datos.get("documentos") or []
    contenido = json.dumps([movimientos, documentos], sort_keys=True, default=str, ensure_ascii=False)
    semana = Semana(id=identificador, huella=hashlib.sha256(contenido.encode()).hexdigest())

    # Primero los documentos: traen el asunto y el remitente con su escritura original.
    for crudo in documentos:
        nombre, persona, numero = leer_texto(crudo.get("tipoDocumento")), _persona(crudo.get("personId")), None
        if nombre is None or persona is None:
            semana.rechazados += 1
            continue
        if numero := leer_numero(crudo.get("expediente")):
            semana.anotar(
                numero,
                leer_texto(crudo.get("asuntoExpediente")),
                leer_texto(crudo.get("remiteOficina")),
                leer_fecha(crudo.get("fechaIngreso")),
            )
        semana.documentos[nombre.upper()] = DocumentoEmitido(
            documento=nombre.upper(),
            categoria=leer_texto(crudo.get("categoria")) or "Sin categoría",
            numero=numero,
            especialista_id=persona,
            asunto=leer_texto(crudo.get("asuntoRespuesta")),
            fecha_derivacion=leer_fecha(crudo.get("fechaDerivacion")),
            destino=leer_texto(crudo.get("destino")),
        )

    for crudo in movimientos:
        campos, persona = _campos_movimiento(crudo), _persona(crudo.get("personId"))
        numero = leer_numero(campos.get("expediente")) if campos else None
        if campos is None or persona is None or numero is None:
            semana.rechazados += 1
            continue
        ingreso, remitente = leer_fecha(campos.get("fechaIngreso")), leer_texto(campos.get("remiteOficina"))
        semana.anotar(numero, leer_texto(campos.get("asuntoExpediente")), remitente, ingreso)
        base = str(crudo.get("hash") or "|".join(str(campos.get(c) or "") for c in _CAMPOS_CLAVE)).upper()
        clave = hashlib.sha256(base.encode()).hexdigest()
        semana.movimientos[clave] = Movimiento(
            clave=clave,
            numero=numero,
            especialista_id=persona,
            etapa=leer_texto(campos.get("etapa")),
            tipo_documento=leer_texto(campos.get("tipoDocumento")),
            fecha_ingreso=ingreso,
            fecha_derivacion=leer_fecha(campos.get("fechaDerivacion")),
            destino=leer_texto(campos.get("destino")),
            oficina_remitente=remitente,
        )
    return semana
