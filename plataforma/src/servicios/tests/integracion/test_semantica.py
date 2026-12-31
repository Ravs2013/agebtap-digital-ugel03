"""Una definición por concepto: la misma cifra para todas las personas, con su regla, su fuente y su aprobación."""

import json
from types import SimpleNamespace
from typing import Any

import psycopg
import pytest
import yaml

from agebatp.errores import NoEncontrado
from agebatp.semantica.calculo import Lecturas
from agebatp.semantica.catalogo import Catalogo, ContratoAlterado, publicar
from agebatp.semantica.contrato import Contrato, leer_contratos
from agebatp.semantica.fuentes import FUENTES
from agebatp.semantica.propuesta import a_yaml, proponer
from agebatp.semantica.seguimiento import medir, verificar
from agebatp.semantica.servicio import nombres_del_equipo
from tests.integracion.conftest import Conectar, Entorno, error_de, llamar


async def test_plazo_en_dias_habiles(entorno: Entorno) -> None:
    casos = [
        # inicio, días, vencimiento esperado
        ("2026-01-05", 30, "2026-02-16"),  # sin feriados de por medio
        ("2026-03-30", 5, "2026-04-08"),  # salta Jueves y Viernes Santo
        ("2026-07-24", 1, "2026-07-30"),  # salta el 27, 28 y 29 de julio
        ("2026-05-09", 1, "2026-05-11"),  # un ingreso en sábado empieza a contar el lunes
        ("2026-12-24", 3, "2026-12-30"),
    ]
    async with entorno.como("mcp") as conexion:
        for inicio, dias, esperado in casos:
            cursor = await conexion.execute(
                "SELECT sumar_dias_habiles(%s::date, %s)::text AS fin, "
                "(SELECT count(*) FROM generate_series(%s::date + 1, %s::date, '1 day') d WHERE es_dia_habil(d::date)) "
                "AS habiles",
                (inicio, dias, inicio, esperado),
            )
            assert await cursor.fetchone() == {"fin": esperado, "habiles": dias}


async def test_expediente_vencido_explica_su_cifra(conectar: Conectar) -> None:
    async with conectar("ana") as cliente:
        r = await llamar(cliente, "consultar_indicador", concepto="expediente_vencido", desglosar_por="especialista")
    # El expediente 1 ingresó el 2 de enero y sigue abierto. El 2 se envió al archivo, así que no se evalúa.
    assert (r["valor"], r["evaluados"]) == (1, 1)
    assert [e["id"] for e in r["ejemplos"]] == ["MPT2026-EXT-1"]
    assert r["desglose"][0]["grupo"] in {"Ana Personal", "Beto Personal"}  # según quién sea responsable ese día
    assert r["oficial"] is False and "sin aprobar" in r["avisos"][0]
    assert r["fuentes"][0]["ultima_semana"] == "2026-W02" and r["fuentes"][0]["ultima_copia"]
    assert "12345678" not in str(r)


async def test_la_misma_cifra_en_todas_las_herramientas(conectar: Conectar) -> None:
    async with conectar("ana") as ana, conectar("jefa") as jefa:
        for argumentos in ({}, {"desglosar_por": "tipo"}):
            una = await llamar(ana, "consultar_indicador", concepto="actividad_atrasada", **argumentos)
            otra = await llamar(jefa, "consultar_indicador", concepto="actividad_atrasada", **argumentos)
            assert (una["valor"], una["evaluados"], una["desglose"]) == (
                otra["valor"],
                otra["evaluados"],
                otra["desglose"],
            )
        agenda = await llamar(ana, "consultar_actividades", solo_atrasadas=True)
        assert una["valor"] == agenda["actividades"]["total"]
        fichas = await llamar(ana, "consultar_monitoreos", sujeto="docente")
        promedio = await llamar(ana, "consultar_indicador", concepto="desempeno_docente")
        assert promedio["valor"] == fichas["promedio_general"]
        assert promedio["sin_dato"] == fichas["sin_calificar"]
        directorio = await llamar(ana, "consultar_instituciones")
        matricula = await llamar(ana, "consultar_indicador", concepto="estudiante_matriculado")
        assert matricula["valor"] == directorio["alumnos"]


async def test_filtros_y_periodos(conectar: Conectar) -> None:
    async with conectar("ana") as cliente:

        async def pedir(concepto: str, **argumentos: Any) -> dict[str, Any]:
            return await llamar(cliente, "consultar_indicador", concepto=concepto, **argumentos)  # type: ignore[no-any-return]

        # Sin tildes ni mayúsculas también encuentra el valor guardado.
        assert (await pedir("estudiante_matriculado", filtros={"distrito": "brena"}))["valor"] == 120
        propias = await pedir("actividad_completada", filtros={"especialista": "Beto"})
        assert propias["filtros"] == {"especialista": "Beto"} and propias["evaluados"] >= 1
        # Un valor que no existe no puede responder cero.
        error = await error_de(
            cliente, "consultar_indicador", concepto="estudiante_matriculado", filtros={"distrito": "Miraflores"}
        )
        assert "no existe" in error and "Lince" in error
        assert "no se puede separar" in await error_de(
            cliente, "consultar_indicador", concepto="estudiante_matriculado", desglosar_por="color"
        )
        assert "situación actual" in await error_de(
            cliente, "consultar_indicador", concepto="estudiante_matriculado", inicio="2026-01-01"
        )
        assert "No hay un concepto" in await error_de(cliente, "consultar_indicador", concepto="inventado")
        semana = await pedir("movimiento_procesado", inicio="2026-01-05", fin="2026-01-11")
        por_nombre = await pedir("movimiento_procesado", filtros={"semana": "2026-W02"})
        assert semana["valor"] == por_nombre["valor"] >= 1
        assert (await pedir("movimiento_procesado", inicio="2026-01-12", fin="2026-01-18"))["evaluados"] == 0
        vacio = await pedir("desempeno_docente", inicio="2020-01-01", fin="2020-12-31")
        assert vacio["valor"] is None and "No es lo mismo que cero" in " ".join(vacio["avisos"])
        cobertura = await pedir("cobertura_de_monitoreo", inicio="2026-05-01", fin="2026-05-31")
        assert (cobertura["evaluados"], cobertura["cumplen"], cobertura["valor"]) == (3, 1, 33.3)
        assert (await pedir("cobertura_de_monitoreo", inicio="2026-08-01", fin="2026-08-31"))["cumplen"] == 0


async def test_un_filtro_no_puede_cambiar_la_consulta(conectar: Conectar) -> None:
    async with conectar("ana") as cliente:
        for intento in ("' OR '1'='1", "Breña'; DROP TABLE conceptos; --", "%(inicio)s"):
            assert "no existe" in await error_de(
                cliente, "consultar_indicador", concepto="estudiante_matriculado", filtros={"distrito": intento}
            )


async def test_definiciones_y_permisos(conectar: Conectar) -> None:
    async with conectar("ana") as ana, conectar("jefa") as jefa, conectar("director") as director:
        todos = (await llamar(ana, "consultar_conceptos"))["conceptos"]
        assert len(todos) == len(leer_contratos())
        encontrados = (await llamar(ana, "consultar_conceptos", texto="trámite vencido"))["conceptos"]
        assert encontrados[0]["id"] == "expediente_vencido"
        nada = await llamar(ana, "consultar_conceptos", texto="presupuesto")
        assert nada["conceptos"] == [] and "no inventes" in nada["indicacion"]
        detalle = (await llamar(ana, "consultar_conceptos", concepto="expediente_vencido"))["detalle"]
        assert detalle["depende_de"] == ["expediente_atendido"]
        assert {"fecha_ingreso", "seguimiento"} <= {c["campo"] for c in detalle["campos"]}
        assert detalle["aprobacion"]["estado"] == "propuesto"
        # Los reclamos solo los leen la administración y la jefatura, y sin datos de quien reclama.
        assert "no permite" in await error_de(ana, "consultar_indicador", concepto="reclamo_vencido")
        reclamos = await llamar(jefa, "consultar_indicador", concepto="reclamo_vencido")
        assert (reclamos["valor"], reclamos["evaluados"]) == (1, 2)
        assert "Persona Que Reclama" not in str(reclamos)
        assert "no permite" in await error_de(director, "consultar_indicador", concepto="actividad_atrasada")


async def test_calidad_de_los_datos(conectar: Conectar) -> None:
    async with conectar("ana") as cliente:
        calidad = (await llamar(cliente, "consultar_calidad"))["conceptos"]
        assert "reclamo_vencido" not in {c["concepto"] for c in calidad}
        matricula = (await llamar(cliente, "consultar_calidad", concepto="estudiante_matriculado"))["conceptos"][0]
        assert matricula["validaciones"][0]["ejemplos"] == ["cetpro-1"]


async def test_verificacion_y_medicion(entorno: Entorno, conectar: Conectar) -> None:
    async with conectar("ana") as cliente:
        await llamar(cliente, "consultar_indicador", concepto="actividad_atrasada")
        await llamar(cliente, "consultar_conceptos", texto="presupuesto")
    async with entorno.como("conocimiento") as conexion:
        assert await verificar(conexion, entorno.firestore) == []
        medicion = await medir(conexion)
    assert medicion.conceptos == len(leer_contratos())
    assert medicion.no_calculables == [] and medicion.ultima_verificacion
    assert "estudiante_matriculado" in medicion.con_datos_por_corregir
    assert medicion.uso[0].consultas_de_indicadores >= 1 and medicion.uso[0].conceptos_no_encontrados >= 1


async def test_publicar_protege_lo_decidido(entorno: Entorno) -> None:
    contratos = leer_contratos()
    original = contratos["sede_periferica"]
    async with entorno.como() as conexion, conexion.transaction(force_rollback=True):
        # Mientras nadie decide, se puede corregir.
        corregido = original.model_copy(update={"definicion": "Otra redacción"})
        assert await publicar(conexion, contratos | {original.id: corregido}) == ["sede_periferica v1"]
        await conexion.execute(
            "UPDATE conceptos SET estado = 'aprobado', decidido_en = now(), "
            "decidido_por = (SELECT id FROM personas WHERE rol = 'jefatura') WHERE concepto = 'sede_periferica'"
        )
        with pytest.raises(ContratoAlterado, match="ya está aprobado"):
            await publicar(conexion, contratos)
        # Un cambio posterior entra como versión nueva y la aprobada sigue vigente.
        nueva = original.model_copy(update={"version": 2})
        assert await publicar(conexion, contratos | {original.id: nueva}) == ["sede_periferica v2"]
        with pytest.raises(ContratoAlterado, match="Sube el número"):
            await publicar(conexion, contratos | {original.id: corregido})
        # Un campo que ya no existe impide publicar, y con eso el despliegue.
        roto = nueva.model_copy(update={"regla": "columna_retirada IS NOT NULL"})
        with pytest.raises(psycopg.errors.UndefinedColumn):
            await publicar(conexion, contratos | {original.id: roto})


async def test_aprobar_en_dos_pasos(conectar: Conectar, entorno: Entorno) -> None:
    async with conectar("jefa") as jefa, conectar("admin") as admin, conectar("ana") as ana:
        assert "no permite" in await error_de(ana, "revisar_concepto", concepto="actividad_completada")
        revision = await llamar(jefa, "revisar_concepto", concepto="actividad_completada", decision="aprobado")
        assert not revision["decidido"] and revision["cifra_de_hoy"]["evaluados"] >= 2
        assert revision["concepto"]["lo_usan"] == ["cumplimiento_de_actividades"]
        pendiente = await llamar(jefa, "consultar_indicador", concepto="actividad_completada")
        assert pendiente["oficial"] is False

        otra = await llamar(jefa, "revisar_concepto", concepto="actividad_completada", decision="aprobado")
        hecho = await llamar(
            jefa, "revisar_concepto", concepto="actividad_completada", confirmacion_id=revision["confirmacion_id"]
        )
        assert hecho["decidido"] and hecho["concepto"]["aprobacion"]["por"] == "Julia Jefa"
        assert (await llamar(admin, "consultar_indicador", concepto="actividad_completada"))["oficial"] is True
        # No se decide dos veces, ni con una confirmación distinta.
        assert "ya se decidió" in await error_de(
            jefa, "revisar_concepto", concepto="actividad_completada", confirmacion_id=otra["confirmacion_id"]
        )
        # Un concepto no es oficial hasta que lo sean todos aquellos de los que depende.
        # La administración decide igual que la jefatura, y queda registrado quién lo hizo.
        for concepto, quien, nombre in (
            ("expediente_vencido", jefa, "Julia Jefa"),
            ("expediente_atendido", admin, "Alicia Admin"),
        ):
            paso = await llamar(quien, "revisar_concepto", concepto=concepto, decision="aprobado")
            hecho = await llamar(quien, "revisar_concepto", concepto=concepto, confirmacion_id=paso["confirmacion_id"])
            assert hecho["concepto"]["aprobacion"]["por"] == nombre
            r = await llamar(jefa, "consultar_indicador", concepto="expediente_vencido")
            assert r["oficial"] is (concepto == "expediente_atendido")

        assert "comentario" in await error_de(
            jefa, "revisar_concepto", concepto="documento_emitido", decision="rechazado"
        )
        paso = await llamar(
            jefa, "revisar_concepto", concepto="documento_emitido", decision="rechazado", comentario="Contar una vez"
        )
        await llamar(jefa, "revisar_concepto", concepto="documento_emitido", confirmacion_id=paso["confirmacion_id"])
        assert "rechazada" in await error_de(jefa, "consultar_indicador", concepto="documento_emitido")
    async with entorno.como() as conexion, conexion.transaction(force_rollback=True):
        # Lo rechazado, y lo que depende de ello, no bloquea la publicación de lo demás.
        await conexion.execute("UPDATE conceptos SET estado = 'rechazado' WHERE concepto = 'expediente_atendido'")
        assert await publicar(conexion, leer_contratos()) == []
        catalogo = await Catalogo.leer(conexion)
        assert "expediente_vencido" not in {v.contrato.id for v in catalogo.calculables}
        with pytest.raises(NoEncontrado, match="depende de una definición rechazada"):
            catalogo.obtener("expediente_vencido")


async def test_la_copia_vieja_se_avisa(entorno: Entorno, conectar: Conectar) -> None:
    async with entorno.como() as conexion:
        await conexion.execute("UPDATE sincronizaciones SET terminada_en = now() - interval '3 days'")
        await conexion.commit()
        async with conectar("ana") as cliente:
            r = await llamar(cliente, "consultar_indicador", concepto="movimiento_procesado")
        await conexion.execute("UPDATE sincronizaciones SET terminada_en = now()")
    assert "más de 24 horas" in " ".join(r["avisos"])


async def test_cada_fuente_corresponde_a_su_tabla(entorno: Entorno) -> None:
    async with entorno.como("mcp") as conexion:
        for nombre, fuente in FUENTES.items():
            assert {fuente.identificador, fuente.titulo} <= set(fuente.columnas), nombre
            if fuente.consulta:
                cursor = await conexion.execute(f"{fuente.consulta} LIMIT 0")
                assert {c.name for c in cursor.description or []} == set(fuente.columnas), nombre


async def test_borrador_de_una_definicion(entorno: Entorno) -> None:
    """El modelo corrige su borrador con el error de la base, y nunca recibe nombres de personas."""
    borrador = {
        "id": "actividad_de_alta_prioridad",
        "version": 7,
        "nombre": "Actividad de alta prioridad",
        "area": "Planificación",
        "definicion": "Actividad marcada con prioridad alta.",
        "unidad": "actividades",
        "fuente": "actividades",
        "calculo": "conteo",
    }
    respuestas = [
        "esto no es json",
        json.dumps(borrador | {"regla": "urgencia = 'alta'"}),
        json.dumps(borrador | {"regla": "prioridad = 'alta'"}),
    ]
    enviado: list[str] = []

    async def generate_content(*, contents: Any, **_: Any) -> Any:
        enviado.append(contents[-1].parts[0].text if len(contents) > 1 else contents[0].parts[0].text)
        return SimpleNamespace(text=respuestas[len(enviado) - 1])

    cliente: Any = SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(generate_content=generate_content)))
    async with entorno.como("conocimiento") as conexion:
        lecturas = Lecturas(entorno.firestore, await nombres_del_equipo(conexion))
        contrato = await proponer(cliente, "modelo", conexion, lecturas, leer_contratos(), "actividades urgentes")
    assert contrato.version == 1 and "urgencia" in enviado[2]
    assert '"completado"' in enviado[0]
    assert not [n for n in ("Ana Personal", "Rosa Docente", "Persona Que Reclama", "CEBA Uno") if n in enviado[0]]
    assert Contrato.model_validate(yaml.safe_load(a_yaml(contrato))) == contrato
