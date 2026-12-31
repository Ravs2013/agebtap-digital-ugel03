"""Lo que comparte cada llamada: servicios, persona y auditoría."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Any, Self
from uuid import UUID, uuid4

from google.cloud import firestore

from agebatp.actividades.servicio import ServicioActividades
from agebatp.cache import CacheBreve
from agebatp.concursos import ServicioConcursos
from agebatp.configuracion import ConfiguracionServicio
from agebatp.datos.firestore import crear_cliente
from agebatp.datos.postgres import Piscina, abrir_piscina
from agebatp.documentos.busqueda import Ordenador, ServicioDocumentos
from agebatp.documentos.google import OrdenadorGoogle, VectoresGemini
from agebatp.documentos.ingesta import Vectorizador
from agebatp.expedientes.servicio import ServicioExpedientes
from agebatp.instituciones.servicio import ServicioInstituciones
from agebatp.monitoreo.fichas import ServicioMonitoreo
from agebatp.monitoreo.produccion import ServicioProduccion
from agebatp.operacion.auditoria import Auditoria
from agebatp.operacion.controles import Controles
from agebatp.operacion.papelera import Papelera
from agebatp.personas.modelos import Persona
from agebatp.personas.repositorio import RepositorioPersonas
from agebatp.reclamos.servicio import ServicioReclamos
from agebatp.semantica.servicio import ServicioSemantico

_SEGUNDOS_PERSONA = 30  # lo que tarda en notarse, como máximo, un acceso retirado
_SEGUNDOS_EQUIPO = 60


class Servicios:
    def __init__(
        self,
        configuracion: ConfiguracionServicio,
        piscina: Piscina,
        cliente: firestore.AsyncClient,
        vectores: Vectorizador | None = None,
        ordenador: Ordenador | None = None,
        *,
        canal: str = "mcp",
    ) -> None:
        self.configuracion = configuracion
        self.piscina = piscina
        self.firestore = cliente
        self.actividades = ServicioActividades(cliente)
        self.expedientes = ServicioExpedientes(piscina)
        self.instituciones = ServicioInstituciones(cliente)
        self.monitoreo = ServicioMonitoreo(cliente)
        self.produccion = ServicioProduccion(cliente)
        self.semantica = ServicioSemantico(piscina, cliente)
        if ordenador is None and configuracion.modelo_orden:
            ordenador = OrdenadorGoogle(configuracion.proyecto_google, configuracion.modelo_orden)
        self.documentos = ServicioDocumentos(
            piscina, vectores or VectoresGemini(configuracion), ordenador, configuracion.relevancia_minima
        )
        self.reclamos = ServicioReclamos(piscina, cliente)
        self.concursos = ServicioConcursos(cliente)
        self.papelera = Papelera(cliente)
        self.auditoria = Auditoria(piscina, canal=canal)
        self.controles = Controles(piscina, configuracion.cuota_por_minuto)
        self._personas = RepositorioPersonas(piscina)
        self._identidades: CacheBreve[tuple[str, str], Persona | None] = CacheBreve(_SEGUNDOS_PERSONA)
        self._equipo: CacheBreve[str, list[Persona]] = CacheBreve(_SEGUNDOS_EQUIPO)

    @classmethod
    @asynccontextmanager
    async def abrir(
        cls,
        configuracion: ConfiguracionServicio,
        vectores: Vectorizador | None = None,
        ordenador: Ordenador | None = None,
        *,
        canal: str = "mcp",
    ) -> AsyncIterator[Self]:
        cliente = crear_cliente(configuracion)
        try:
            async with abrir_piscina(configuracion) as piscina:
                yield cls(configuracion, piscina, cliente, vectores, ordenador, canal=canal)
        finally:
            cliente.close()

    async def identificar(self, emisor: str, sujeto: str, correo: str) -> Persona | None:
        """Persona de una cuenta del servidor de identidad, que usan los clientes MCP."""
        return await self._identidades.obtener(
            (emisor, sujeto), lambda: self._personas.identificar(emisor, sujeto, correo)
        )

    async def identificar_web(self, uid: str) -> Persona | None:
        """Persona de una cuenta de la web. La une la administración, no el correo que declare la cuenta."""
        return await self._identidades.obtener(("firebase", uid), lambda: self._personas.de_la_web(uid))

    def olvidar_personas(self) -> None:
        """Después de un alta o una baja, esta instancia no espera a que venza su copia."""
        self._identidades.vaciar()
        self._equipo.vaciar()

    async def equipo(self) -> list[Persona]:
        return await self._equipo.obtener("equipo", self._personas.listar)

    async def nombres(self) -> dict[int, str]:
        """Número de especialista que usa la web, con su nombre."""
        return {p.especialista_id: p.nombre for p in await self.equipo() if p.especialista_id is not None}


@dataclass
class Sesion:
    """Una llamada de una persona. Las herramientas anotan aquí lo que cambiaron."""

    servicios: Servicios
    persona: Persona
    puede_escribir: bool
    operacion_id: UUID = field(default_factory=uuid4)
    recurso: tuple[str, str] | None = None
    detalle: dict[str, Any] = field(default_factory=dict)

    def anotar(self, tipo: str, identificador: str, **detalle: Any) -> None:
        self.recurso = (tipo, identificador)
        self.detalle |= detalle
