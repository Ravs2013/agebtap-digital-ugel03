"""Tareas de la administración desde la línea de comandos."""

import asyncio
from pathlib import Path
from uuid import uuid4

import pytest
from google.api_core.exceptions import Aborted
from typer.testing import CliRunner

from agebatp.cli import aplicacion
from agebatp.configuracion import configuracion
from agebatp.datos import migrador
from agebatp.datos.firestore import SEMANAS_ESINAD, en_transaccion
from agebatp.errores import Conflicto
from agebatp.expedientes.sincronizacion import OrigenVacio, sincronizar
from tests.integracion.conftest import CLAVE_SERVICIO, Entorno, instancias, llamar, sesion


@pytest.fixture
def consola(entorno: Entorno, monkeypatch: pytest.MonkeyPatch) -> CliRunner:
    ajustes = entorno.configuracion()
    valores = {
        "ENTORNO": "local",
        "PROYECTO": ajustes.proyecto,
        "BD_SERVIDOR": ajustes.bd_servidor,
        "BD_PUERTO": str(ajustes.bd_puerto),
        "BD_NOMBRE": ajustes.bd_nombre,
        "BD_USUARIO": "postgres",
        "BD_CLAVE": ajustes.bd_clave.get_secret_value() if ajustes.bd_clave else CLAVE_SERVICIO,
    }
    for nombre, valor in valores.items():
        monkeypatch.setenv(f"AGEBATP_{nombre}", valor)
    configuracion.cache_clear()
    return CliRunner()


def test_base_y_sincronizacion_por_consola(consola: CliRunner, entorno: Entorno) -> None:
    usuario = f"{entorno.base}_mcp"
    for orden in (["base", "migrar", "--conceder-a", f"agebatp_mcp={usuario}"], ["sincronizar-expedientes"]):
        resultado = consola.invoke(aplicacion, orden)
        assert resultado.exit_code == 0, resultado.output
    assert consola.invoke(aplicacion, ["base", "migrar", "--conceder-a", f"postgres={usuario}"]).exit_code == 1


def test_semantica_y_documentos_por_consola(consola: CliRunner, tmp_path: Path) -> None:
    resultado = consola.invoke(aplicacion, ["semantica", "verificar"])
    assert resultado.exit_code == 0, resultado.output
    medicion = consola.invoke(aplicacion, ["semantica", "medir"])
    assert medicion.exit_code == 0 and '"no_calculables": []' in medicion.output
    for orden in (["estado"], ["reindexar"]):
        assert consola.invoke(aplicacion, ["documentos", *orden]).exit_code == 0
    assert consola.invoke(aplicacion, ["documentos", "retirar", str(uuid4())]).exit_code == 2
    existente = tmp_path / "ya_existe.yaml"
    existente.write_text("conservar", encoding="utf-8")
    assert consola.invoke(aplicacion, ["semantica", "proponer", "algo", str(existente)]).exit_code == 2
    assert existente.read_text(encoding="utf-8") == "conservar"


def test_el_padron_se_propone_inactivo_y_se_aplica_revisado(consola: CliRunner, tmp_path: Path) -> None:
    archivo = tmp_path / "personas.csv"
    assert consola.invoke(aplicacion, ["personas", "exportar", str(archivo)]).exit_code == 0
    propuesta = archivo.read_text(encoding="utf-8")
    assert "nueva@prueba.pe" in propuesta
    assert "docente@prueba.pe" not in propuesta
    assert ",true," not in propuesta
    archivo.write_text(propuesta.replace(",false,", ",true,"), encoding="utf-8")
    assert consola.invoke(aplicacion, ["personas", "aplicar", str(archivo)]).exit_code == 0

    cuentas, claves = tmp_path / "cuentas.json", tmp_path / "claves.csv"
    orden = ["personas", "cuentas", str(archivo), str(cuentas), str(claves)]
    assert consola.invoke(aplicacion, orden).exit_code == 0
    assert cuentas.stat().st_mode & 0o077 == claves.stat().st_mode & 0o077 == 0
    assert consola.invoke(aplicacion, orden).exit_code == 1  # no reemplaza claves ya entregadas


@pytest.fixture(autouse=True, scope="module")
async def perfiles(entorno: Entorno) -> None:
    usuarios = entorno.firestore.collection("usuarios")
    await usuarios.document("uid-nueva").set(
        {"email": "Nueva@prueba.pe", "nombre": "Nora Nueva", "rol": "personal", "staffId": 9}
    )
    await usuarios.document("uid-docente").set({"email": "docente@prueba.pe", "nombre": "Dora", "rol": "docente"})


async def test_desvincular_permite_enlazar_otra_cuenta(entorno: Entorno, consola: CliRunner) -> None:
    correo = "nueva@prueba.pe"
    async with instancias(entorno, 1) as repartidor:
        for cuenta in ("primera", "segunda"):
            async with sesion(repartidor, entorno.emisor.token(correo, sub=cuenta)) as cliente:
                assert (await llamar(cliente, "consultar_mi_acceso"))["especialista_id"] == 9
            async with entorno.como() as conexion:
                cursor = await conexion.execute("SELECT sujeto FROM personas WHERE correo = %s", (correo,))
                assert (await cursor.fetchone() or {})["sujeto"] == cuenta
            await _en_hilo(consola, ["personas", "desvincular", correo])
    assert (await _en_hilo(consola, ["personas", "desvincular", "nadie@prueba.pe"])) != 0


async def _en_hilo(consola: CliRunner, orden: list[str]) -> int:
    return (await asyncio.to_thread(consola.invoke, aplicacion, orden)).exit_code


async def test_una_migracion_aplicada_no_se_puede_alterar(entorno: Entorno, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(migrador, "_archivos", lambda: [("001_inicial.sql", "SELECT 1")])
    async with entorno.como() as conexion:
        with pytest.raises(migrador.MigracionAlterada):
            await migrador.migrar(conexion)


async def test_un_origen_vacio_no_borra_expedientes(entorno: Entorno) -> None:
    documentos = {d.id: d.to_dict() async for d in entorno.firestore.collection(SEMANAS_ESINAD).stream()}
    for identificador in documentos:
        await entorno.firestore.collection(SEMANAS_ESINAD).document(identificador).delete()
    try:
        async with entorno.como("sincronizador") as conexion:
            await conexion.set_autocommit(True)
            with pytest.raises(OrigenVacio):
                await sincronizar(entorno.firestore, conexion)
            cursor = await conexion.execute("SELECT count(*) AS total FROM semanas_esinad")
            assert (await cursor.fetchone() or {})["total"] == len(documentos)
    finally:
        for identificador, datos in documentos.items():
            await entorno.firestore.collection(SEMANAS_ESINAD).document(identificador).set(datos)


async def test_dos_sincronizaciones_no_se_pisan(entorno: Entorno) -> None:
    async with entorno.como("sincronizador") as una, entorno.como("sincronizador") as otra:
        for conexion in (una, otra):
            await conexion.set_autocommit(True)
        assert (await sincronizar(entorno.firestore, una)).revisadas == 1
        assert (await sincronizar(entorno.firestore, otra)).revisadas == 0


async def test_demasiados_choques_terminan_en_un_mensaje_claro(entorno: Entorno) -> None:
    async def chocar(_: object) -> None:
        raise Aborted("ocupado")

    with pytest.raises(Conflicto, match="No se guardó nada"):
        await en_transaccion(entorno.firestore, chocar, intentos=2)
