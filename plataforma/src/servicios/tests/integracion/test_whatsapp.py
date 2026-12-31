"""El agente por WhatsApp: quién puede llamar, qué puede hacer y qué documentos ve quien no tiene cuenta."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any
from uuid import uuid4

import httpx2
import pytest

from agebatp.api.contexto import Dependencias
from agebatp.documentos.ingesta import Ingesta
from tests.archivos import NORMA, pdf
from tests.integracion.conftest import CUENTA_WHATSAPP, Entorno, abrir_api
from tests.integracion.modelos import (
    DepositoEnMemoria,
    Guion,
    LectorDePrueba,
    ModeloDeGuion,
    RevisorDePalabras,
    VectoresDePalabras,
)

LISTAR = ("consultar_actividades", {"solo_atrasadas": True})
MENSAJES = "/v1/whatsapp/mensajes"
DOCUMENTOS = "/v1/whatsapp/documentos"


@asynccontextmanager
async def canal(
    entorno: Entorno, *pasos: Guion, cuenta: str | None = CUENTA_WHATSAPP
) -> AsyncIterator[tuple[httpx2.AsyncClient, httpx2.AsyncClient, ModeloDeGuion]]:
    """El bot, la web de Ana y el modelo."""
    modelo = ModeloDeGuion(*pasos)
    dependencias = Dependencias(modelo=modelo, revisor=RevisorDePalabras())
    async with abrir_api(entorno, dependencias, cuenta_whatsapp=cuenta) as api, api("ana") as bot, api("ana") as ana:
        bot.headers["Authorization"] = f"Bearer {entorno.token_whatsapp()}"
        yield bot, ana, modelo


def mensaje(texto: str, quien: str = "ana", **datos: Any) -> dict[str, Any]:
    return {"id": str(uuid4()), "uid": f"uid-{quien}", "texto": texto, **datos}


async def test_responde_con_los_permisos_y_la_memoria_de_la_persona(entorno: Entorno) -> None:
    guion: list[Guion] = [[LISTAR], "Hay 1 actividad atrasada [1].", "Era la visita al CEBA Uno.", "Hola, Beto."]
    async with canal(entorno, *guion) as (bot, ana, modelo):
        pedido = mensaje("¿Qué tengo atrasado?")
        primera = (await bot.post(MENSAJES, json=pedido)).json()
        assert (primera["estado"], primera["texto"]) == ("listo", "Hay 1 actividad atrasada.")
        assert primera["fuentes"][0].startswith("Planificador, al ")
        assert (await bot.post(MENSAJES, json=pedido)).json() == primera  # un reintento no gasta otra respuesta
        # Por WhatsApp solo se consulta: ninguna herramienta que cambie algo llega al modelo.
        ofrecidas = modelo.funciones[0]
        assert {"consultar_actividades", "consultar_indicador", "buscar_documentos"} <= ofrecidas
        assert not [f for f in ofrecidas if f.startswith(("guardar", "preparar", "confirmar", "dar_", "registrar"))]

        await bot.post(MENSAJES, json=mensaje("¿Cuál era?"))
        assert "¿Qué tengo atrasado?" in str(modelo.contenidos[2])
        await bot.post(MENSAJES, json=mensaje("Hola", "beto"))
        assert "¿Qué tengo atrasado?" not in str(modelo.contenidos[3])
        # La persona ve la misma conversación en la web.
        [conversacion] = (await ana.get("/v1/agente/conversaciones")).json()["elementos"]
        turnos = (await ana.get(f"/v1/agente/conversaciones/{conversacion['id']}")).json()
        assert [t["canal"] for t in turnos] == ["whatsapp", "whatsapp"]
    async with entorno.como() as conexion:
        cursor = await conexion.execute("SELECT DISTINCT cliente FROM auditoria WHERE operacion = %s", (LISTAR[0],))
        assert [f["cliente"] for f in await cursor.fetchall()] == ["whatsapp"]


async def test_sin_una_cuenta_activa_no_responde(entorno: Entorno) -> None:
    async with canal(entorno) as (bot, _, modelo):
        for quien in ("inactivo", "desconocido"):
            assert (await bot.post(MENSAJES, json=mensaje("Hola", quien))).status_code == 403
        assert not modelo.contenidos


@pytest.mark.parametrize(
    "cambios",
    [
        {"email": "otra@prueba.iam.gserviceaccount.com"},
        {"email_verified": False},
        {"aud": "otro-servicio"},
        {"iss": "https://emisor.falso"},
        {"exp": 1},
    ],
)
async def test_solo_entra_la_cuenta_del_agente(entorno: Entorno, cambios: dict[str, Any]) -> None:
    async with canal(entorno) as (bot, _, _):
        bot.headers["Authorization"] = f"Bearer {entorno.token_whatsapp(**cambios)}"
        assert (await bot.post(MENSAJES, json=mensaje("Hola"))).status_code == 401


async def test_los_tokens_no_sirven_en_el_otro_canal(entorno: Entorno) -> None:
    async with canal(entorno) as (bot, ana, _):
        assert (await ana.post(MENSAJES, json=mensaje("Hola", "admin"))).status_code == 401
        assert (await bot.get("/v1/yo")).status_code == 401
    async with canal(entorno, cuenta=None) as (bot, _, _):
        assert (await bot.post(MENSAJES, json=mensaje("Hola"))).status_code == 401


async def test_el_publico_solo_encuentra_documentos_publicos(entorno: Entorno) -> None:
    reservada = ["Directiva interna", "El plazo de la visita de monitoreo reservado es de noventa días."]
    deposito = DepositoEnMemoria(
        {"entrada/publico/norma/Directiva 5-2026.pdf": pdf(NORMA), "entrada/todos/norma/Interna.pdf": pdf([reservada])}
    )
    async with entorno.como("conocimiento") as conexion:
        await conexion.set_autocommit(True)
        await Ingesta(conexion, VectoresDePalabras(), deposito, LectorDePrueba([])).ejecutar(entorno.firestore)
    async with canal(entorno) as (bot, _, _):
        hallado = (await bot.post(DOCUMENTOS, json={"consulta": "plazo de la visita de monitoreo"})).json()
        assert hallado["fragmentos"]
        assert all(f["cita"].startswith("Directiva 5-2026") for f in hallado["fragmentos"])
        nada = (await bot.post(DOCUMENTOS, json={"consulta": "presupuesto aeroespacial"})).json()
        assert nada["fragmentos"] == [] and "No hay evidencia" in nada["avisos"][0]
