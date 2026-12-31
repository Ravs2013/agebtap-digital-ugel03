"""Instalación y cola de informes en un servidor propio, sin Cloud SQL ni Cloud Tasks."""

import uuid
from pathlib import Path

import psycopg
import pytest
from psycopg import sql
from pydantic import SecretStr

from agebatp.api.contexto import Dependencias
from agebatp.api.servidor import abrir_preparador
from agebatp.datos.instalacion import IDENTIDAD, SERVICIOS, crear_base_de_identidad, crear_usuarios
from agebatp.datos.migrador import migrar
from agebatp.datos.postgres import abrir_conexion, abrir_piscina
from agebatp.documentos.carpeta import DepositoLocal
from agebatp.monitoreo.informes.servicio import PreparadorInformes
from agebatp.operacion.programador import preparar_pendientes, usuario_de
from tests.integracion.conftest import Entorno, _configuracion, abrir_api
from tests.integracion.test_informes import FICHA, GeminiDePrueba


async def test_instalar_se_puede_repetir_y_separa_los_permisos(entorno: Entorno) -> None:
    base = f"agebatp_{uuid.uuid4().hex[:8]}"
    async with entorno.como() as conexion:
        await conexion.set_autocommit(True)
        await conexion.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(base)))
    duena = _configuracion(entorno.emisor, base, "postgres")
    for vuelta in ("primera", "segunda"):  # la segunda cambia las claves
        async with abrir_conexion(duena) as conexion:
            await conexion.set_autocommit(True)
            await crear_base_de_identidad(conexion, f"{IDENTIDAD}-{vuelta}")
            await migrar(conexion)
            await crear_usuarios(conexion, {s: f"{s}-{vuelta}" for s in SERVICIOS})

    def como(servicio: str, vuelta: str = "segunda") -> object:
        cambios = {"bd_clave": SecretStr(f"{servicio}-{vuelta}")}
        return abrir_conexion(_configuracion(entorno.emisor, base, usuario_de(servicio)).model_copy(update=cambios))

    with pytest.raises(psycopg.OperationalError):
        async with como("mcp", "primera"):  # type: ignore[attr-defined]
            pass
    async with como("mcp") as conexion:  # type: ignore[attr-defined]
        await conexion.execute("SELECT 1 FROM personas")
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            await conexion.execute("UPDATE personas SET rol = 'admin'")
    ajena = _configuracion(entorno.emisor, IDENTIDAD, usuario_de("mcp")).model_copy(
        update={"bd_clave": SecretStr("mcp-segunda")}
    )
    with pytest.raises(psycopg.OperationalError, match="permission denied"):
        async with abrir_conexion(ajena):
            pass


async def test_un_informe_sin_cloud_tasks(entorno: Entorno, tmp_path: Path) -> None:
    """La API deja el pedido en la tabla y la ficha en la carpeta; el trabajador lo encuentra solo."""
    gemini = GeminiDePrueba()
    identificador = str(uuid.uuid4())
    almacen = DepositoLocal(tmp_path / "informes")
    async with (
        abrir_api(entorno, Dependencias(), carpeta_archivos=tmp_path) as api,
        api("ana") as ana,
        abrir_piscina(entorno.configuracion("informes")) as piscina,
    ):
        respuesta = await ana.post(
            "/v1/informes/preparaciones",
            data={"id": identificador, "programa": "EBA"},
            files=[("fichas", ("rosa.pdf", FICHA, "application/pdf"))],
        )
        assert respuesta.status_code == 202, respuesta.text
        assert len(await almacen.listar("fichas/")) == 1

        preparador = PreparadorInformes(piscina, entorno.firestore, almacen, gemini, gemini, None)
        gemini.caido = True
        assert await preparar_pendientes(preparador, piscina) == 1
        gemini.caido = False
        assert await preparar_pendientes(preparador, piscina) == 1
        assert await preparar_pendientes(preparador, piscina) == 0
        lista = (await ana.get(f"/v1/informes/preparaciones/{identificador}")).json()
        assert lista["estado"] == "listo"

        await entorno.firestore.document(f"informesMonitoreo/{lista['informe_id']}").delete()


async def test_el_preparador_exige_un_deposito(entorno: Entorno) -> None:
    with pytest.raises(ValueError, match="AGEBATP_CARPETA_ARCHIVOS"):
        async with abrir_preparador(entorno.configuracion("informes")):
            pass
