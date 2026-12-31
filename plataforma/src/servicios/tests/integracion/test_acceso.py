"""Quién entra, qué ve y qué se le niega."""

from typing import Any

import httpx2
import psycopg
import pytest

from tests.integracion.conftest import (
    EMISOR,
    ESCRITURA,
    LECTURA,
    URL,
    Conectar,
    Emisor,
    Entorno,
    Repartidor,
    error_de,
    instancias,
    llamar,
    sesion,
)

INICIAR = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}


async def pedir(repartidor: Repartidor, token: str | None, **cabeceras: str) -> httpx2.Response:
    if token:
        cabeceras["Authorization"] = f"Bearer {token}"
    async with httpx2.AsyncClient(transport=repartidor) as http:
        return await http.post(
            URL, json=INICIAR, headers={"Accept": "application/json, text/event-stream", **cabeceras}
        )


async def test_sin_token_indica_donde_iniciar_sesion(repartidor: Repartidor) -> None:
    respuesta = await pedir(repartidor, None)
    assert respuesta.status_code == 401
    assert "resource_metadata=" in respuesta.headers["www-authenticate"]
    async with httpx2.AsyncClient(transport=repartidor) as http:
        datos = (await http.get("https://mcp.prueba/.well-known/oauth-protected-resource/mcp")).json()
    assert datos["resource"] == URL
    assert datos["authorization_servers"] == [EMISOR]
    assert "agebatp:escribir" in datos["scopes_supported"]


@pytest.mark.parametrize(
    "cambios",
    [
        {"aud": "https://otro-servicio.prueba"},
        {"iss": "https://emisor-falso.prueba"},
        {"exp": 1},
        {"exp": None},
        {"email_verified": False},
        {"email": None},
        {"typ": "ID"},
    ],
)
async def test_tokens_que_no_sirven(repartidor: Repartidor, emisor: Emisor, cambios: dict[str, Any]) -> None:
    respuesta = await pedir(repartidor, emisor.token("admin@prueba.pe", **cambios))
    assert respuesta.status_code == 401


async def test_firma_ajena_y_basura(repartidor: Repartidor, emisor: Emisor) -> None:
    assert (await pedir(repartidor, emisor.token("admin@prueba.pe", clave=emisor.ajena))).status_code == 401
    assert (await pedir(repartidor, "no-es-un-token")).status_code == 401


async def test_claves_desconocidas_no_saturan_al_emisor(repartidor: Repartidor, emisor: Emisor) -> None:
    antes = len(emisor.consultas)
    for numero in range(10):
        token = emisor.token("admin@prueba.pe", clave=emisor.ajena, kid=f"inventada-{numero}")
        assert (await pedir(repartidor, token)).status_code == 401
    assert len(emisor.consultas) - antes <= 2  # una por instancia


async def test_sin_el_alcance_minimo(repartidor: Repartidor, emisor: Emisor) -> None:
    assert (await pedir(repartidor, emisor.token("admin@prueba.pe", "openid email"))).status_code == 403


async def test_host_ajeno(repartidor: Repartidor, emisor: Emisor) -> None:
    respuesta = await pedir(repartidor, emisor.token("admin@prueba.pe"), Host="atacante.prueba")
    assert respuesta.status_code == 421


@pytest.mark.parametrize("quien", ["desconocido", "inactivo"])
async def test_cuenta_sin_acceso(conectar: Conectar, quien: str) -> None:
    async with conectar(quien) as cliente:
        assert (await cliente.list_tools()).tools == []
        assert "no tiene acceso" in await error_de(cliente, "consultar_actividades")


async def test_cada_rol_ve_solo_sus_herramientas(conectar: Conectar) -> None:
    vistas: dict[str, set[str]] = {}
    for quien in ("admin", "jefa", "ana", "director"):
        async with conectar(quien) as cliente:
            vistas[quien] = {h.name for h in (await cliente.list_tools()).tools}
    assert vistas["admin"] == vistas["jefa"]
    assert vistas["admin"] - vistas["ana"] == {"actualizar_institucion", "consultar_auditoria", "revisar_concepto"}
    assert vistas["director"] == {
        "consultar_mi_acceso",
        "buscar",
        "ver_detalle",
        "consultar_instituciones",
        "actualizar_institucion",
        "buscar_documentos",
        "leer_documento",
    }


async def test_conexion_de_solo_lectura(conectar: Conectar) -> None:
    async with conectar("admin", LECTURA) as cliente:
        nombres = {h.name for h in (await cliente.list_tools()).tools}
        assert "consultar_actividades" in nombres
        assert not {"guardar_actividad", "confirmar_eliminacion", "actualizar_institucion"} & nombres
        assert "solo lectura" in await error_de(cliente, "guardar_actividad", titulo="No debe crearse")


async def test_servidor_en_solo_lectura(entorno: Entorno, emisor: Emisor) -> None:
    async with (
        instancias(entorno, 1, solo_lectura=True) as repartidor,
        sesion(repartidor, emisor.token("admin@prueba.pe", ESCRITURA)) as cliente,
    ):
        assert "solo lectura" in await error_de(cliente, "guardar_actividad", titulo="No debe crearse")


async def test_dos_personas_ven_solo_lo_suyo(conectar: Conectar) -> None:
    async with conectar("ana") as ana, conectar("director") as director:
        assert (await llamar(ana, "consultar_mi_acceso"))["rol"] == "personal"
        assert (await llamar(ana, "consultar_instituciones"))["instituciones"]["total"] == 3
        propias = (await llamar(director, "consultar_instituciones"))["instituciones"]
        assert [i["id"] for i in propias["elementos"]] == ["ceba-1"]
        assert "tu institución" in await error_de(director, "ver_detalle", tipo="CEBA", id="ceba-2")
        for tipo, identificador in (
            ("actividad", "act-1"),
            ("expediente", "MPT2026-EXT-1"),
            ("ficha", "ficha-1"),
            ("informe", "inf-1"),
        ):
            assert "no permite" in await error_de(director, "ver_detalle", tipo=tipo, id=identificador)
        # Llamar por su nombre a una herramienta que no aparece en la lista tampoco funciona.
        assert "no permite" in await error_de(director, "consultar_actividades")
        assert "no permite" in await error_de(ana, "consultar_auditoria")
        encontradas = await llamar(director, "buscar", texto="ceba")
        assert [(g["tipo"], g["total"]) for g in encontradas["grupos"]] == [("institucion", 1)]


async def test_otra_cuenta_con_el_mismo_correo_no_hereda_el_acceso(
    entorno: Entorno, emisor: Emisor, conectar: Conectar
) -> None:
    async with conectar("jefa") as cliente:
        assert (await llamar(cliente, "consultar_mi_acceso"))["rol"] == "jefatura"
    token = emisor.token("jefa@prueba.pe", sub="cuenta-distinta")
    async with instancias(entorno, 1) as repartidor, sesion(repartidor, token) as intrusa:
        assert "no tiene acceso" in await error_de(intrusa, "consultar_mi_acceso")


async def test_la_base_impide_lo_que_el_servidor_no_debe_hacer(entorno: Entorno) -> None:
    prohibidas = [
        "UPDATE personas SET rol = 'admin'",
        "INSERT INTO personas (correo, nombre, rol) VALUES ('x@prueba.pe', 'X', 'admin')",
        "DELETE FROM auditoria",
        "UPDATE auditoria SET rol = 'x'",
        "DELETE FROM expedientes",
        "CREATE TABLE intrusa (id int)",
        "UPDATE conceptos SET contrato = '{}'",
        "DELETE FROM verificaciones",
        "INSERT INTO dias_inhabiles VALUES ('2030-01-02', 'x', 'x')",
        "UPDATE documentos SET acceso = 'todos'",
    ]
    async with entorno.como("mcp") as conexion:
        for sentencia in prohibidas:
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                async with conexion.transaction():
                    await conexion.execute(sentencia)


async def test_cuota_compartida_entre_instancias(entorno: Entorno, emisor: Emisor) -> None:
    async with entorno.como() as conexion:
        await conexion.execute("DELETE FROM cuotas")
    async with (
        instancias(entorno, 2, cuota_por_minuto=4) as repartidor,
        sesion(repartidor, emisor.token("beto@prueba.pe")) as cliente,
    ):
        respuestas = [await cliente.call_tool("consultar_mi_acceso", {}) for _ in range(9)]
    # Si el minuto cambia a mitad de la prueba, la cuota empieza otra vez.
    assert 4 <= sum(not r.is_error for r in respuestas) <= 8


async def test_salud(repartidor: Repartidor) -> None:
    async with httpx2.AsyncClient(transport=repartidor) as http:
        assert (await http.get("https://mcp.prueba/salud")).json()["estado"] == "activo"
        assert (await http.get("https://mcp.prueba/listo")).json() == {"estado": "listo"}
