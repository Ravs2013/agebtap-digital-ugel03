"""Cada herramienta, por el protocolo y con datos con la forma de la versión 1."""

import asyncio
from datetime import timedelta
from uuid import uuid4

import psycopg
import pytest

from agebatp.expedientes.sincronizacion import sincronizar
from agebatp.reclamos.servicio import plazo_de_reclamos, registrar_nuevos
from agebatp.tiempo import hoy_lima
from tests.integracion.conftest import Conectar, Entorno, error_de, llamar


async def test_actividades(conectar: Conectar) -> None:
    async with conectar("ana") as cliente:
        resultado = await llamar(cliente, "consultar_actividades", solo_atrasadas=True)
        assert [a["id"] for a in resultado["actividades"]["elementos"]] == ["act-1"]
        assert resultado["actividades"]["elementos"][0]["asignados"] == [
            {"especialista_id": 3, "nombre": "Ana Personal"}
        ]
        assert resultado["fuente"]["actualizado_en"]
        detalle = (await llamar(cliente, "ver_detalle", tipo="actividad", id="act-1"))["detalle"]
        assert [a["hecha"] for a in detalle["acciones"]] == [True, False]
        assert detalle["evidencias"] == ["Acta firmada"]
        assert "No existe" in await error_de(cliente, "ver_detalle", tipo="actividad", id="act-1/evidencias/ev-1")


async def test_crear_editar_y_avanzar(conectar: Conectar, entorno: Entorno) -> None:
    hoy = hoy_lima()
    datos = {
        "titulo": "Taller de cierre",
        "fecha_inicio": hoy.isoformat(),
        "acciones": ["Convocar", "Ejecutar"],
        "especialistas": [3],
        "horario": "09:00 - 11:00",
    }
    async with conectar("ana") as cliente:
        assert "al menos una acción" in await error_de(cliente, "guardar_actividad", titulo="Incompleta")
        assert "consultar_equipo" in await error_de(cliente, "guardar_actividad", **datos | {"especialistas": [99]})
        creada = (await llamar(cliente, "guardar_actividad", **datos))["actividad"]
        assert "Ya existe" in await error_de(cliente, "guardar_actividad", **datos)
        avance = await llamar(cliente, "registrar_avance", actividad_id=creada["id"], acciones_hechas=[1])
        assert (avance["actividad"]["avance"], avance["actividad"]["estado"]) == (50, "en_proceso")
        assert "No existen las acciones" in await error_de(
            cliente, "registrar_avance", actividad_id=creada["id"], acciones_hechas=[7]
        )
        manana = (hoy + timedelta(days=1)).isoformat()
        editada = await llamar(
            cliente, "guardar_actividad", id=creada["id"], fecha_inicio=manana, acciones=["Ejecutar", "Convocar"]
        )
        assert editada["actividad"]["fecha_fin"] == manana
        assert [a["hecha"] for a in editada["actividad"]["acciones"]] == [False, True]
        assert {"campo": "date", "antes": hoy.isoformat(), "ahora": manana} in editada["cambios"]
        assert "anterior" in await error_de(
            cliente, "guardar_actividad", id=creada["id"], fecha_fin=(hoy - timedelta(days=9)).isoformat()
        )
    # La web lee estos nombres de campo.
    guardada = (await entorno.firestore.document(f"actividades/{creada['id']}").get()).to_dict()
    assert guardada["timeStart"] == "09:00"
    assert guardada["progress"] == guardada["progreso"] == 50
    assert guardada["created_by"] == "Ana Personal"


async def test_eliminar_pide_aprobacion_y_se_puede_deshacer(conectar: Conectar, entorno: Entorno) -> None:
    async with conectar("ana") as ana, conectar("jefa") as jefa, conectar("beto") as beto:
        # act-1 la creó otra persona: el personal no puede eliminarla y la jefatura sí.
        assert "lo que creaste" in await error_de(
            ana, "preparar_eliminacion", tipo="actividad", ids=["act-1"], motivo="Prueba"
        )
        preparada = await llamar(jefa, "preparar_eliminacion", tipo="actividad", ids=["act-1"], motivo="Duplicada")
        assert preparada["elementos"][0]["subelementos"] == 1
        assert (await entorno.firestore.document("actividades/act-1").get()).exists

        confirmacion = preparada["confirmacion_id"]
        assert "no existe" in await error_de(beto, "confirmar_eliminacion", confirmacion_id=confirmacion)
        intentos = await asyncio.gather(
            *(jefa.call_tool("confirmar_eliminacion", {"confirmacion_id": confirmacion}) for _ in range(6))
        )
        [hecha] = [i for i in intentos if not i.is_error]
        [eliminado] = hecha.structured_content["eliminados"]
        assert not (await entorno.firestore.document("actividades/act-1").get()).exists
        assert not (await entorno.firestore.document("actividades/act-1/evidencias/ev-1").get()).exists

        assert (await llamar(ana, "consultar_papelera"))["elementos"] == []
        assert "no está en la papelera" in await error_de(
            ana, "restaurar_elemento", papelera_id=eliminado["papelera_id"]
        )
        assert len((await llamar(jefa, "consultar_papelera"))["elementos"]) == 1
        await llamar(jefa, "restaurar_elemento", papelera_id=eliminado["papelera_id"])
        assert "ya se restauró" in await error_de(jefa, "restaurar_elemento", papelera_id=eliminado["papelera_id"])
        assert (await entorno.firestore.document("actividades/act-1/evidencias/ev-1").get()).exists


async def test_una_confirmacion_vencida_no_sirve(conectar: Conectar, entorno: Entorno) -> None:
    async with conectar("jefa") as jefa:
        preparada = await llamar(jefa, "preparar_eliminacion", tipo="informe", ids=["inf-1"], motivo="Prueba")
        async with entorno.como() as conexion:
            await conexion.execute("UPDATE confirmaciones SET vence_en = now() - interval '1 second'")
        assert "venció" in await error_de(jefa, "confirmar_eliminacion", confirmacion_id=preparada["confirmacion_id"])
        assert "venció" in await error_de(jefa, "confirmar_eliminacion", confirmacion_id=str(uuid4()))
        assert (await entorno.firestore.document("informesMonitoreo/inf-1").get()).exists


async def test_crear_varias_con_vista_previa(conectar: Conectar, entorno: Entorno) -> None:
    lunes = hoy_lima() + timedelta(days=60)
    base = {"titulo": "Reunión semanal", "acciones": ["Reunirse"], "especialistas": [3], "horario": "09:00 - 10:00"}
    serie = {"actividades": [base | {"fecha_inicio": lunes.isoformat()}], "repetir_cada": "semanal"}
    async with conectar("ana") as ana, conectar("beto") as beto:
        choca = {**base, "titulo": "Taller", "horario": "09:30 - 11:00"}
        unica = await llamar(ana, "guardar_actividad", **choca, fecha_inicio=(lunes + timedelta(days=7)).isoformat())
        assert unica["cruces"] == []

        assert "hasta qué día" in await error_de(ana, "preparar_actividades", **serie)
        assert "entre 1 y 50" in await error_de(
            ana, "preparar_actividades", **serie, hasta=(lunes + timedelta(days=700)).isoformat()
        )
        assert "Actividad 1" in await error_de(
            ana,
            "preparar_actividades",
            actividades=[base | {"fecha_inicio": lunes.isoformat(), "especialistas": [99]}],
        )
        hasta = (lunes + timedelta(days=20)).isoformat()
        previa = await llamar(ana, "preparar_actividades", **serie, hasta=hasta)
        fechas = [a["fecha_inicio"] for a in previa["actividades"]]
        assert fechas == [(lunes + timedelta(days=7 * n)).isoformat() for n in range(3)]
        assert [(c["nombre"], c["fecha"]) for c in previa["cruces"]] == [("Ana Personal", fechas[1])]
        assert previa["repetidas"] == []

        async def existentes() -> int:
            pagina = await llamar(ana, "consultar_actividades", texto="Reunión semanal")
            return int(pagina["actividades"]["total"])

        assert await existentes() == 0  # preparar no crea nada
        confirmacion = previa["confirmacion_id"]
        assert "no existe" in await error_de(beto, "confirmar_cambio_masivo", confirmacion_id=confirmacion)
        assert "otra acción" in await error_de(
            ana,
            "confirmar_cambio_masivo",
            confirmacion_id=(
                await llamar(
                    ana, "preparar_eliminacion", tipo="actividad", ids=[unica["actividad"]["id"]], motivo="Prueba"
                )
            )["confirmacion_id"],
        )
        intentos = await asyncio.gather(
            *(ana.call_tool("confirmar_cambio_masivo", {"confirmacion_id": confirmacion}) for _ in range(4))
        )
        assert sum(not i.is_error for i in intentos) == 1
        assert await existentes() == 3
        assert len((await llamar(ana, "preparar_actividades", **serie, hasta=hasta))["repetidas"]) == 3

        cruces = await llamar(ana, "consultar_cruces", inicio=lunes.isoformat())
        assert [c["fecha"] for c in cruces["cruces"]["elementos"]] == [fechas[1]]


async def test_reasignar_actividades(conectar: Conectar, entorno: Entorno) -> None:
    for i, datos in enumerate(({}, {"assigned": [4, 3]}, {"estado": "completado"}, {"date": "2020-01-01"})):
        dia = (hoy_lima() + timedelta(days=200 + i)).isoformat()
        await entorno.firestore.document(f"actividades/reasignar-{i}").set(
            {"title": f"Reasignar {i}", "date": dia, "estado": "pendiente", "assigned": [77], **datos}
            | ({"assigned": [77, 3]} if datos.get("assigned") else {})
        )
    async with conectar("jefa") as jefa:
        assert "distintas" in await error_de(jefa, "preparar_reasignacion", de=3, a=3)
        assert "no tiene actividades" in await error_de(jefa, "preparar_reasignacion", de=88, a=3)
        assert "consultar_equipo" in await error_de(jefa, "preparar_reasignacion", de=3, a=77)
        futuras = await llamar(jefa, "preparar_reasignacion", de=77, a=3, desde=hoy_lima().isoformat())
        assert [a["id"] for a in futuras["actividades"]] == ["reasignar-0", "reasignar-1"]
        todas = await llamar(jefa, "preparar_reasignacion", de=77, a=3)
        assert [a["id"] for a in todas["actividades"]] == ["reasignar-3", "reasignar-0", "reasignar-1"]
        # Entre la vista previa y la aprobación alguien completó una.
        await entorno.firestore.document("actividades/reasignar-0").update({"estado": "completado"})
        hecho = await llamar(jefa, "confirmar_cambio_masivo", confirmacion_id=todas["confirmacion_id"])
        assert hecho["reasignacion"]["reasignadas"] == ["reasignar-1", "reasignar-3"]
        assert list(hecho["reasignacion"]["omitidas"]) == ["reasignar-0"]
    compartida = (await entorno.firestore.document("actividades/reasignar-1").get()).to_dict()
    assert compartida["assigned"] == [3]  # ya estaba en ella: no queda repetida


async def test_reclamos_sin_datos_de_quien_reclama(conectar: Conectar, entorno: Entorno) -> None:
    async with entorno.como("avisos") as conexion:
        await registrar_nuevos(conexion, entorno.firestore, plazo_de_reclamos())
    async with conectar("jefa") as jefa, conectar("ana") as ana, conectar("director") as director:
        todos = await llamar(jefa, "consultar_reclamos")
        assert {r["codigo"] for r in todos["reclamos"]["elementos"]} == {"LR-1", "LR-2"}
        assert (todos["vencidos"], todos["sin_responsable"]) == (1, 2)
        assert "Persona Que Reclama" not in str(todos) and "678" not in str(todos)
        assert (await llamar(ana, "consultar_reclamos"))["reclamos"]["total"] == 0
        assert "no permite" in await error_de(director, "consultar_reclamos")
    # Aunque el servidor tuviera un error, la base no le muestra a qué documento corresponde.
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        async with entorno.como("mcp") as conexion:
            await conexion.execute("SELECT documento_id FROM atenciones_reclamo")


async def test_concursos_solo_dan_resultados_del_acta_cerrada(conectar: Conectar, entorno: Entorno) -> None:
    grupo = {"categoria": "B", "areaId": "ciencia"}
    alumno = {"estudiantes": [{"nombre": "Menor De Edad", "dni": "87654321"}]}
    resultados = [
        {"puesto": 2, "institucion": "IE Dos", "nombreProyecto": "Riego"},
        {"puesto": 1, "institucion": "IE Uno", "nombreProyecto": "Filtro", "puntajeTotal": 90},
    ]
    documentos: dict[str, dict[str, object]] = {
        "eurekaParticipantes/p1": {**grupo, **alumno},
        "eurekaParticipantes/p2": {**grupo, **alumno},
        "eurekaEvaluaciones/p1__J1": {"participanteId": "p1", "estado": "registrada"},
        "eurekaEvaluaciones/p1__J2": {"participanteId": "p1", "estado": "borrador"},
        "eurekaEvaluaciones/retirado__J1": {"participanteId": "retirado", "estado": "registrada"},
        "eurekaConsolidados/c": {**grupo, "estado": "cerrado"},
        "eurekaActas/c": {**grupo, "estado": "borrador", "resultados": resultados},
        "copaeParticipantes/ceba-1": {"nombre": "CEBA Uno"},
        "copaeEvaluaciones/ceba-1__J1": {"cebaId": "ceba-1", "puntajes": {f"criterio_{n}": 3 for n in range(1, 6)}},
        "copaeEvaluaciones/ceba-1__J2": {"cebaId": "ceba-1", "puntajes": {"criterio_1": 3}},
    }
    for ruta, datos in documentos.items():
        await entorno.firestore.document(ruta).set(datos)
    async with conectar("ana") as ana, conectar("director") as director:
        [antes] = (await llamar(ana, "consultar_concursos", concurso="eureka"))["grupos"]
        assert (antes["participantes"], antes["fichas_terminadas"], antes["fichas_esperadas"]) == (2, 1, 6)
        assert (antes["consolidado"], antes["acta"], antes["resultados"]) == ("cerrado", "borrador", [])
        await entorno.firestore.document("eurekaActas/c").update({"estado": "cerrada"})
        despues = await llamar(ana, "consultar_concursos", concurso="eureka")
        assert [r["institucion"] for r in despues["grupos"][0]["resultados"]] == ["IE Uno", "IE Dos"]
        assert "Menor" not in str(despues) and "90" not in str(despues["grupos"])
        [copae] = (await llamar(ana, "consultar_concursos", concurso="copae"))["grupos"]
        assert (copae["fichas_terminadas"], copae["fichas_esperadas"], copae["acta"]) == (1, 2, None)
        assert (await llamar(ana, "consultar_concursos", concurso="juegos_florales"))["grupos"] == []
        assert "no permite" in await error_de(director, "consultar_concursos", concurso="eureka")


async def test_expedientes(conectar: Conectar, entorno: Entorno) -> None:
    async with conectar("ana") as cliente:
        resultado = await llamar(cliente, "consultar_expedientes")
        assert resultado["por_situacion"] == {"en_tramite": 1, "archivado": 1}
        assert resultado["ultima_semana_cargada"] == "2026-W02"
        por_asunto = await llamar(cliente, "consultar_expedientes", texto="solicita VISITA")
        [expediente] = por_asunto["expedientes"]["elementos"]
        assert expediente["asunto"] == "Solicita visita, DNI *****678"
        assert (await llamar(cliente, "consultar_expedientes", texto="100%"))["expedientes"]["total"] == 0

        seguido = await llamar(
            cliente,
            "dar_seguimiento_expediente",
            numero="mpt2026-ext-1",
            estado="en_atencion",
            responsable_id=4,
            nota="Llamar al CEBA",
        )
        assert seguido["expediente"]["responsable"] == "Beto Personal"
        assert len(seguido["expediente"]["movimientos"]) == len(seguido["expediente"]["documentos"]) == 1
        de_beto = await llamar(cliente, "consultar_expedientes", especialista_id=4)
        assert de_beto["expedientes"]["total"] == 2
        assert "consultar_equipo" in await error_de(
            cliente, "dar_seguimiento_expediente", numero="MPT2026-EXT-1", responsable_id=99
        )
        assert "No existe" in await error_de(cliente, "dar_seguimiento_expediente", numero="X", nota="n")

    # Una nueva carga de la misma semana conserva el seguimiento del área.
    referencia = entorno.firestore.document("esinadSemanas/2026-W02")
    datos = (await referencia.get()).to_dict()
    await referencia.set(datos | {"movimientos": datos["movimientos"][:1]})
    async with entorno.como("sincronizador") as conexion:
        await conexion.set_autocommit(True)
        cambio = await sincronizar(entorno.firestore, conexion)
        repetida = await sincronizar(entorno.firestore, conexion)
    assert (cambio.actualizadas, repetida.actualizadas, repetida.revisadas) == (1, 0, 1)
    async with conectar("ana") as cliente:
        assert (await llamar(cliente, "consultar_expedientes"))["expedientes"]["total"] == 1
        detalle = (await llamar(cliente, "ver_detalle", tipo="expediente", id="MPT2026-EXT-1"))["detalle"]
        assert detalle["nota"] == "Llamar al CEBA"


async def test_produccion(conectar: Conectar) -> None:
    async with conectar("ana") as cliente:
        r = await llamar(cliente, "consultar_produccion", semana_inicio="2026-W02", semana_fin="2026-W04")
        assert r["total"]["procesados"] == 22
        assert r["total_documentos"] == 6
        assert r["semanas_sin_registro"] == ["2026-W03"]
        assert [(p["especialista_id"], p["conteo"]["procesados"]) for p in r["por_persona"]] == [(3, 17), (4, 5)]
        una = await llamar(cliente, "consultar_produccion", semana_inicio="2026-W02", especialista_id=4)
        assert una["total"]["procesados"] == 5
        assert "en orden" in await error_de(
            cliente, "consultar_produccion", semana_inicio="2026-W04", semana_fin="2026-W02"
        )


async def test_instituciones(conectar: Conectar, entorno: Entorno) -> None:
    async with conectar("director") as director, conectar("ana") as ana:
        detalle = await llamar(
            director, "actualizar_institucion", tipo="CEBA", id="ceba-1", cambios={"docentes_contratados": 6}
        )
        assert detalle["institucion"]["docentes"] == 12
        assert "tu institución" in await error_de(
            director, "actualizar_institucion", tipo="CEBA", id="ceba-2", cambios={"alumnos": 1}
        )
        assert "12345678" not in str(await llamar(ana, "ver_detalle", tipo="CEBA", id="ceba-1"))
        en_brena = await llamar(ana, "consultar_instituciones", distrito="brena")
        assert en_brena["por_tipo"] == {"CEBA": 1, "CETPRO": 1}
        assert en_brena["sin_dato_de_alumnos"] == 1
    guardada = (await entorno.firestore.document("directorioCeba/ceba-1").get()).to_dict()
    assert guardada["totalDocentes"] == 12


async def test_monitoreo_e_informes(conectar: Conectar) -> None:
    async with conectar("ana") as cliente:
        fichas = await llamar(cliente, "consultar_monitoreos", sujeto="docente")
        assert (fichas["promedio_general"], fichas["calificadas"], fichas["sin_calificar"]) == (3.5, 1, 1)
        assert fichas["por_nivel"] == {"IV": 1}
        ficha = str(await llamar(cliente, "ver_detalle", tipo="ficha", id="ficha-1"))
        assert "*****678" in ficha
        assert "12345678" not in ficha
        assert "base64" not in ficha
        informes = await llamar(cliente, "consultar_informes", texto="visita", inicio="2026-05-01", fin="2026-05-31")
        assert informes["por_estado"] == {"finalizado": 1}
        assert (await llamar(cliente, "ver_detalle", tipo="informe", id="inf-1"))["tipo"] == "informe"


async def test_equipo_y_busqueda(conectar: Conectar) -> None:
    async with conectar("ana") as cliente:
        equipo = await llamar(cliente, "consultar_equipo")
        ana = next(p for p in equipo["personas"] if p["especialista_id"] == 3)
        assert ana["actividades_atrasadas"] >= 1
        assert "Diego Director" not in {p["nombre"] for p in equipo["personas"]}
        encontrado = await llamar(cliente, "buscar", texto="visita")
        totales = {g["tipo"]: g["total"] for g in encontrado["grupos"]}
        assert totales == {"actividad": 1, "expediente": 1, "institucion": 0, "informe": 1}


async def test_auditoria(conectar: Conectar, entorno: Entorno) -> None:
    async with conectar("ana") as ana, conectar("admin") as admin:
        await llamar(ana, "registrar_avance", actividad_id="act-1", acciones_hechas=[2])
        eventos = await llamar(admin, "consultar_auditoria", correo="ana@prueba.pe", operacion="registrar_avance")
        evento = eventos["elementos"][0]
        assert (evento["persona"], evento["recurso"]) == ("Ana Personal", "actividad/act-1")
        assert evento["detalle"]["cambios"]["estado"] == ["en_proceso", "completado"]
    async with entorno.como() as conexion:
        cursor = await conexion.execute(
            "SELECT etapa FROM auditoria WHERE operacion_id = %s ORDER BY id", (evento["operacion_id"],)
        )
        assert [f["etapa"] for f in await cursor.fetchall()] == ["iniciada", "completada"]


async def test_un_fallo_interno_no_filtra_detalles(conectar: Conectar, entorno: Entorno) -> None:
    async with entorno.como() as conexion:
        await conexion.execute("ALTER VIEW expedientes_actuales RENAME TO oculta")
    try:
        async with conectar("ana") as cliente:
            mensaje = await error_de(cliente, "consultar_expedientes")
    finally:
        async with entorno.como() as conexion:
            await conexion.execute("ALTER VIEW oculta RENAME TO expedientes_actuales")
    assert "expedientes_actuales" not in mensaje
    assert "SELECT" not in mensaje


async def test_muchas_personas_a_la_vez(conectar: Conectar) -> None:
    """Cuarenta sesiones mezcladas entre dos instancias: ninguna recibe la identidad de otra."""
    esperados = {"admin": "admin", "jefa": "jefatura", "ana": "personal", "director": "director"}

    async def usar(quien: str) -> None:
        async with conectar(quien) as cliente:
            for _ in range(3):
                acceso = await llamar(cliente, "consultar_mi_acceso")
                assert (acceso["correo"], acceso["rol"]) == (f"{quien}@prueba.pe", esperados[quien])
                await llamar(cliente, "consultar_instituciones")

    await asyncio.gather(*(usar(quien) for quien in [*esperados] * 10))


async def test_cambios_simultaneos_no_se_pierden(conectar: Conectar, entorno: Entorno) -> None:
    acciones = [f"Paso {n}" for n in range(1, 7)]
    async with conectar("ana") as ana, conectar("beto") as beto:
        creada = await llamar(
            ana, "guardar_actividad", titulo="Trabajo en paralelo", fecha_inicio="2026-08-01", acciones=acciones
        )
        identificador = creada["actividad"]["id"]
        await asyncio.gather(
            *(
                llamar(cliente, "registrar_avance", actividad_id=identificador, acciones_hechas=[n])
                for n, cliente in zip(range(1, 7), [ana, beto] * 3, strict=True)
            )
        )
        final = (await llamar(ana, "ver_detalle", tipo="actividad", id=identificador))["detalle"]
    assert (final["avance"], final["estado"]) == (100, "completado")


async def test_clientes_con_el_protocolo_anterior(conectar: Conectar) -> None:
    async with conectar("ana", mode="legacy") as cliente:
        assert (await llamar(cliente, "consultar_mi_acceso"))["nombre"] == "Ana Personal"
