"""Lo que reemplaza a los servicios de pago cuando el sistema corre en un servidor propio."""

import io
import json
import shutil
import sys
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx2
import pytest
from google.genai import types
from pydantic import ValidationError
from reportlab.pdfgen.canvas import Canvas
from typer.testing import CliRunner

from agebatp import cloudflare
from agebatp.cli import aplicacion
from agebatp.cloudflare import (
    ClienteCloudflare,
    CupoAgotado,
    FichasCloudflare,
    ModeloCloudflare,
    OrdenadorCloudflare,
    VectoresCloudflare,
)
from agebatp.configuracion import Configuracion
from agebatp.documentos.carpeta import DepositoLocal
from agebatp.documentos.drive import AccesoDrive, guardar_acceso_en_archivo
from agebatp.documentos.extraccion import ArchivoNoAdmitido
from agebatp.documentos.google import DIMENSIONES
from agebatp.documentos.optico import LectorTesseract, paginas_en_imagen
from agebatp.operacion.programador import TAREAS, Tarea, ejecutar, entorno_de
from agebatp.proveedores import crear_modelo, crear_optico, deposito_de_informes
from agebatp.tiempo import LIMA

type Responder = Callable[[httpx2.Request], httpx2.Response]


def _configuracion(**cambios: Any) -> Configuracion:
    datos = {
        "entorno": "local",
        "proyecto": "prueba",
        "bd_servidor": "nada",
        "bd_usuario": "nadie",
        "proveedor_ia": "cloudflare",
        "cloudflare_cuenta": "0" * 32,
        "cloudflare_clave": "clave-de-prueba",
    }
    return Configuracion.model_validate(datos | cambios)


def _cliente(responder: Responder) -> ClienteCloudflare:
    return ClienteCloudflare(_configuracion(), httpx2.MockTransport(responder))


def _error(estado: int, codigo: int) -> httpx2.Response:
    return httpx2.Response(estado, json={"success": False, "errors": [{"code": codigo, "message": "dato privado"}]})


def _dice(texto: str, **mensaje: Any) -> httpx2.Response:
    return httpx2.Response(
        200,
        json={
            "choices": [{"message": {"content": texto, **mensaje}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 3},
        },
    )


def _pdf(*paginas: str) -> bytes:
    salida = io.BytesIO()
    lienzo = Canvas(salida)
    for texto in paginas:
        lienzo.setFont("Helvetica", 22)
        lienzo.drawString(60, 700, texto)
        lienzo.showPage()
    lienzo.save()
    return salida.getvalue()


@pytest.fixture(autouse=True)
def _sin_esperas(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cloudflare, "_ESPERAS", (0, 0, 0))


# Modelos


async def test_una_vuelta_con_herramientas() -> None:
    pedidos: list[dict[str, Any]] = []

    def responder(peticion: httpx2.Request) -> httpx2.Response:
        assert peticion.headers["authorization"] == "Bearer clave-de-prueba"
        assert peticion.url.path == f"/client/v4/accounts/{'0' * 32}/ai/v1/chat/completions"
        pedidos.append(json.loads(peticion.content))
        if len(pedidos) == 1:
            funcion = {"name": "buscar", "arguments": '{"texto": "acta"}'}
            respuesta = _dice("", tool_calls=[{"id": "a1", "type": "function", "function": funcion}]).json()
            respuesta["choices"][0]["finish_reason"] = "tool_calls"
            return httpx2.Response(200, json=respuesta)
        return _dice("Hay 12 actas [1].")

    modelo = ModeloCloudflare(_configuracion(), _cliente(responder))
    funcion = types.FunctionDeclaration(
        name="buscar", description="Busca", parameters_json_schema={"type": "object", "properties": {}}
    )
    contenidos = [types.Content(role="user", parts=[types.Part(text="¿Cuántas actas hay?")])]
    primera = await modelo.responder("Eres útil", contenidos, [funcion])
    assert primera.completa
    assert [(x.nombre, x.argumentos, x.id) for x in primera.llamadas] == [("buscar", {"texto": "acta"}, "a1")]

    resultado = types.FunctionResponse(id="a1", name="buscar", response={"total": 12})
    contenidos += [primera.contenido, types.Content(role="user", parts=[types.Part(function_response=resultado)])]
    segunda = await modelo.responder("Eres útil", contenidos, [])
    assert (segunda.texto, segunda.tokens_entrada, segunda.tokens_salida) == ("Hay 12 actas [1].", 10, 3)
    assert pedidos[0]["tools"][0]["function"]["name"] == "buscar"
    assert "tools" not in pedidos[1]
    assert [m["role"] for m in pedidos[1]["messages"]] == ["system", "user", "assistant", "tool"]
    assert pedidos[1]["messages"][2]["tool_calls"][0]["id"] == pedidos[1]["messages"][3]["tool_call_id"]
    assert json.loads(pedidos[1]["messages"][3]["content"]) == {"total": 12}


async def test_argumentos_ilegibles_y_respuesta_cortada() -> None:
    def responder(_: httpx2.Request) -> httpx2.Response:
        respuesta = _dice("", tool_calls=[{"function": {"name": "buscar", "arguments": "{mal"}}]).json()
        respuesta["choices"][0]["finish_reason"] = "length"
        return httpx2.Response(200, json=respuesta)

    respuesta = await ModeloCloudflare(_configuracion(), _cliente(responder)).responder("", [], [])
    assert respuesta.llamadas[0].argumentos == {"argumentos_ilegibles": "{mal"}
    assert respuesta.llamadas[0].id
    assert not respuesta.completa


async def test_sin_cupo_no_insiste_y_lo_dice() -> None:
    veces = 0

    def responder(_: httpx2.Request) -> httpx2.Response:
        nonlocal veces
        veces += 1
        return _error(429, 3036)

    with pytest.raises(CupoAgotado, match=r"7 p\. m\."):
        await _cliente(responder).pedir("v1/embeddings", {})
    assert veces == 1


async def test_una_falla_pasajera_se_repite_y_una_definitiva_no() -> None:
    respuestas = [_error(429, 3040), _error(503, 1), httpx2.Response(200, json={"listo": True})]
    assert await _cliente(lambda _: respuestas.pop(0)).pedir("x", {}) == {"listo": True}

    respuestas = [_error(403, 5035)]
    with pytest.raises(RuntimeError, match=r"403 \[5035\]") as falla:
        await _cliente(lambda _: respuestas.pop(0)).pedir("x", {})
    assert "privado" not in str(falla.value)


async def test_vectores_del_tamano_de_la_columna() -> None:
    def responder(peticion: httpx2.Request) -> httpx2.Response:
        textos = json.loads(peticion.content)["input"]
        filas = [{"index": i, "embedding": [float(len(t)), 1.0]} for i, t in enumerate(textos)]
        return httpx2.Response(200, json={"data": filas[::-1]})

    vectores = VectoresCloudflare(_configuracion(), _cliente(responder))
    salida = await vectores.de_documentos([("A", "x" * i) for i in range(40)])
    assert [v[0] for v in salida] == [float(i + 2) for i in range(40)]
    assert {len(v) for v in salida} == {DIMENSIONES}
    vacio = VectoresCloudflare(_configuracion(), _cliente(lambda _: httpx2.Response(200, json={"data": []})))
    with pytest.raises(RuntimeError):
        await vacio.de_consulta("hola")


@pytest.mark.parametrize(("escala", "esperado"), [((0.9, 0.1), [0.1, 0.9, 0.0]), ((2.0, -2.0), [0.119, 0.881, 0.0])])
async def test_puntajes_en_el_orden_pedido(escala: tuple[float, float], esperado: list[float]) -> None:
    def responder(peticion: httpx2.Request) -> httpx2.Response:
        assert json.loads(peticion.content)["top_k"] == 3
        filas = [{"id": 1, "score": escala[0]}, {"id": 0, "score": escala[1]}]
        return httpx2.Response(200, json={"result": {"response": filas}})

    ordenador = OrdenadorCloudflare(_configuracion(), _cliente(responder))
    puntajes = await ordenador.puntuar("plazo", [("A", "a"), ("B", "b"), ("C", "c")])
    assert [round(p, 3) for p in puntajes] == esperado


async def test_la_ficha_va_como_imagen_y_se_repite_si_el_json_no_sirve() -> None:
    pedidos: list[Any] = []
    respuestas = ["no es json", '```json\n{"docente": "Rosa Paz", "criterios": []}\n```']

    def responder(peticion: httpx2.Request) -> httpx2.Response:
        pedidos.append(json.loads(peticion.content)["messages"][1]["content"])
        return _dice(respuestas.pop(0))

    ficha = await FichasCloudflare(_configuracion(), _cliente(responder)).leer(_pdf("Uno", "Dos"), "EBA")
    assert ficha.docente == "Rosa Paz"
    assert len(pedidos) == 2
    assert [p["type"] for p in pedidos[0]] == ["image_url", "image_url", "text"]
    assert pedidos[0][0]["image_url"]["url"].startswith("data:image/jpeg;base64,")
    with pytest.raises(ArchivoNoAdmitido, match="el máximo es 1"):
        paginas_en_imagen(_pdf("Uno", "Dos"), 1)


# Archivos


async def test_deposito_en_una_carpeta(tmp_path: Path) -> None:
    deposito = DepositoLocal(tmp_path / "documentos")
    assert await deposito.listar("entrada/") == []
    await deposito.guardar("entrada/todos/norma/a.pdf", b"uno", "application/pdf")
    await deposito.guardar("entrada/todos/norma/a.pdf", b"nuevo", "application/pdf")
    assert [(a.ruta, a.tamano) for a in await deposito.listar("entrada/")] == [("entrada/todos/norma/a.pdf", 5)]
    await deposito.mover("entrada/todos/norma/a.pdf", "originales/a.pdf")
    assert await deposito.listar("entrada/") == []
    assert await deposito.leer("originales/a.pdf") == b"nuevo"
    await deposito.borrar("originales/a.pdf")
    await deposito.borrar("originales/a.pdf")
    for ruta in ("../fuera.txt", "/etc/passwd", "a/../../fuera.txt", ""):
        with pytest.raises(ValueError, match="sale del depósito"):
            await deposito.guardar(ruta, b"x", "text/plain")


def test_el_permiso_de_drive_solo_lo_lee_el_sistema(tmp_path: Path) -> None:
    acceso = AccesoDrive.model_validate({"cliente_id": "a", "cliente_secreto": "b", "token_de_renovacion": "c"})
    ruta = tmp_path / "secretos" / "drive.json"
    guardar_acceso_en_archivo(ruta, acceso)
    guardar_acceso_en_archivo(ruta, acceso)
    assert ruta.stat().st_mode & 0o777 == 0o600
    assert AccesoDrive.model_validate_json(ruta.read_text()) == acceso


@pytest.mark.skipif(not shutil.which("tesseract"), reason="Falta Tesseract")
async def test_lee_paginas_escaneadas() -> None:
    bloques = await LectorTesseract().leer(_pdf("Resolucion 045 del area", "Segunda pagina"))
    assert [b.pagina for b in bloques] == [1, 2]
    assert "045" in bloques[0].texto


def test_la_configuracion_elige_los_servicios(tmp_path: Path) -> None:
    c = _configuracion(carpeta_archivos=tmp_path, ocr_local=True)
    assert isinstance(crear_modelo(c), ModeloCloudflare)
    assert isinstance(crear_optico(c), LectorTesseract)
    assert isinstance(deposito_de_informes(c), DepositoLocal)
    assert deposito_de_informes(_configuracion()) is None
    with pytest.raises(ValidationError, match="AGEBATP_CLOUDFLARE_CLAVE"):
        _configuracion(cloudflare_clave=None)


# Tareas programadas


def _hora(texto: str) -> datetime:
    return datetime.fromisoformat(texto).replace(tzinfo=LIMA)


@pytest.mark.parametrize(
    ("desde", "hasta", "toca"),
    [
        ("2026-05-04 07:29", "2026-05-04 07:30", True),
        ("2026-05-04 07:30", "2026-05-04 07:31", False),  # ese turno ya se atendió
        ("2026-05-04 07:28", "2026-05-04 07:29", False),
        ("2026-05-04 06:50", "2026-05-04 09:10", True),  # una tarea larga no se come el turno
        ("2026-05-03 07:29", "2026-05-03 07:31", False),  # domingo
    ],
)
def test_turnos(desde: str, hasta: str, toca: bool) -> None:
    tarea = Tarea(("avisos", "vencimientos"), "avisos", frozenset({7}), 30, frozenset(range(5)))
    assert tarea.toca(_hora(desde), _hora(hasta)) is toca


def test_cada_tarea_recibe_solo_su_clave() -> None:
    entorno = {"AGEBATP_BD_CLAVE_AVISOS": "a", "AGEBATP_BD_CLAVE_INFORMES": "i", "AGEBATP_BD_CLAVE": "otra", "X": "1"}
    assert entorno_de("avisos", entorno) == {
        "X": "1",
        "AGEBATP_BD_USUARIO": "servicio_avisos",
        "AGEBATP_BD_CLAVE": "a",
    }
    with pytest.raises(KeyError):
        entorno_de("conocimiento", entorno)


async def test_una_tarea_que_falla_no_detiene_a_las_demas(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AGEBATP_BD_CLAVE_AVISOS", "a")
    tarea = Tarea(("import sys; sys.exit(3)",), "avisos", frozenset({7}), 0)
    assert await ejecutar(tarea, (sys.executable, "-c")) is False
    assert await ejecutar(Tarea(("pass",), "avisos", frozenset({7}), 0), (sys.executable, "-c")) is True


def test_los_documentos_se_procesan_con_el_cupo_renovado() -> None:
    """El uso gratuito se renueva a las 7 p. m. de Lima."""
    documentos = next(t for t in TAREAS if t.orden == ("documentos", "procesar"))
    assert documentos.horas == {19}


def test_una_orden_a_mano_usa_el_usuario_del_servicio(monkeypatch: pytest.MonkeyPatch) -> None:
    llamadas: list[tuple[list[str], dict[str, str]]] = []
    monkeypatch.setattr("agebatp.cli.os.execve", lambda _, orden, entorno: llamadas.append((orden, entorno)))
    monkeypatch.setenv("AGEBATP_BD_CLAVE_CONOCIMIENTO", "una")
    monkeypatch.setenv("AGEBATP_BD_CLAVE_AVISOS", "otra")
    consola = CliRunner()

    assert consola.invoke(aplicacion, ["como", "conocimiento", "documentos", "retirar", "--help"]).exit_code == 0
    orden, entorno = llamadas.pop()
    assert orden[-3:] == ["documentos", "retirar", "--help"]
    assert (entorno["AGEBATP_BD_USUARIO"], entorno["AGEBATP_BD_CLAVE"]) == ("servicio_conocimiento", "una")
    assert "AGEBATP_BD_CLAVE_AVISOS" not in entorno

    pedida = consola.invoke(aplicacion, ["como", "postgres", "personas", "aplicar", "personas.csv"], input="secreta\n")
    assert "secreta" not in pedida.output
    assert llamadas.pop()[1]["AGEBATP_BD_CLAVE"] == "secreta"

    assert consola.invoke(aplicacion, ["como", "api", "base", "migrar"]).exit_code != 0
    assert not llamadas
