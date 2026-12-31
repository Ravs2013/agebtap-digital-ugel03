"""Lo que comparte cada petición: servicios, persona y auditoría."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Annotated, Final
from uuid import uuid4

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from agebatp.agente.modelo import ModeloConversacional
from agebatp.agente.seguridad import Revisor, RevisorModelArmor, SinRevisor
from agebatp.agente.servicio import Agente
from agebatp.api.identidad import VerificadorWeb, VerificadorWhatsApp
from agebatp.avisos.bandeja import Bandeja
from agebatp.configuracion import ConfiguracionAPI
from agebatp.documentos.busqueda import Ordenador
from agebatp.documentos.ingesta import Vectorizador
from agebatp.errores import ErrorNegocio, PermisoDenegado
from agebatp.herramientas.sesion import Servicios
from agebatp.monitoreo.informes.cola import ColaCloudTasks, ColaEnTabla
from agebatp.monitoreo.informes.servicio import Almacen, Cola, ServicioInformes
from agebatp.operacion.auditoria import Etapa
from agebatp.personas.alta import ServicioPersonal
from agebatp.personas.cuentas import CuentasFirebase, CuentasWeb
from agebatp.personas.modelos import Persona
from agebatp.proveedores import crear_modelo, deposito_de_informes
from agebatp.reclamos.servicio import ServicioReclamos

CLIENTE: Final = "web"


@dataclass(frozen=True)
class Dependencias:
    """Servicios de Google que las pruebas reemplazan. Los vacíos se crean según la configuración."""

    modelo: ModeloConversacional | None = None
    revisor: Revisor | None = None
    vectores: Vectorizador | None = None
    ordenador: Ordenador | None = None
    almacen: Almacen | None = None
    cola: Cola | None = None
    cuentas: CuentasWeb | None = None


@dataclass
class Contexto:
    servicios: Servicios
    verificador: VerificadorWeb
    verificador_whatsapp: VerificadorWhatsApp
    agente: Agente
    bandeja: Bandeja
    personal: ServicioPersonal
    reclamos: ServicioReclamos
    informes: ServicioInformes | None

    @classmethod
    @asynccontextmanager
    async def abrir(cls, c: ConfiguracionAPI, d: Dependencias) -> AsyncIterator["Contexto"]:
        almacen = d.almacen or deposito_de_informes(c)
        cola = d.cola
        if cola is None and c.cola_informes and c.url_informes and c.cuenta_informes:
            cola = ColaCloudTasks(c.cola_informes, str(c.url_informes), c.cuenta_informes)
        elif cola is None and c.carpeta_archivos:
            cola = ColaEnTabla()
        revisor = d.revisor or (RevisorModelArmor(c.plantilla_seguridad) if c.plantilla_seguridad else SinRevisor())
        async with Servicios.abrir(c, d.vectores, d.ordenador, canal="web") as servicios:
            cliente = servicios.firestore
            yield cls(
                servicios=servicios,
                verificador=VerificadorWeb(c),
                verificador_whatsapp=VerificadorWhatsApp(c),
                agente=Agente(servicios, d.modelo or crear_modelo(c), revisor, turnos_por_dia=c.agente_turnos_por_dia),
                bandeja=Bandeja(servicios.piscina),
                personal=ServicioPersonal(servicios.piscina, cliente, d.cuentas or CuentasFirebase(c.proyecto)),
                reclamos=servicios.reclamos,
                informes=ServicioInformes(servicios.piscina, cliente, almacen, cola) if almacen and cola else None,
            )

    @asynccontextmanager
    async def auditar(self, persona: Persona, operacion: str, tipo: str, identificador: str) -> AsyncIterator[None]:
        """Deja constancia del cambio antes de hacerlo y de cómo terminó."""
        if self.servicios.configuracion.solo_lectura:
            raise PermisoDenegado("El sistema está en modo de solo lectura. No se aceptan cambios por ahora.")
        operacion_id, recurso = uuid4(), (tipo, identificador)
        registrar = self.servicios.auditoria.registrar
        await registrar(persona, operacion_id, operacion, "iniciada", cliente=CLIENTE, recurso=recurso)
        try:
            yield
        except Exception as error:
            etapa: Etapa = "rechazada" if isinstance(error, ErrorNegocio) else "fallida"
            detalle = {"error": type(error).__name__}
            await registrar(persona, operacion_id, operacion, etapa, cliente=CLIENTE, recurso=recurso, detalle=detalle)
            raise
        await registrar(persona, operacion_id, operacion, "completada", cliente=CLIENTE, recurso=recurso)


_portador = HTTPBearer(auto_error=False, description="Token de Firebase de la persona que inició sesión")


def leer_contexto(peticion: Request) -> Contexto:
    contexto: Contexto = peticion.app.state.contexto
    return contexto


async def leer_persona(
    peticion: Request,
    contexto: Annotated[Contexto, Depends(leer_contexto)],
    _: Annotated[HTTPAuthorizationCredentials | None, Depends(_portador)],
) -> Persona:
    uid: str = peticion.state.uid  # lo pone `Proteccion` después de validar el token
    persona = await contexto.servicios.identificar_web(uid)
    if persona is None:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Tu cuenta no tiene acceso. Pide a la administración que la active."
        )
    await contexto.servicios.controles.contar_consulta(persona)
    return persona


type ContextoActual = Annotated[Contexto, Depends(leer_contexto)]
type PersonaActual = Annotated[Persona, Depends(leer_persona)]
