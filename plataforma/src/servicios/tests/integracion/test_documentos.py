"""Desde que se deja un archivo hasta que una persona lo encuentra con su cita."""

from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest

from agebatp.datos.postgres import Conexion, abrir_piscina
from agebatp.documentos.busqueda import FiltroDocumentos, ServicioDocumentos
from agebatp.documentos.evaluacion import evaluar, leer_casos
from agebatp.documentos.ingesta import Ingesta, Resultado, reindexar, retirar
from tests.archivos import NORMA, pdf, word
from tests.integracion.conftest import Conectar, Entorno, error_de, llamar
from tests.integracion.modelos import DepositoEnMemoria, LectorDePrueba, OrdenadorDePalabras, VectoresDePalabras

RESERVADO = ["Evaluación reservada del personal", "El comité propone rotar las computadoras y revisar los cargos."]


@pytest.fixture(scope="module")
async def deposito() -> DepositoEnMemoria:
    return DepositoEnMemoria(
        {
            "entrada/": b"",
            "entrada/todos/norma/Directiva_5-2026.pdf": pdf(NORMA),
            "entrada/equipo/guia/Guía de visita.docx": word(),
            "entrada/jefatura/acta/Acta del comité.pdf": pdf([RESERVADO]),
            "entrada/equipo/oficio/Oficio escaneado.pdf": pdf([None]),
            "entrada/sin-carpeta.pdf": pdf(NORMA),
            "entrada/externo/norma/otra.pdf": pdf(NORMA),
            "entrada/equipo/otro/dañado.pdf": b"no es un pdf",
        }
    )


async def procesar(conexion: Conexion, entorno: Entorno, deposito: DepositoEnMemoria, **opciones: Any) -> Resultado:
    vectores = opciones.get("vectores", VectoresDePalabras())
    lector = LectorDePrueba(["Se solicita la reposición de carpetas para el turno noche"])
    return await Ingesta(conexion, vectores, deposito, lector).ejecutar(entorno.firestore)


@pytest.fixture(scope="module", autouse=True)
async def cargados(entorno: Entorno, deposito: DepositoEnMemoria) -> AsyncIterator[Resultado]:
    async with entorno.como("conocimiento") as conexion:
        await conexion.set_autocommit(True)
        yield await procesar(conexion, entorno, deposito)


def test_carga(cargados: Resultado, deposito: DepositoEnMemoria) -> None:
    assert (cargados.recibidos, cargados.rechazados) == (5, 2)
    assert (cargados.listos, cargados.con_error) == (4 + cargados.informes, 1)
    assert cargados.informes == 1  # el finalizado con contenido; el borrador y el que solo tiene asunto, no
    assert "rechazados/externo/norma/otra.pdf" in deposito.archivos
    assert not [r for r in deposito.archivos if r.startswith("entrada/") and r != "entrada/"]


async def test_repetir_no_duplica(entorno: Entorno, deposito: DepositoEnMemoria) -> None:
    async with entorno.como("conocimiento") as conexion:
        await conexion.set_autocommit(True)
        cursor = await conexion.execute("SELECT count(*) AS n FROM fragmentos")
        antes = await cursor.fetchone()
        assert await procesar(conexion, entorno, deposito) == Resultado()
        cursor = await conexion.execute("SELECT count(*) AS n FROM fragmentos")
        assert await cursor.fetchone() == antes


async def test_encuentra_por_significado_por_palabras_y_por_codigo(conectar: Conectar) -> None:
    async with conectar("ana") as cliente:

        async def primero(consulta: str, **argumentos: Any) -> dict[str, Any]:
            r = await llamar(cliente, "buscar_documentos", consulta=consulta, **argumentos)
            assert r["fragmentos"], r
            return r["fragmentos"][0]  # type: ignore[no-any-return]

        plazo = await primero("¿Cuántos días hábiles hay para entregar el informe de la visita?")
        assert "diez días hábiles" in plazo["texto"]
        assert plazo["cita"] == (
            "Directiva 5-2026, TÍTULO I. DISPOSICIONES GENERALES > Artículo 2. Plazo para el informe, p. 2"
        ) or plazo["cita"].endswith("Artículo 2. Plazo para el informe, p. 2")
        # «ordenadores» no está escrito en ningún documento: solo se encuentra por significado.
        assert "computadoras" in (await primero("ordenadores operativos"))["texto"]
        assert "145-2026-UGEL03" in (await primero("145-2026-UGEL03"))["texto"]
        assert "carpetas" in (await primero("reposición de carpetas", tipo="oficio"))["texto"]
        citado = await primero("observaciones de la docente", expediente="mpt2026-ext-55")
        assert citado["titulo"] == "Directiva 5-2026" and "12345678" not in citado["texto"]
        informe = await primero("módulos de autoaprendizaje")
        assert informe["tipo"] == "informe" and "87654321" not in informe["texto"]


async def test_cada_persona_busca_solo_en_lo_que_puede_leer(conectar: Conectar) -> None:
    consulta = "¿Qué propone el comité sobre las computadoras?"
    async with conectar("jefa") as jefa, conectar("ana") as ana, conectar("director") as director:
        reservado = (await llamar(jefa, "buscar_documentos", consulta=consulta))["fragmentos"][0]
        assert reservado["titulo"] == "Acta del comité"
        for cliente, visibles in ((ana, {"norma", "guia", "oficio", "informe"}), (director, {"norma"})):
            r = await llamar(cliente, "buscar_documentos", consulta=consulta, limite=15)
            assert {f["tipo"] for f in r["fragmentos"]} <= visibles
            dentro = await llamar(
                cliente, "buscar_documentos", consulta=consulta, documento_id=reservado["documento_id"]
            )
            assert dentro["fragmentos"] == []
            assert "no permite leerlo" in await error_de(
                cliente, "leer_documento", documento_id=reservado["documento_id"]
            )
        assert "no permite leerlo" in await error_de(jefa, "leer_documento", documento_id=str(uuid4()))


async def test_sin_evidencia_lo_dice(conectar: Conectar) -> None:
    async with conectar("ana") as cliente:
        r = await llamar(cliente, "buscar_documentos", consulta="receta tradicional ceviche norteño")
    assert r["fragmentos"] == [] and "No hay evidencia" in r["avisos"][0]


async def test_leer_por_partes(conectar: Conectar) -> None:
    async with conectar("ana") as cliente:
        encontrado = (await llamar(cliente, "buscar_documentos", consulta="acompañamiento pedagógico"))["fragmentos"][0]
        vistas: list[int] = []
        desde = 1
        while desde:
            r = await llamar(cliente, "leer_documento", documento_id=encontrado["documento_id"], desde=desde, limite=2)
            vistas += [p["orden"] for p in r["partes"]]
            desde = r["siguiente"]
        assert vistas == list(range(1, r["total_de_partes"] + 1))
        assert (r["fecha"], r["expedientes"], r["paginas"]) == ("2026-05-12", ["MPT2026-EXT-55"], 3)


async def test_sigue_respondiendo_si_falla_google(entorno: Entorno) -> None:
    vectores, ordenador = VectoresDePalabras(), OrdenadorDePalabras()
    async with abrir_piscina(entorno.configuracion("mcp")) as piscina:
        servicio = ServicioDocumentos(piscina, vectores, ordenador, 0.2)
        vectores.falla = ordenador.falla = True
        r = await servicio.buscar_con_acceso(["todos"], "plazo del informe", FiltroDocumentos(), 5)
    assert "diez días hábiles" in r.fragmentos[0].texto and r.fragmentos[0].relevancia is None
    assert len(r.avisos) == 2


async def test_un_error_pasajero_se_reintenta_y_uno_definitivo_no(entorno: Entorno) -> None:
    deposito = DepositoEnMemoria({"entrada/todos/guia/reintento.pdf": pdf([["Protocolo de bioseguridad", "Lavarse."]])})
    vectores = VectoresDePalabras()
    vectores.falla = True
    async with entorno.como("conocimiento") as conexion:
        await conexion.set_autocommit(True)
        assert (await procesar(conexion, entorno, deposito, vectores=vectores)).con_error == 1
        assert (await procesar(conexion, entorno, deposito)).listos == 1
        cursor = await conexion.execute(
            "SELECT nombre, estado, intentos, avisos FROM documentos WHERE estado = 'error'"
        )
        filas = await cursor.fetchall()
        assert [(f["nombre"], f["intentos"]) for f in filas] == [("dañado.pdf", 3)] and "dañado" in filas[0]["avisos"][
            0
        ]


async def test_reemplazar_reindexar_y_retirar(entorno: Entorno, conectar: Conectar) -> None:
    ruta = "entrada/todos/guia/Horario.pdf"
    deposito = DepositoEnMemoria({ruta: pdf([["El horario de atención termina a las cuatro de la tarde siempre."]])})
    async with entorno.como("conocimiento") as conexion, conectar("ana") as cliente:
        await conexion.set_autocommit(True)
        await procesar(conexion, entorno, deposito)
        deposito.archivos[ruta] = pdf([["El horario de atención termina a las seis de la tarde siempre."]])
        await procesar(conexion, entorno, deposito)
        r = await llamar(cliente, "buscar_documentos", consulta="horario de atención")
        textos = [f["texto"] for f in r["fragmentos"] if f["titulo"] == "Horario"]
        assert len(textos) == 1 and "seis" in textos[0]

        class OtroModelo(VectoresDePalabras):
            modelo = "prueba-2"

        assert await reindexar(conexion, "prueba-1", todos=False) == 0
        assert await reindexar(conexion, "prueba-2", todos=False) >= 5
        # En cola, los documentos se siguen encontrando.
        assert (await llamar(cliente, "buscar_documentos", consulta="horario de atención"))["fragmentos"]
        await conexion.execute("UPDATE documentos SET estado = 'listo' WHERE nombre <> 'Horario.pdf'")
        assert (await procesar(conexion, entorno, deposito, vectores=OtroModelo())).listos == 1

        cursor = await conexion.execute("SELECT id FROM documentos WHERE nombre = 'Horario.pdf'")
        fila = await cursor.fetchone()
        assert fila and await retirar(conexion, deposito, fila["id"])
        assert not await retirar(conexion, deposito, fila["id"])
        assert any(r.startswith("retirados/") for r in deposito.archivos)


async def test_un_informe_reabierto_deja_de_encontrarse(entorno: Entorno) -> None:
    documento = entorno.firestore.document("informesMonitoreo/inf-4")
    contenido = {"asunto": "Temporal", "analisis": ["Texto suficiente para que se pueda buscar el informe."]}
    async with entorno.como("conocimiento") as conexion:
        await conexion.set_autocommit(True)
        await documento.set({"informe": contenido, "estado": "finalizado"})
        assert (await procesar(conexion, entorno, DepositoEnMemoria())).informes == 1
        await documento.delete()
        assert (await procesar(conexion, entorno, DepositoEnMemoria())).informes_retirados == 1


async def test_evaluacion(entorno: Entorno, tmp_path: Path) -> None:
    casos = tmp_path / "casos.yaml"
    casos.write_text(
        "- {pregunta: plazo para entregar el informe, documento: directiva 5, contiene: diez días}\n"
        "- {pregunta: receta ceviche norteño}\n"
        "- {pregunta: astronomía, documento: No existe}\n",
        encoding="utf-8",
    )
    async with abrir_piscina(entorno.configuracion("conocimiento")) as piscina:
        servicio = ServicioDocumentos(piscina, VectoresDePalabras(), OrdenadorDePalabras(), 0.2)
        r = await evaluar(servicio, leer_casos(casos))
    assert (r.con_reordenamiento.casos, r.con_reordenamiento.entre_cinco) == (2, 0.5)
    assert (r.falsas_evidencias, r.fallidas) == (0, ["astronomía"])
