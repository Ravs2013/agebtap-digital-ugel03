"""Avisos, vencimientos, reclamos y personal, con la base y Firestore reales."""

from collections.abc import AsyncIterator
from typing import Any
from uuid import uuid4

import psycopg
import pytest

from agebatp.agente.conversaciones import borrar_conversaciones_antiguas
from agebatp.api.contexto import Dependencias
from agebatp.avisos.bandeja import NuevoAviso, TipoAviso, crear_avisos
from agebatp.avisos.canales import Mensaje, NoEntregado
from agebatp.avisos.envio import despachar
from agebatp.avisos.vencimientos import avisar_vencimientos
from agebatp.avisos.vigilancia import vigilar_actividades
from agebatp.datos.postgres import Conexion
from agebatp.reclamos.servicio import plazo_de_reclamos, registrar_nuevos
from agebatp.tiempo import ahora, hoy_lima
from tests.integracion.conftest import ORIGEN, Entorno, abrir_api
from tests.integracion.modelos import CuentasEnMemoria


@pytest.fixture
async def tarea(entorno: Entorno) -> AsyncIterator[Conexion]:
    async with entorno.como("avisos") as conexion:
        await conexion.set_autocommit(True)
        yield conexion


async def titulos(entorno: Entorno, quien: str) -> list[str]:
    async with abrir_api(entorno) as api, api(quien) as cliente:
        bandeja = (await cliente.get("/v1/avisos", params={"solo_sin_leer": True, "limite": 100})).json()
    return [a["titulo"] for a in bandeja["avisos"]["elementos"]]


async def test_cambios_de_actividades(entorno: Entorno, tarea: Conexion) -> None:
    hoy = hoy_lima()
    documento = entorno.firestore.document("actividades/avisada")
    datos: dict[str, Any] = {"title": "Taller", "date": hoy.isoformat(), "estado": "pendiente", "assigned": [3]}
    await documento.set(datos)
    assert await vigilar_actividades(tarea, entorno.firestore) == 0  # la primera revisión solo anota
    await documento.update({"location": "CEBA Dos"})
    assert await vigilar_actividades(tarea, entorno.firestore) == 1
    assert await vigilar_actividades(tarea, entorno.firestore) == 0
    await documento.update({"assigned": [3, 4]})
    assert await vigilar_actividades(tarea, entorno.firestore) == 1
    # Volver a un estado anterior también es un cambio.
    await documento.update({"assigned": [3]})
    await vigilar_actividades(tarea, entorno.firestore)
    await documento.update({"assigned": [3, 4]})
    await vigilar_actividades(tarea, entorno.firestore)
    de_beto = [t for t in await titulos(entorno, "beto") if t.endswith(": Taller")]
    assert len(de_beto) == 3
    await documento.delete()
    assert await vigilar_actividades(tarea, entorno.firestore) == 2
    assert await vigilar_actividades(tarea, entorno.firestore) == 0
    assert "Se canceló una actividad: Taller" in await titulos(entorno, "ana")


class Canal:
    def __init__(self, *fallas: Exception | None) -> None:
        self.fallas = list(fallas)
        self.mensajes: list[Mensaje] = []

    async def enviar(self, mensaje: Mensaje) -> None:
        falla = self.fallas.pop(0) if self.fallas else None
        if falla:
            raise falla
        self.mensajes.append(mensaje)


async def _persona(conexion: Conexion, quien: str) -> Any:
    cursor = await conexion.execute("SELECT id FROM personas WHERE correo = %s", (f"{quien}@prueba.pe",))
    return (await cursor.fetchone() or {})["id"]


async def test_ningun_envio_se_repite(entorno: Entorno, tarea: Conexion) -> None:
    async with entorno.como() as conexion:
        await conexion.execute("DELETE FROM envios")
    ana = await _persona(tarea, "ana")
    async with abrir_api(entorno) as api, api("ana") as cliente:
        malo = await cliente.put("/v1/avisos/preferencias", json={"whatsapp": True})
        assert malo.status_code == 422
        activas = {"correo": True, "whatsapp": True, "telefono": "51999888777"}
        assert (await cliente.put("/v1/avisos/preferencias", json=activas)).json() == activas
        assert (await cliente.get("/v1/avisos/preferencias")).json() == activas
    nuevo = NuevoAviso(persona_id=ana, clave="prueba/1", tipo=TipoAviso.INFORME, titulo="A", cuerpo="B", enlace="/?x=1")
    await crear_avisos(tarea, [nuevo, nuevo])
    correo, whatsapp = Canal(NoEntregado("luego", definitivo=False)), Canal(TimeoutError())
    canales: dict[str, Any] = {"correo": correo, "whatsapp": whatsapp}
    primero = await despachar(tarea, canales, ORIGEN)
    assert (primero.enviados, primero.por_reintentar, primero.fallidos) == (0, 1, 1)
    assert (await despachar(tarea, canales, ORIGEN)).enviados == 0  # todavía no toca
    await tarea.execute("UPDATE envios SET proximo_en = now() WHERE estado = 'pendiente'")
    assert (await despachar(tarea, canales, ORIGEN)).enviados == 1
    assert correo.mensajes[0].enlace == f"{ORIGEN}/?x=1"
    assert whatsapp.mensajes == []  # quedó en duda: no se arriesga un segundo mensaje

    await crear_avisos(tarea, [nuevo.model_copy(update={"clave": "prueba/2"})])
    await tarea.execute(
        "UPDATE envios SET estado = 'enviando', iniciado_en = now() - interval '1 hour' WHERE estado = 'pendiente'"
    )
    assert (await despachar(tarea, canales, ORIGEN)).enviados == 0
    cursor = await tarea.execute("SELECT estado, count(*) AS n FROM envios GROUP BY estado")
    assert {f["estado"]: f["n"] for f in await cursor.fetchall()} == {"enviado": 1, "incierto": 3}
    assert (await despachar(tarea, {}, ORIGEN)).enviados == 0

    async with abrir_api(entorno) as api, api("ana") as cliente, api("beto") as beto:
        bandeja = (await cliente.get("/v1/avisos")).json()
        identificador = bandeja["avisos"]["elementos"][0]["id"]
        await beto.post("/v1/avisos/leidos", json={"avisos": [identificador]})
        assert (await cliente.get("/v1/avisos")).json()["sin_leer"] == bandeja["sin_leer"]
        await cliente.post("/v1/avisos/leidos", json={"avisos": [identificador]})
        assert (await cliente.get("/v1/avisos")).json()["sin_leer"] == bandeja["sin_leer"] - 1
        await cliente.post("/v1/avisos/leidos", json={})
        assert (await cliente.get("/v1/avisos")).json()["sin_leer"] == 0


async def test_vencimientos(entorno: Entorno, tarea: Conexion) -> None:
    async with entorno.como() as conexion:
        cursor = await conexion.execute("SELECT es_dia_habil(hoy_lima()) AS habil")
        habil = (await cursor.fetchone() or {})["habil"]
    enviados = await avisar_vencimientos(tarea, entorno.firestore)
    if not habil:
        assert enviados == 0
        return
    assert enviados >= 2
    async with entorno.como() as conexion:
        cursor = await conexion.execute(
            "SELECT p.correo, a.cuerpo FROM avisos a JOIN personas p ON p.id = a.persona_id "
            "WHERE a.tipo = 'vencimientos'"
        )
        cuerpos = {f["correo"]: f["cuerpo"] for f in await cursor.fetchall()}
    assert "Actividades atrasadas (1):\n- Visita a CEBA Uno" in cuerpos["ana@prueba.pe"]
    assert "MPT2026-EXT-1" in cuerpos["ana@prueba.pe"]
    assert "Plazos de toda el área" in cuerpos["jefa@prueba.pe"]
    await avisar_vencimientos(tarea, entorno.firestore)
    async with entorno.como() as conexion:
        cursor = await conexion.execute("SELECT count(*) AS n FROM avisos WHERE tipo = 'vencimientos'")
        assert (await cursor.fetchone() or {})["n"] == enviados


async def test_reclamos(entorno: Entorno, tarea: Conexion) -> None:
    plazo = plazo_de_reclamos()
    assert await registrar_nuevos(tarea, entorno.firestore, plazo) == 0  # la primera revisión solo anota
    documento = entorno.firestore.document("reclamaciones/rec-nuevo")
    await documento.set(
        {"codigo": "LR-9", "estado": "pendiente", "createdAt": ahora(), "nombre": "Carla", "tipo": "Queja"}
    )
    assert await registrar_nuevos(tarea, entorno.firestore, plazo) == 1
    assert await registrar_nuevos(tarea, entorno.firestore, plazo) == 0
    assert "Reclamo nuevo: LR-9" in await titulos(entorno, "admin")
    async with (
        abrir_api(entorno) as api,
        api("admin") as admin,
        api("jefa") as jefa,
        api("ana") as ana,
        api("director") as director,
    ):
        assert (await ana.get("/v1/reclamos/LR-9")).status_code == 404
        assert (await ana.get("/v1/reclamos")).json() == []
        responsables = {q: str(await _persona(tarea, q)) for q in ("ana", "director")}
        asignar = "/v1/reclamos/LR-9/responsable"
        assert (await ana.put(asignar, json={"responsable_id": responsables["ana"]})).status_code == 403
        assert (await admin.put(asignar, json={"responsable_id": responsables["director"]})).status_code == 422
        asignado = await admin.put(asignar, json={"responsable_id": responsables["ana"]})
        assert asignado.json()["responsable"] == "Ana Personal"
        assert (await ana.get("/v1/reclamos/LR-9")).json()["contenido"]["nombre"] == "Carla"
        assert (await director.get("/v1/reclamos/LR-9")).status_code == 404
        respuesta = {"resultado": "atendida", "respuesta": "Se atendió el pedido y se comunicó por correo."}
        # La jefatura ve todos, pero asignar y responder sigue siendo de la administración y de quien lo tiene a cargo.
        assert (await jefa.get("/v1/reclamos/LR-9")).json()["contenido"]["nombre"] == "Carla"
        assert (await jefa.put(asignar, json={"responsable_id": responsables["ana"]})).status_code == 403
        assert (await jefa.post("/v1/reclamos/LR-9/respuesta", json=respuesta)).status_code == 403
        cerrado = await ana.post("/v1/reclamos/LR-9/respuesta", json=respuesta)
        assert cerrado.json()["estado"] == "atendida"
        assert cerrado.json()["cerrado_en"]
        assert (await ana.post("/v1/reclamos/LR-9/respuesta", json=respuesta)).status_code == 409
        assert (await admin.put(asignar, json={"responsable_id": responsables["ana"]})).status_code == 409
    assert "Tienes a tu cargo el reclamo LR-9" in await titulos(entorno, "ana")
    # Uno que se cierra desde la web actual también deja de contar.
    await entorno.firestore.document("reclamaciones/rec-2").update({"estado": "desestimada"})
    await registrar_nuevos(tarea, entorno.firestore, plazo)
    cursor = await tarea.execute("SELECT cerrado_en FROM atenciones_reclamo WHERE codigo = 'LR-2'")
    assert (await cursor.fetchone() or {})["cerrado_en"]
    await entorno.firestore.document("reclamaciones/rec-2").update({"estado": "pendiente"})
    await documento.delete()


NUEVA = {"nombre": "Nora Nueva", "correo": "Nora@prueba.pe", "cargo": "Especialista ETP", "telefono": "51911222333"}


async def test_alta_y_baja_de_personal(entorno: Entorno) -> None:
    cuentas = CuentasEnMemoria()
    usuarios = entorno.firestore.collection("usuarios")
    await usuarios.document("staff_40").set(
        {"nombre": "Nora", "email": "nora@prueba.pe", "staffId": 40, "rol": "personal"}
    )
    async with (
        abrir_api(entorno, Dependencias(cuentas=cuentas)) as api,
        api("admin") as admin,
        api("jefa") as jefa,
        api("nora") as nora,
    ):
        assert (await jefa.post("/v1/personal", json=NUEVA)).status_code == 403
        assert (await admin.post("/v1/personal", json=NUEVA | {"rol": "admin"})).status_code == 422
        assert (await admin.post("/v1/personal", json=NUEVA | {"correo": "director@prueba.pe"})).status_code == 409
        assert (await nora.get("/v1/yo")).status_code == 403

        cuentas.correo_caido = True
        alta = (await admin.post("/v1/personal", json=NUEVA)).json()
        assert (alta["especialista_id"], alta["enlace_enviado"]) == (40, False)
        cuentas.correo_caido = False
        assert (await admin.post(f"/v1/personal/{alta['persona_id']}/enlace")).json() == {"enviado": True}
        assert cuentas.enlaces == ["nora@prueba.pe"]
        # Si nadie puede abrir ese buzón, la administración entrega el enlace.
        directo = f"/v1/personal/{alta['persona_id']}/enlace-directo"
        assert "nora@prueba.pe" in (await admin.post(directo)).json()["enlace"]
        assert (await jefa.post(directo)).status_code == 403
        propio = (await admin.get("/v1/yo")).json()["id"]
        assert (await admin.post(f"/v1/personal/{propio}/enlace-directo")).status_code == 422
        # Repetir el alta no crea a otra persona.
        assert (await admin.post("/v1/personal", json=NUEVA)).json()["persona_id"] == alta["persona_id"]
        assert not (await usuarios.document("staff_40").get()).exists
        perfil = (await usuarios.document("uid-nora").get()).to_dict()
        assert (perfil["rol"], perfil["staffId"], perfil["cargo"]) == ("personal", 40, "Especialista ETP")
        assert (await nora.get("/v1/yo")).json()["rol"] == "personal"

        equipo = {i["correo"]: i for i in (await admin.get("/v1/personal")).json()}
        assert equipo["nora@prueba.pe"]["persona_id"] == alta["persona_id"]
        assert equipo["nora@prueba.pe"]["tiene_cuenta"]
        assert "director@prueba.pe" not in equipo
        assert (await jefa.get("/v1/personal")).status_code == 403

        otra = (await admin.post("/v1/personal", json=NUEVA | {"correo": "olga@prueba.pe"})).json()
        assert otra["especialista_id"] == 41

        baja = f"/v1/personal/{alta['persona_id']}"
        assert (await jefa.delete(baja)).status_code == 403
        yo = (await admin.get("/v1/yo")).json()["id"]
        assert (await admin.delete(f"/v1/personal/{yo}")).status_code == 422
        assert (await admin.delete(f"/v1/personal/{uuid4()}")).status_code == 404
        assert (await admin.delete(baja)).status_code == 204
        assert (await nora.get("/v1/yo")).status_code == 403
        assert (await usuarios.document("uid-nora").get()).to_dict()["rol"] == "publico"
        assert not cuentas.cuentas["nora@prueba.pe"].activa
        assert (await admin.post(f"{baja}/enlace")).status_code == 409
        assert (await admin.post(directo)).status_code == 409
    async with entorno.como() as conexion:
        cursor = await conexion.execute(
            "SELECT etapa, count(*) AS n FROM auditoria WHERE operacion = 'dar_de_alta' GROUP BY etapa"
        )
        assert {f["etapa"]: f["n"] for f in await cursor.fetchall()} == {"iniciada": 5, "completada": 3, "rechazada": 2}
        await conexion.execute("UPDATE personas SET activo = false WHERE correo = 'olga@prueba.pe'")


async def test_solo_lectura(entorno: Entorno) -> None:
    async with abrir_api(entorno, solo_lectura=True) as api, api("admin") as admin:
        assert (await admin.post("/v1/personal", json=NUEVA)).status_code == 403


async def test_las_conversaciones_sin_uso_se_borran(entorno: Entorno, tarea: Conexion) -> None:
    async with entorno.como() as conexion:
        await conexion.execute(
            "INSERT INTO conversaciones (persona_id, titulo, actualizada_en) "
            "SELECT id, 'vieja', now() - interval '1 year' FROM personas LIMIT 1"
        )
    assert await borrar_conversaciones_antiguas(tarea) == 1


async def test_la_base_no_deja_que_la_web_otorgue_administracion(entorno: Entorno) -> None:
    async with entorno.como("api") as conexion:
        await conexion.set_autocommit(True)
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            await conexion.execute("INSERT INTO personas (correo, nombre, rol) VALUES ('x@prueba.pe', 'X', 'admin')")
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            await conexion.execute("UPDATE personas SET rol = 'admin' WHERE correo = 'beto@prueba.pe'")
        cursor = await conexion.execute("UPDATE personas SET activo = false WHERE rol = 'admin'")
        assert cursor.rowcount == 0
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            await conexion.execute("DELETE FROM auditoria")
