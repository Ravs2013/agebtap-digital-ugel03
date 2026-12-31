"""Versiones publicadas de cada concepto y quién las aprobó."""

import logging
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Annotated, Any, Literal, LiteralString
from uuid import UUID

from psycopg.types.json import Jsonb
from pydantic import Field

from agebatp.consulta import Modelo
from agebatp.datos.postgres import Conexion
from agebatp.errores import Conflicto, NoEncontrado
from agebatp.semantica.calculo import comprobar
from agebatp.semantica.contrato import Contrato

type Estado = Literal["propuesto", "aprobado", "rechazado"]
type Decision = Literal["aprobado", "rechazado"]

_registro = logging.getLogger(__name__)

_LEER: LiteralString = """
    SELECT c.version, c.huella, c.contrato, c.estado, c.publicado_en, c.decidido_en, c.comentario,
           p.nombre AS decidido_por
    FROM conceptos c LEFT JOIN personas p ON p.id = c.decidido_por
    WHERE c.retirado_en IS NULL
    ORDER BY c.concepto, c.version
"""


class ContratoAlterado(RuntimeError):
    """Una definición ya decidida cambió sin subir de versión."""


class Version(Modelo):
    version: int
    huella: Annotated[str, Field(exclude=True)]
    contrato: Contrato
    estado: Estado
    publicado_en: datetime
    decidido_por: str | None
    decidido_en: datetime | None
    comentario: str | None


@dataclass
class Concepto:
    """Versiones de un concepto, de la más antigua a la más nueva."""

    versiones: list[Version] = field(default_factory=list)

    @property
    def vigente(self) -> Version | None:
        """La última aprobada. Si no hay ninguna, la propuesta, que sirve para trabajar pero no es oficial."""
        for estado in ("aprobado", "propuesto"):
            if elegidas := [v for v in self.versiones if v.estado == estado]:
                return elegidas[-1]
        return None

    @property
    def pendiente(self) -> Version | None:
        ultima = self.versiones[-1]
        return ultima if ultima.estado == "propuesto" else None


class Catalogo:
    def __init__(self, conceptos: Mapping[str, Concepto]) -> None:
        self.conceptos = conceptos
        self.vigentes = {i: v for i, c in conceptos.items() if (v := c.vigente) is not None}

    @classmethod
    async def leer(cls, conexion: Conexion) -> "Catalogo":
        conceptos: dict[str, Concepto] = {}
        cursor = await conexion.execute(_LEER)
        for fila in await cursor.fetchall():
            version = Version.model_validate(fila)
            conceptos.setdefault(version.contrato.id, Concepto()).versiones.append(version)
        return cls(conceptos)

    @property
    def contratos(self) -> dict[str, Contrato]:
        return {i: v.contrato for i, v in self.vigentes.items()}

    def obtener(self, identificador: str) -> Version:
        if identificador not in self.conceptos:
            raise NoEncontrado(f"No hay un concepto «{identificador}». Búscalo con consultar_conceptos.")
        if identificador not in self.vigentes:
            raise NoEncontrado(f"La definición de «{identificador}» fue rechazada y todavía no hay una nueva.")
        if not self.completo(identificador):
            raise NoEncontrado(f"«{identificador}» depende de una definición rechazada. Espera a que se corrija.")
        return self.vigentes[identificador]

    def completo(self, identificador: str) -> bool:
        """Falso si se rechazó alguna de las definiciones que necesita para calcularse."""
        version = self.vigentes.get(identificador)
        return version is not None and all(self.completo(d) for d in version.contrato.depende_de)

    @property
    def calculables(self) -> list[Version]:
        return [v for i, v in self.vigentes.items() if self.completo(i)]

    def oficial(self, version: Version) -> bool:
        """Aprobada, y también todo aquello de lo que depende."""
        return version.estado == "aprobado" and all(
            d in self.vigentes and self.oficial(self.vigentes[d]) for d in version.contrato.depende_de
        )

    def dependientes(self, identificador: str) -> list[str]:
        return sorted(i for i, v in self.vigentes.items() if identificador in v.contrato.depende_de)


async def publicar(conexion: Conexion, contratos: Mapping[str, Contrato]) -> list[str]:
    """Lleva los contratos del repositorio a la base y comprueba que todos se puedan calcular.

    Una versión nueva entra como propuesta. Una propuesta sin decidir se puede corregir. Una ya decidida, no.
    """
    cambios: list[str] = []
    async with conexion.transaction():
        cursor = await conexion.execute("SELECT concepto, version, huella, estado, retirado_en FROM conceptos")
        filas = await cursor.fetchall()
        guardadas: dict[tuple[str, int], dict[str, Any]] = {(f["concepto"], f["version"]): f for f in filas}
        for contrato in contratos.values():
            posteriores = [v for c, v in guardadas if c == contrato.id and v > contrato.version]
            if posteriores:
                raise ContratoAlterado(
                    f"{contrato.id} ya tuvo la versión {max(posteriores)}. Sube el número de versión."
                )
            anterior = guardadas.get((contrato.id, contrato.version))
            if anterior and anterior["huella"] == contrato.huella and anterior["retirado_en"] is None:
                continue
            if anterior and anterior["huella"] != contrato.huella and anterior["estado"] != "propuesto":
                raise ContratoAlterado(
                    f"{contrato.id} v{contrato.version} ya está {anterior['estado']} y su contrato cambió. "
                    "Publica el cambio como una versión nueva."
                )
            await conexion.execute(
                """
                INSERT INTO conceptos (concepto, version, huella, contrato) VALUES (%s, %s, %s, %s)
                ON CONFLICT (concepto, version) DO UPDATE SET
                    huella = EXCLUDED.huella, contrato = EXCLUDED.contrato, publicado_en = now(), retirado_en = NULL
                """,
                (contrato.id, contrato.version, contrato.huella, Jsonb(contrato.model_dump(mode="json"))),
            )
            cambios.append(f"{contrato.id} v{contrato.version}")
        await conexion.execute(
            "UPDATE conceptos SET retirado_en = now() WHERE retirado_en IS NULL AND NOT concepto = ANY(%s)",
            (list(contratos),),
        )
        catalogo = await Catalogo.leer(conexion)
        for contrato in contratos.values():
            await comprobar(conexion, contrato, contratos)
        for version in catalogo.calculables:
            await comprobar(conexion, version.contrato, catalogo.contratos)
    _registro.info("Conceptos publicados", extra={"cambios": cambios, "total": len(contratos)})
    return cambios


async def decidir(
    conexion: Conexion,
    *,
    concepto: str,
    version: int,
    huella: str,
    decision: Decision,
    persona: UUID,
    comentario: str | None,
) -> None:
    cursor = await conexion.execute(
        "UPDATE conceptos SET estado = %s, decidido_por = %s, decidido_en = now(), comentario = %s "
        "WHERE concepto = %s AND version = %s AND huella = %s AND estado = 'propuesto' AND retirado_en IS NULL",
        (decision, persona, comentario, concepto, version, huella),
    )
    if cursor.rowcount != 1:
        raise Conflicto("La definición cambió o ya se decidió. Revísala otra vez.")
