"""Un informe de monitoreo desde que se envían las fichas hasta que se descarga el Word."""

import io
import json
import re
from uuid import UUID, uuid4

import docx
import pytest

from agebatp.api.contexto import Dependencias
from agebatp.consulta import Modelo
from agebatp.datos.postgres import abrir_conexion, abrir_piscina
from agebatp.documentos.drive import Drive
from agebatp.errores import Conflicto
from agebatp.monitoreo.fichas import Programa
from agebatp.monitoreo.informes.archivo import Archivadas, archivar_fichas
from agebatp.monitoreo.informes.fichas import FichaLeida
from agebatp.monitoreo.informes.servicio import PreparadorInformes
from tests.archivos import imagen, pdf
from tests.drive import DriveDePrueba
from tests.integracion.conftest import Entorno, abrir_api
from tests.integracion.modelos import ColaDePrueba, DepositoEnMemoria, LectorDePrueba

FICHA = pdf([["CEBA Uno", "Docente: Rosa Paz", "Compromiso: elaborar preguntas abiertas"]])


class GeminiDePrueba:
    """Lee siempre lo mismo y redacta un texto que se puede predecir."""

    def __init__(self) -> None:
        self.caido = False
        self.lecturas = 0

    async def leer(self, pdf: bytes, programa: Programa) -> FichaLeida:
        if self.caido:
            raise TimeoutError
        self.lecturas += 1
        return FichaLeida.model_validate(
            {
                "institucion": "CEBA Uno",
                "docente": "Rosa Paz",
                "fecha": "10/05/2026",
                "criterios": [{"numero": i, "nivel": 3} for i in range(1, 6)],
                "compromisos": [{"compromiso": "Elaborar preguntas abiertas"}],
            }
        )

    async def redactar(self, instrucciones: str, datos: str, esquema: type[Modelo]) -> str:
        return json.dumps(
            {
                "analisis": ["El Docente 1 regula bien la conducta."],
                "conclusiones": [
                    {"docente": d, "nudo_critico": "Faltan preguntas abiertas.", "alternativa": "Planificarlas."}
                    for d in sorted(set(re.findall(r"Docente \d", datos)))
                ],
                "recomendaciones": ["Acompañar al docente.", "Revisar los avances."],
            }
        )


async def test_recorrido(entorno: Entorno) -> None:
    almacen, cola, gemini = DepositoEnMemoria(), ColaDePrueba(), GeminiDePrueba()
    pedido = str(uuid4())
    archivos = [("fichas", ("ficha.pdf", FICHA)), ("fichas", ("foto.png", imagen("x")))]

    async def preparar(identificador: UUID) -> None:
        async with abrir_piscina(entorno.configuracion("informes")) as piscina:
            lector = LectorDePrueba(["CEBA Uno. Rosa Paz. Elaborar preguntas abiertas"])
            await PreparadorInformes(piscina, entorno.firestore, almacen, gemini, gemini, lector).preparar(
                identificador
            )

    drive = DriveDePrueba()

    async def archivar() -> Archivadas:
        async with abrir_conexion(entorno.configuracion("informes")) as conexion:
            await conexion.set_autocommit(True)
            return await archivar_fichas(conexion, entorno.firestore, almacen, Drive(drive.sesion()), "Monitoreo")

    async with (
        abrir_api(entorno, Dependencias(almacen=almacen, cola=cola)) as api,
        api("ana") as ana,
        api("beto") as beto,
        api("director") as director,
        api("jefa") as jefa,
    ):
        datos = {"id": pedido, "programa": "EBA"}
        ruta = "/v1/informes/preparaciones"
        assert (await director.post(ruta, data=datos, files=archivos)).status_code == 403
        word = [("fichas", ("ficha.docx", b"x"))]
        assert (await ana.post(ruta, data=datos, files=word)).status_code == 422
        assert (await ana.post(ruta, data=datos | {"programa": "EBR"}, files=archivos)).status_code == 422
        recibida = await ana.post(ruta, data=datos, files=archivos)
        assert (recibida.status_code, recibida.json()["estado"]) == (202, "recibido")
        assert (await beto.get(f"{ruta}/{pedido}")).status_code == 404

        gemini.caido = True
        with pytest.raises(TimeoutError):
            await preparar(cola.pedidos[0])
        gemini.caido = False
        await preparar(cola.pedidos[0])
        lecturas = gemini.lecturas
        await preparar(cola.pedidos[0])  # una entrega repetida de la cola
        assert gemini.lecturas == lecturas == 2

        lista = (await ana.get(f"{ruta}/{pedido}")).json()
        assert lista["estado"] == "listo"
        assert [o["campo"] for o in lista["observaciones"]] == ["docente"]  # la misma docente en dos fichas
        informe = f"/v1/informes/{lista['informe_id']}"
        assert (await beto.get(f"{informe}/documento")).status_code == 404
        assert (await ana.get(f"{informe}/documento")).status_code == 409

        # La persona corrige el borrador en la web, y el Word sale con su texto.
        documento = entorno.firestore.document(f"informesMonitoreo/{lista['informe_id']}")
        borrador = (await documento.get()).to_dict()
        assert (borrador["estado"], borrador["creadoPor"], borrador["especialistaId"]) == ("borrador", "uid-ana", 3)
        await documento.update({"informe.recomendaciones": []})
        assert "recomendaciones" in (await ana.post(f"{informe}/aprobacion")).json()["detail"]
        await documento.update({"informe.recomendaciones": ["Texto corregido por Ana."]})
        assert (await beto.post(f"{informe}/aprobacion")).status_code == 404
        await documento.update({"docentes": []})
        assert "los docentes" in (await ana.post(f"{informe}/aprobacion")).json()["detail"]
        await documento.update({"docentes": borrador["docentes"]})
        assert await archivar() == Archivadas()  # nadie aprobó todavía
        assert (await ana.post(f"{informe}/aprobacion")).status_code == 200

        # La copia temporal sigue ahí hasta que Drive confirma que tiene todas las fichas.
        def temporales() -> int:
            return len([r for r in almacen.archivos if r.startswith("fichas/")])

        drive.sin_espacio = True
        assert await archivar() == Archivadas(con_error=1)
        assert (temporales(), drive.rutas()) == (2, [])
        drive.sin_espacio, almacen.falla_al_borrar = False, True
        assert await archivar() == Archivadas(con_error=1)
        assert (await ana.get(f"{ruta}/{pedido}")).json()["fichas_archivadas_en"] is None
        almacen.falla_al_borrar = False
        almacen.archivos.pop(next(r for r in almacen.archivos if r.startswith("fichas/")))  # se cortó a la mitad
        assert await archivar() == Archivadas(informes=1)
        assert await archivar() == Archivadas()
        assert temporales() == 0
        carpeta = "Monitoreo/2026/EBA/05 - Mayo/CEBA Uno"
        assert drive.rutas() == [f"{carpeta}/01 - Rosa Paz.pdf", f"{carpeta}/02 - Rosa Paz.png"]
        assert (await ana.get(f"{ruta}/{pedido}")).json()["fichas_archivadas_en"]
        async with entorno.como() as conexion:
            cursor = await conexion.execute("SELECT * FROM preparaciones_informe WHERE id = %s", (pedido,))
            guardado = await cursor.fetchone() or {}
        assert [c["archivo"] for c in guardado["fichas_en_drive"]] == ["ficha.pdf", "foto.png"]
        assert guardado["lecturas"][0]["datos"]["compromisos"][0]["compromiso"] == "Elaborar preguntas abiertas"
        assert guardado["revisado"]["informe"]["recomendaciones"] == ["Texto corregido por Ana."]
        assert guardado["revisado"]["docentes"] == borrador["docentes"]
        descarga = await jefa.get(f"{informe}/documento")
        parrafos = [p.text for p in docx.Document(io.BytesIO(descarga.content)).paragraphs]
        assert "4.1\tTexto corregido por Ana." in parrafos
        titulos = [a["titulo"] for a in (await ana.get("/v1/avisos")).json()["avisos"]["elementos"]]
        assert "Tu informe de monitoreo está listo para revisar" in titulos
        await documento.delete()


async def test_fallas(entorno: Entorno) -> None:
    almacen, cola, gemini = DepositoEnMemoria(), ColaDePrueba(), GeminiDePrueba()
    async with (
        abrir_api(entorno, Dependencias(almacen=almacen, cola=cola)) as api,
        api("ana") as ana,
        abrir_piscina(entorno.configuracion("informes")) as piscina,
    ):
        preparador = PreparadorInformes(piscina, entorno.firestore, almacen, gemini, gemini, None)

        async def pedir(contenido: bytes) -> str:
            identificador = str(uuid4())
            datos = {"id": identificador, "programa": "ETP"}
            archivos = [("fichas", ("f.pdf", contenido))]
            assert (await ana.post("/v1/informes/preparaciones", data=datos, files=archivos)).status_code == 202
            return identificador

        async def leer(identificador: str) -> dict[str, str]:
            return dict((await ana.get(f"/v1/informes/preparaciones/{identificador}")).json())

        roto = await pedir(b"no es un pdf")
        await preparador.preparar(UUID(roto))
        assert (await leer(roto))["estado"] == "fallido"
        assert "f.pdf" in (await leer(roto))["error"]

        gemini.caido = True
        agotado = await pedir(FICHA)
        for _ in range(2):
            with pytest.raises(TimeoutError):
                await preparador.preparar(UUID(agotado))
        await preparador.preparar(UUID(agotado))
        assert "Vuelve a enviarlas" in (await leer(agotado))["error"]

        # Una ejecución que se cayó a la mitad: la cola insiste hasta que se puede retomar.
        gemini.caido = False
        cortado = await pedir(FICHA)
        async with entorno.como() as conexion:
            await conexion.execute("UPDATE preparaciones_informe SET estado = 'en_proceso' WHERE id = %s", (cortado,))
        with pytest.raises(Conflicto):
            await preparador.preparar(UUID(cortado))
        async with entorno.como() as conexion:
            await conexion.execute(
                "UPDATE preparaciones_informe SET actualizada_en = now() - interval '1 hour' WHERE id = %s", (cortado,)
            )
        await preparador.preparar(UUID(cortado))
        lista = await leer(cortado)
        assert lista["estado"] == "listo"
        await entorno.firestore.document(f"informesMonitoreo/{lista['informe_id']}").delete()


async def test_sin_configurar(entorno: Entorno) -> None:
    async with abrir_api(entorno) as api, api("ana") as ana:
        assert (await ana.get("/v1/informes/preparaciones")).status_code == 422
