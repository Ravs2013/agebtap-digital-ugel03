"""Dos instancias del servidor detrás de un repartidor, con PostgreSQL y Firestore reales.

Necesita AGEBATP_PRUEBAS_BD (host:puerto de un PostgreSQL con el usuario postgres) y FIRESTORE_EMULATOR_HOST.
"""

import asyncio
import itertools
import json
import os
import threading
import time
import uuid
from collections.abc import AsyncIterator, Callable, Iterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any

import httpx2
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from google.cloud import firestore
from mcp import Client
from mcp.client.streamable_http import streamable_http_client
from psycopg import sql
from pydantic import SecretStr

from agebatp.api.contexto import Dependencias
from agebatp.api.servidor import crear_api
from agebatp.configuracion import ConfiguracionAPI, ConfiguracionAvisos, ConfiguracionMCP
from agebatp.datos.firestore import crear_cliente
from agebatp.datos.migrador import conceder, migrar
from agebatp.datos.postgres import abrir_conexion
from agebatp.expedientes.sincronizacion import sincronizar
from agebatp.herramientas.sesion import Servicios
from agebatp.mcp.servidor import crear_aplicacion
from agebatp.personas.padron import FilaPadron, aplicar_padron
from agebatp.semantica.catalogo import publicar
from agebatp.semantica.contrato import leer_contratos
from agebatp.tiempo import hoy_lima
from tests.integracion.modelos import OrdenadorDePalabras, VectoresDePalabras

URL = "https://mcp.prueba/mcp"
ORIGEN = "https://web.prueba"
EMISOR = "https://identidad.prueba/realms/agebatp"
LECTURA = "openid email agebatp:leer"
ESCRITURA = f"{LECTURA} agebatp:escribir"
CUENTA_WHATSAPP = "whatsapp@prueba.iam.gserviceaccount.com"
CLAVE_SERVICIO = "solo-para-pruebas"
SERVICIOS = ("mcp", "api", "sincronizador", "conocimiento", "avisos", "informes")


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    faltan = [v for v in ("AGEBATP_PRUEBAS_BD", "FIRESTORE_EMULATOR_HOST") if not os.environ.get(v)]
    for item in items:
        if "integracion" in item.path.parts:
            item.add_marker(pytest.mark.integracion)
            if faltan:
                item.add_marker(pytest.mark.skip(reason=f"Falta {', '.join(faltan)}"))


@dataclass
class Emisor:
    """Hace de servidor de identidad: publica sus claves y firma tokens."""

    clave: rsa.RSAPrivateKey
    url_claves: str
    consultas: list[str] = field(default_factory=list)
    ajena: rsa.RSAPrivateKey = field(default_factory=lambda: rsa.generate_private_key(65537, 2048))

    def token(
        self, correo: str, alcance: str | None = ESCRITURA, *, clave: Any = None, kid: str = "prueba", **cambios: Any
    ) -> str:
        ahora = int(time.time())
        datos = {
            "iss": EMISOR,
            "aud": URL,
            "sub": f"cuenta-{correo}",
            "typ": "Bearer",
            "azp": "cliente-de-prueba",
            "email": correo,
            "email_verified": True,
            "scope": alcance,
            "iat": ahora,
            "exp": ahora + 300,
            **cambios,
        }
        return jwt.encode(
            {k: v for k, v in datos.items() if v is not None}, clave or self.clave, "RS256", headers={"kid": kid}
        )


@pytest.fixture(scope="session")
def emisor() -> Iterator[Emisor]:
    clave = rsa.generate_private_key(65537, 2048)
    publica = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(clave.public_key()))
    cuerpo = json.dumps({"keys": [publica | {"kid": "prueba", "alg": "RS256", "use": "sig"}]}).encode()

    consultas: list[str] = []

    class Claves(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            consultas.append(self.path)
            self.send_response(200)
            self.end_headers()
            self.wfile.write(cuerpo)

        def log_message(self, *_: Any) -> None:
            pass

    servidor = HTTPServer(("127.0.0.1", 0), Claves)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    yield Emisor(clave, f"http://127.0.0.1:{servidor.server_port}/claves", consultas)
    servidor.shutdown()


def _configuracion(identidad: Emisor, base: str, usuario: str, **cambios: Any) -> ConfiguracionMCP:
    servidor, _, puerto = os.environ["AGEBATP_PRUEBAS_BD"].partition(":")
    return ConfiguracionMCP.model_validate(
        {
            "entorno": "local",
            "proyecto": f"prueba-{base[-8:]}",
            "bd_servidor": servidor,
            "bd_puerto": int(puerto or 5432),
            "bd_nombre": base,
            "bd_usuario": usuario,
            "bd_clave": SecretStr(os.environ.get("AGEBATP_PRUEBAS_CLAVE", CLAVE_SERVICIO)),
            "url_publica": URL,
            "emisor": EMISOR,
            "url_claves": identidad.url_claves,
            "cuota_por_minuto": 10_000,
            **cambios,
        }
    )


@dataclass
class Entorno:
    emisor: Emisor
    base: str
    firestore: firestore.AsyncClient

    def configuracion(self, servicio: str | None = None, **cambios: Any) -> ConfiguracionMCP:
        """Con la identidad de un servicio y sus permisos, o como dueña de la base."""
        if servicio is None:
            return _configuracion(self.emisor, self.base, "postgres", **cambios)
        cambios["bd_clave"] = SecretStr(CLAVE_SERVICIO)
        return _configuracion(self.emisor, self.base, f"{self.base}_{servicio}", **cambios)

    def _otra(self, clase: Any, servicio: str, **cambios: Any) -> Any:
        base = self.configuracion(servicio).model_dump(exclude={"url_publica", "emisor", "url_claves"})
        return clase.model_validate(base | cambios)

    def api(self, **cambios: Any) -> ConfiguracionAPI:
        claves = {
            "url_claves_web": self.emisor.url_claves,
            "url_claves_google": self.emisor.url_claves,
            "origenes_permitidos": [ORIGEN],
        }
        return self._otra(ConfiguracionAPI, "api", **claves | cambios)

    def token_whatsapp(self, **cambios: Any) -> str:
        """Como los que firma Google para una cuenta de servicio."""
        datos = {"iss": "https://accounts.google.com", "aud": "agebatp-whatsapp", "sub": "1"}
        return self.emisor.token(CUENTA_WHATSAPP, None, **datos | cambios)

    def avisos(self, **cambios: Any) -> ConfiguracionAvisos:
        return self._otra(ConfiguracionAvisos, "avisos", url_web=ORIGEN, **cambios)

    def token_web(self, quien: str, **cambios: Any) -> str:
        """Como los que firma Firebase para la web."""
        proyecto = self.configuracion().proyecto
        datos = {"iss": f"https://securetoken.google.com/{proyecto}", "aud": proyecto, "sub": f"uid-{quien}"}
        return self.emisor.token(f"{quien}@prueba.pe", None, **datos | {"auth_time": int(time.time())} | cambios)

    def como(self, servicio: str | None = None) -> Any:
        return abrir_conexion(self.configuracion(servicio))


PERSONAS = [
    {"correo": "admin@prueba.pe", "nombre": "Alicia Admin", "rol": "admin", "especialista_id": 1},
    {"correo": "jefa@prueba.pe", "nombre": "Julia Jefa", "rol": "jefatura", "especialista_id": 2},
    {"correo": "ana@prueba.pe", "nombre": "Ana Personal", "rol": "personal", "especialista_id": 3},
    {"correo": "beto@prueba.pe", "nombre": "Beto Personal", "rol": "personal", "especialista_id": 4},
    {
        "correo": "director@prueba.pe",
        "nombre": "Diego Director",
        "rol": "director",
        "institucion_tipo": "CEBA",
        "institucion_id": "ceba-1",
    },
    {"correo": "inactivo@prueba.pe", "nombre": "Ines Inactiva", "rol": "admin", "activo": False},
]


def _clave_esinad(numero: int, derivado: str, destino: str) -> str:
    return f"MPT2026-EXT-{numero}|DERIVADO|OFICIO|{derivado}|02/01/2026|{destino}|CEBA UNO"


async def sembrar(cliente: firestore.AsyncClient) -> None:
    hoy = hoy_lima()
    documentos: dict[str, dict[str, Any]] = {
        "actividades/act-1": {
            "title": "Visita a CEBA Uno",
            "type": "monitoreo",
            "date": (hoy - timedelta(days=5)).isoformat(),
            "endDate": (hoy - timedelta(days=3)).isoformat(),
            "actions": ["Visitar", "Informar"],
            "checklist": {"0": True},
            "progress": 50,
            "estado": "en_proceso",
            "assigned": [3],
            "creadoPor": "uid-de-otra-persona",
            "updatedAt": datetime.now(UTC),
        },
        "actividades/act-1/evidencias/ev-1": {"name": "Acta firmada", "url": "https://privado"},
        "actividades/act-2": {
            "title": "Reunión de coordinación",
            "type": "reunion",
            "date": hoy.isoformat(),
            "estado": "completada",
            "assigned": [4],
        },
        "directorioCeba/ceba-1": {
            "nombre": "CEBA Uno",
            "distrito": "Breña",
            "alumnosCenso": 120,
            "docentesNombrados": 5,
            "docentesContratados": 3,
            "directivosJerarquicos": 1,
            "dni": "12345678",
        },
        "directorioCeba/ceba-2": {"nombre": "CEBA Dos", "distrito": "Lince", "alumnosCenso": "80"},
        "directorioCetpro/cetpro-1": {"nombre": "CETPRO Tres", "distrito": "Breña"},
        "monitoreoDocenteEba/ficha-1": {
            "docenteNombre": "Rosa Docente",
            "docenteDNI": "12345678",
            "monitorNombre": "Ana Personal",
            "institucionNombre": "CEBA Uno",
            "promedioGeneral": 3.5,
            "fechaEjecucionISO": "2026-05-10",
            "firmaDocente": "data:image/png;base64,AAAA",
        },
        "monitoreoDocenteEtp/ficha-2": {
            "docenteNombre": "Luis",
            "promedioGeneral": 0,
            "fechaEjecucionISO": "2026-06-01",
        },
        "informesMonitoreo/inf-1": {
            "informe": {"asunto": "Visita a CEBA Uno"},
            "programa": "EBA",
            "estado": "finalizado",
            "creadoPor": "uid-ana",
            "createdAt": datetime(2026, 5, 11, tzinfo=UTC),
        },
        "informesMonitoreo/inf-2": {
            "informe": {
                "asunto": "Asistencia técnica a CEBA Dos",
                "antecedentes": ["El plan anual programa una visita por trimestre."],
                "analisis": ["El docente Luis Prado, DNI 87654321, trabaja con módulos de autoaprendizaje."],
                "recomendaciones": ["Reponer las computadoras del laboratorio antes de abril."],
            },
            "programa": "EBA",
            "estado": "finalizado",
            "fecha": "2026-06-20",
        },
        "informesMonitoreo/inf-3": {"informe": {"asunto": "Borrador sin revisar"}, "estado": "borrador"},
        "reclamaciones/rec-1": {
            "codigo": "LR-1",
            "estado": "pendiente",
            "createdAt": datetime(2026, 1, 5, 15, tzinfo=UTC),
            "nombre": "Persona Que Reclama",
            "dni": "12345678",
        },
        "reclamaciones/rec-2": {"codigo": "LR-2", "estado": "pendiente", "createdAt": datetime.now(UTC)},
        "monitoreoSemanal/2026-W02": {
            "entries": [
                {"personId": 3, "nombre": "Ana Personal", "procesados": 10, "informes": 2, "oficios": 1},
                {"personId": 4, "nombre": "Beto Personal", "procesados": 5, "memorandums": 1},
            ]
        },
        "monitoreoSemanal/2026-W04": {"entries": [{"personId": 3, "procesados": 7, "oficiosMultiples": 2}]},
        "monitoreoSemanal/2026-W09": {"entries": [{"personId": 3, "procesados": 100}]},
        "esinadSemanas/2026-W02": {
            "movimientos": [
                {"personId": 3, "hash": _clave_esinad(1, "05/01/2026", "EQUIPO")},
                {"personId": 4, "hash": _clave_esinad(2, "06/01/2026", "ARCHIVO")},
                {"personId": 4, "hash": "sin campos"},
            ],
            "documentos": [
                {
                    "personId": 3,
                    "tipoDocumento": "OFICIO 10-2026",
                    "categoria": "OFICIO",
                    "expediente": "MPT2026-EXT-1",
                    "asuntoExpediente": "Solicita visita, DNI 12345678",
                    "remiteOficina": "CEBA Uno",
                }
            ],
        },
    }
    for ruta, datos in documentos.items():
        await cliente.document(ruta).set(datos)


@pytest.fixture(scope="module")
async def entorno(emisor: Emisor) -> AsyncIterator[Entorno]:
    """Una base y un Firestore propios para cada archivo de pruebas."""
    base = f"agebatp_{uuid.uuid4().hex[:8]}"
    async with abrir_conexion(_configuracion(emisor, "postgres", "postgres")) as conexion:
        await conexion.set_autocommit(True)
        await conexion.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(base)))
    configuracion = _configuracion(emisor, base, "postgres")
    async with abrir_conexion(configuracion) as conexion:
        assert await migrar(conexion)
        assert await migrar(conexion) == []
        for servicio in SERVICIOS:
            usuario = f"{base}_{servicio}"
            await conexion.execute(
                sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(sql.Identifier(usuario), sql.Literal(CLAVE_SERVICIO))
            )
            await conceder(conexion, f"agebatp_{servicio}", usuario)
        await aplicar_padron(conexion, [FilaPadron.model_validate(p) for p in PERSONAS])
        await conexion.execute("UPDATE personas SET uid_firebase = 'uid-' || split_part(correo, '@', 1)")
    cliente = crear_cliente(configuracion)
    entorno = Entorno(emisor, base, cliente)
    await sembrar(cliente)
    async with entorno.como() as conexion:
        assert len(await publicar(conexion, leer_contratos())) == len(leer_contratos())
        assert await publicar(conexion, leer_contratos()) == []
    async with entorno.como("sincronizador") as conexion:
        await conexion.set_autocommit(True)
        await sincronizar(cliente, conexion)
    yield entorno
    cliente.close()
    async with abrir_conexion(_configuracion(emisor, "postgres", "postgres")) as conexion:
        await conexion.set_autocommit(True)
        await conexion.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(base)))
        for servicio in SERVICIOS:
            await conexion.execute(sql.SQL("DROP ROLE {}").format(sql.Identifier(f"{base}_{servicio}")))


class Repartidor(httpx2.AsyncBaseTransport):
    """Envía cada petición a una instancia distinta, como Cloud Run sin afinidad de sesión."""

    def __init__(self, aplicaciones: list[Any]) -> None:
        self._turnos = itertools.cycle([httpx2.ASGITransport(app=a) for a in aplicaciones])

    async def handle_async_request(self, request: httpx2.Request) -> httpx2.Response:
        return await next(self._turnos).handle_async_request(request)


type Conectar = Callable[..., Any]


async def _vivir(aplicacion: Any, lista: asyncio.Event, terminar: asyncio.Event) -> None:
    async with aplicacion.router.lifespan_context(aplicacion):
        lista.set()
        await terminar.wait()


@asynccontextmanager
async def instancias(entorno: Entorno, cantidad: int = 2, **cambios: Any) -> AsyncIterator[Repartidor]:
    """Cada instancia abre y cierra en su propia tarea, como un proceso aparte."""
    terminar = asyncio.Event()
    configuracion = entorno.configuracion("mcp", **cambios)
    aplicaciones = [
        crear_aplicacion(
            configuracion, lambda: Servicios.abrir(configuracion, VectoresDePalabras(), OrdenadorDePalabras())
        )
        for _ in range(cantidad)
    ]
    async with asyncio.TaskGroup() as tareas:
        for aplicacion in aplicaciones:
            lista = asyncio.Event()
            tareas.create_task(_vivir(aplicacion, lista, terminar))
            await asyncio.wait_for(lista.wait(), 15)
        try:
            yield Repartidor(aplicaciones)
        finally:
            terminar.set()


@asynccontextmanager
async def abrir_api(
    entorno: Entorno, dependencias: Dependencias | None = None, **cambios: Any
) -> AsyncIterator[Callable[[str], httpx2.AsyncClient]]:
    """`api("ana")` es la web con la sesión de esa persona."""
    dependencias = replace(
        dependencias or Dependencias(), vectores=VectoresDePalabras(), ordenador=OrdenadorDePalabras()
    )
    aplicacion = crear_api(entorno.api(**cambios), dependencias)
    lista, terminar = asyncio.Event(), asyncio.Event()

    def conectar(quien: str) -> httpx2.AsyncClient:
        return httpx2.AsyncClient(
            transport=httpx2.ASGITransport(app=aplicacion),
            base_url="http://api",
            headers={"Authorization": f"Bearer {entorno.token_web(quien)}"},
            timeout=30,
        )

    async with asyncio.TaskGroup() as tareas:
        tareas.create_task(_vivir(aplicacion, lista, terminar))
        await asyncio.wait_for(lista.wait(), 15)
        try:
            yield conectar
        finally:
            terminar.set()


@pytest.fixture(scope="module")
async def repartidor(entorno: Entorno) -> AsyncIterator[Repartidor]:
    async with instancias(entorno) as repartidor:
        yield repartidor


@asynccontextmanager
async def sesion(repartidor: Repartidor, token: str, **opciones: Any) -> AsyncIterator[Client]:
    async with (
        httpx2.AsyncClient(transport=repartidor, headers={"Authorization": f"Bearer {token}"}) as http,
        Client(streamable_http_client(URL, http_client=http), **opciones) as cliente,
    ):
        yield cliente


@pytest.fixture(scope="module")
def conectar(repartidor: Repartidor, emisor: Emisor) -> Conectar:
    """`conectar("ana")` abre una sesión MCP como esa persona."""
    return lambda quien, alcance=ESCRITURA, **opciones: sesion(
        repartidor, emisor.token(f"{quien}@prueba.pe", alcance), **opciones
    )


async def llamar(cliente: Client, nombre: str, **argumentos: Any) -> Any:
    respuesta = await cliente.call_tool(nombre, argumentos)
    assert not respuesta.is_error, respuesta.content
    return respuesta.structured_content


async def error_de(cliente: Client, nombre: str, **argumentos: Any) -> str:
    respuesta = await cliente.call_tool(nombre, argumentos)
    assert respuesta.is_error, respuesta.structured_content
    return " ".join(getattr(bloque, "text", "") for bloque in respuesta.content)
