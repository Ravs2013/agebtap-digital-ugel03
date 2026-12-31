"""Inicio de sesión completo contra Keycloak, como lo hace un cliente MCP que se conecta por primera vez.

Necesita AGEBATP_PRUEBAS_IDENTIDAD, la dirección de un Keycloak con src/identidad/realm.json importado.
"""

import csv
import hmac
import html
import json
import os
import re
import struct
import time
from collections.abc import AsyncIterator
from http.cookiejar import CookieJar, DefaultCookiePolicy
from typing import Any
from urllib.parse import urljoin

import httpx2
import jwt
import pytest
from mcp import Client
from mcp.client.oauth import BrowserAuth, InMemoryOAuthStore, OAuthError
from mcp.client.streamable_http import streamable_http_client

from agebatp.personas.padron import FilaPadron, generar_cuentas
from agebatp.personas.repositorio import desvincular_cuenta
from tests.integracion.conftest import PERSONAS, Entorno, Repartidor, instancias, llamar

IDENTIDAD = os.environ.get("AGEBATP_PRUEBAS_IDENTIDAD", "")
URL_MCP = "http://127.0.0.1:58800/mcp"
REINO = f"{IDENTIDAD}/realms/agebatp"
CORREOS = ("ana@prueba.pe", "director@prueba.pe", "admin@prueba.pe")
CLAVE = "Clave-definitiva-1"

pytestmark = pytest.mark.skipif(not IDENTIDAD, reason="Falta AGEBATP_PRUEBAS_IDENTIDAD")


class Red(httpx2.AsyncBaseTransport):
    """El MCP responde desde las instancias de prueba; Keycloak, por la red."""

    def __init__(self, mcp: Repartidor) -> None:
        self._mcp = mcp
        self._red = httpx2.AsyncHTTPTransport()

    async def handle_async_request(self, request: httpx2.Request) -> httpx2.Response:
        destino = self._mcp if str(request.url).startswith("http://127.0.0.1:58800/") else self._red
        return await destino.handle_async_request(request)


@pytest.fixture(scope="module")
async def red(entorno: Entorno) -> AsyncIterator[Red]:
    """Las cuentas de Keycloak son otras: se olvidan las enlazadas antes, y al terminar, las nuevas."""
    await _desvincular(entorno)
    async with instancias(entorno, 2, url_publica=URL_MCP, emisor=REINO, url_claves=None) as repartidor:
        yield Red(repartidor)
    await _desvincular(entorno)


async def _desvincular(entorno: Entorno) -> None:
    async with entorno.como() as conexion:
        for correo in CORREOS:
            await desvincular_cuenta(conexion, correo)


@pytest.fixture(scope="module", autouse=True)
async def claves(tmp_path_factory: pytest.TempPathFactory) -> dict[str, str]:
    """Importa las cuentas con el archivo que genera la línea de comandos."""
    carpeta = tmp_path_factory.mktemp("cuentas")
    filas = [FilaPadron.model_validate(p) for p in PERSONAS if p["correo"] in CORREOS]
    assert generar_cuentas(filas, carpeta / "cuentas.json", carpeta / "claves.csv") == len(CORREOS)
    usuarios = json.loads((carpeta / "cuentas.json").read_text(encoding="utf-8"))["users"]
    for usuario in usuarios:
        usuario["emailVerified"] = usuario["email"] != "admin@prueba.pe"
    async with httpx2.AsyncClient(base_url=IDENTIDAD) as http:
        acceso = await http.post(
            "/realms/master/protocol/openid-connect/token",
            data={"grant_type": "password", "client_id": "admin-cli", "username": "admin", "password": "admin"},
        )
        http.headers["Authorization"] = f"Bearer {acceso.json()['access_token']}"
        respuesta = await http.post(
            "/admin/realms/agebatp/partialImport", json={"ifResourceExists": "OVERWRITE", "users": usuarios}
        )
        assert respuesta.status_code == 200, respuesta.text
    with (carpeta / "claves.csv").open(encoding="utf-8", newline="") as archivo:
        return {fila["correo"]: fila["clave_temporal"] for fila in csv.DictReader(archivo)}


def _codigo(secreto: str) -> str:
    """Código de seis dígitos que mostraría la aplicación del teléfono (RFC 6238)."""
    huella = hmac.digest(secreto.encode(), struct.pack(">Q", int(time.time()) // 30), "sha1")
    inicio = huella[-1] & 0x0F
    return f"{(struct.unpack('>I', huella[inicio : inicio + 4])[0] & 0x7FFFFFFF) % 1_000_000:06d}"


def _formulario(pagina: httpx2.Response) -> tuple[str, dict[str, str]]:
    accion = re.search(r'<form[^>]*action="([^"]+)"', pagina.text)
    assert accion, pagina.text[:2_000]
    ocultos = re.findall(r'<input type="hidden"[^>]*name="([^"]+)" value="([^"]*)"', pagina.text)
    return urljoin(str(pagina.url), html.unescape(accion[1])), dict(ocultos)


class Persona:
    """Hace en las páginas de Keycloak lo que haría una persona en su primer ingreso."""

    def __init__(self, correo: str, clave: str) -> None:
        self.correo = correo
        self.clave = clave
        self.pasos: list[str] = []

    def _responder(self, pagina: httpx2.Response, datos: dict[str, str]) -> dict[str, str]:
        texto = pagina.text
        if 'name="password-new"' in texto:
            self.pasos.append("cambiar clave")
            return {**datos, "password-new": CLAVE, "password-confirm": CLAVE}
        if 'name="totpSecret"' in texto:
            self.pasos.append("configurar segundo factor")
            return {**datos, "totp": _codigo(datos["totpSecret"]), "userLabel": "Teléfono"}
        if 'name="accept"' in texto:
            assert "Consultar AGEBATP Digital con tus permisos" in texto
            self.pasos.append("autorizar")
            return {**datos, "accept": "Sí"}
        self.pasos.append("entrar")
        return {**datos, "username": self.correo, "password": self.clave}

    async def abrir(self, direccion: str) -> None:
        # Un navegador trata 127.0.0.1 como seguro y devuelve las cookies "Secure" aunque la dirección sea http.
        cookies = CookieJar(DefaultCookiePolicy(secure_protocols=("https", "http")))
        async with httpx2.AsyncClient(follow_redirects=True, cookies=cookies) as navegador:
            pagina = await navegador.get(direccion)
            for _ in range(6):
                if not str(pagina.url).startswith(IDENTIDAD):
                    break
                accion, ocultos = _formulario(pagina)
                pagina = await navegador.post(accion, data=self._responder(pagina, ocultos))
            assert pagina.status_code == 200, pagina.text[:500]


def _conexion(red: Red, persona: Persona, almacen: InMemoryOAuthStore) -> tuple[httpx2.AsyncClient, BrowserAuth]:
    autenticacion = BrowserAuth(
        "Cliente de prueba",
        store=almacen,
        open_url=persona.abrir,
        http_client_factory=lambda: httpx2.AsyncClient(transport=red),
    )
    return httpx2.AsyncClient(transport=red, auth=autenticacion), autenticacion


@pytest.mark.parametrize(("correo", "rol"), [("ana@prueba.pe", "personal"), ("director@prueba.pe", "director")])
async def test_registro_inicio_de_sesion_y_uso(red: Red, claves: dict[str, str], correo: str, rol: str) -> None:
    persona = Persona(correo, claves[correo])
    http, autenticacion = _conexion(red, persona, InMemoryOAuthStore())
    async with http, Client(streamable_http_client(URL_MCP, http_client=http)) as cliente:
        acceso = await llamar(cliente, "consultar_mi_acceso")
        assert (acceso["correo"], acceso["rol"], acceso["puede_escribir"]) == (correo, rol, True)
    assert sorted(persona.pasos) == ["autorizar", "cambiar clave", "configurar segundo factor", "entrar"]

    guardado = await autenticacion.for_server(URL_MCP).get_tokens()
    assert guardado is not None
    datos: dict[str, Any] = jwt.decode(guardado.access_token, options={"verify_signature": False})
    assert datos["aud"] == URL_MCP
    assert datos["exp"] - datos["iat"] <= 300
    assert "realm_access" not in datos


async def test_un_correo_sin_verificar_no_entra(red: Red, claves: dict[str, str]) -> None:
    http, _ = _conexion(red, Persona("admin@prueba.pe", claves["admin@prueba.pe"]), InMemoryOAuthStore())
    with pytest.raises(OAuthError, match="rejected"):
        async with http, Client(streamable_http_client(URL_MCP, http_client=http)) as cliente:
            await cliente.list_tools()


async def _registrar(direccion: str) -> httpx2.Response:
    async with httpx2.AsyncClient() as http:
        return await http.post(
            f"{REINO}/clients-registrations/openid-connect",
            json={
                "client_name": "Registro",
                "redirect_uris": [direccion],
                "token_endpoint_auth_method": "none",
                "grant_types": ["authorization_code", "refresh_token"],
                "scope": "agebatp:leer agebatp:escribir",
            },
        )


async def test_solo_se_registran_clientes_de_confianza() -> None:
    assert (await _registrar("https://atacante.prueba/callback")).status_code == 403
    for direccion in (
        "https://claude.ai/api/mcp/auth_callback",
        "https://chatgpt.com/connector_platform_oauth_redirect",
    ):
        assert (await _registrar(direccion)).status_code == 201


async def test_exige_pkce() -> None:
    cliente = (await _registrar("http://127.0.0.1:9999/callback")).json()["client_id"]
    async with httpx2.AsyncClient() as http:
        respuesta = await http.get(
            f"{REINO}/protocol/openid-connect/auth",
            params={
                "client_id": cliente,
                "response_type": "code",
                "redirect_uri": "http://127.0.0.1:9999/callback",
                "scope": "agebatp:leer",
            },
        )
    assert "error=invalid_request" in respuesta.headers.get("location", "")
