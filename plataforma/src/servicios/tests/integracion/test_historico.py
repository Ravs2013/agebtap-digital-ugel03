"""Carga de las entregas de E-SINAD Sync, con filas inventadas."""

import json
from dataclasses import dataclass, field
from typing import Any

from agebatp.expedientes.historico import ResultadoHistorico, cargar_historico
from agebatp.expedientes.sincronizacion import Resultado, sincronizar
from agebatp.semantica.fuentes import FUENTES
from tests.integracion.conftest import Conectar, Entorno, abrir_api, llamar

ANTIGUO, NUEVO = "MPT2023-EXT-0000077", "MPT2026-EXT-0000088"


@dataclass(frozen=True)
class Archivo:
    ruta: str


@dataclass
class DepositoSimulado:
    archivos: dict[str, bytes] = field(default_factory=dict)

    async def listar(self, prefijo: str) -> list[Archivo]:
        return [Archivo(r) for r in self.archivos if r.startswith(prefijo)]

    async def leer(self, ruta: str) -> bytes:
        return self.archivos[ruta]

    def entregar(self, momento: str, desde: str, hasta: str, filas: list[dict[str, Any]], **carpetas: str) -> None:
        contenido = {"version": 1, "desde": desde, "hasta": hasta, "filas": filas, "carpetas": carpetas}
        self.archivos[f"entregas/{momento}_{desde}_{hasta}.json"] = json.dumps(contenido).encode()


def fila(expediente: str, derivacion: str, **cambios: Any) -> dict[str, Any]:
    return {
        "expediente": expediente,
        "etapa": "1",
        "especialista": "PERSONA QUE YA NO ESTÁ",
        "persona_id": None,
        "tipo_documento": f"OFICIO 0{expediente[-2:]}-2023",
        "categoria": "Oficios",
        "asunto": "Autorización de un programa antiguo",
        "asunto_respuesta": "Se autoriza",
        "remitente": "CETPRO TRES",
        "destino": "DIRECCIÓN",
        "fecha_ingreso": "2023-06-01",
        "fecha_derivacion": derivacion,
        **cambios,
    }


async def cargar(entorno: Entorno, deposito: DepositoSimulado, **opciones: Any) -> tuple[ResultadoHistorico, Resultado]:
    async with entorno.como("sincronizador") as conexion:
        await conexion.set_autocommit(True)
        return await cargar_historico(conexion, deposito, **opciones), await sincronizar(entorno.firestore, conexion)


async def contar(entorno: Entorno, condicion: str) -> int:
    async with entorno.como() as conexion:
        cursor = await conexion.execute(f"SELECT count(*) AS total FROM movimientos WHERE {condicion}")  # noqa: S608
        return int((await cursor.fetchone() or {})["total"])


async def test_lo_antiguo_se_consulta_y_no_cuenta_como_pendiente(entorno: Entorno, conectar: Conectar) -> None:
    async with conectar("ana") as cliente:
        antes = await llamar(cliente, "consultar_expedientes")
    deposito = DepositoSimulado()
    carpeta = "https://drive.google.com/drive/folders/abc"
    deposito.entregar("20261231T010000.000Z", "2023-06-01", "2023-06-30", [fila(ANTIGUO, "2023-06-09")])
    deposito.entregar(
        "20261231T010500.000Z", "2023-06-01", "2023-06-30", [fila(ANTIGUO, "2023-06-09")], **{ANTIGUO: carpeta}
    )
    historico, copia = await cargar(entorno, deposito)
    assert (historico.entregas, historico.parciales, copia.retiradas) == (2, 0, 0)
    assert await contar(entorno, "origen = 'portal'") == 1

    async with conectar("ana") as cliente:
        sin_filtro = await llamar(cliente, "consultar_expedientes")
        assert sin_filtro["por_situacion"] == antes["por_situacion"] and not sin_filtro["incluye_historico"]
        por_texto = await llamar(cliente, "consultar_expedientes", texto="programa antiguo")
        assert [e["numero"] for e in por_texto["expedientes"]["elementos"]] == [ANTIGUO]
        por_fecha = await llamar(
            cliente, "consultar_expedientes", ingreso_inicio="2023-01-01", ingreso_fin="2023-12-31"
        )
        assert por_fecha["expedientes"]["total"] == 1
        detalle = (await llamar(cliente, "ver_detalle", tipo="expediente", id=ANTIGUO))["detalle"]
    assert detalle["movimientos"][0]["especialista"] == "PERSONA QUE YA NO ESTÁ"
    assert detalle["carpeta_disponible"] and carpeta not in json.dumps(detalle)

    async with entorno.como("conocimiento") as conexion:
        for tabla in ("expedientes", "movimientos", "documentos_emitidos"):
            cursor = await conexion.execute(FUENTES[tabla].consulta or "")
            assert ANTIGUO not in {f["numero"] for f in await cursor.fetchall()}

    async with abrir_api(entorno) as api, api("ana") as ana, api("director") as director:
        ruta = f"/v1/expedientes/{ANTIGUO}/carpeta"
        assert (await ana.get(ruta)).json() == {"url": carpeta}
        assert (await ana.get("/v1/expedientes/OTRO/carpeta")).status_code == 404
        assert (await director.get(ruta)).status_code == 403


async def test_el_portal_reemplaza_sus_dias_y_la_web_no_los_repite(entorno: Entorno) -> None:
    deposito = DepositoSimulado()
    persona = {"persona_id": 3, "fecha_ingreso": "2026-08-03"}
    filas = [fila(NUEVO, "2026-08-04", etapa=str(n), **persona) for n in range(20)]
    deposito.entregar("20261231T020000.000Z", "2026-08-01", "2026-08-31", filas)
    referencia = entorno.firestore.document("esinadSemanas/2026-W32")
    repetido = {"personId": 3, "hash": f"{NUEVO}|1|OFICIO|2026-08-04|2026-08-03|DIR.|CETPRO"}
    propio = {"personId": 3, "hash": f"{NUEVO}|9||||DIR.|CETPRO"}
    await referencia.set({"semana": "2026-W32", "movimientos": [repetido, propio]})
    try:
        await cargar(entorno, deposito)
        assert await contar(entorno, "numero = '" + NUEVO + "' AND origen = 'portal'") == 20
        assert await contar(entorno, "numero = '" + NUEVO + "' AND origen = 'web'") == 1

        # Una entrega más corta por poco corrige; una muy incompleta no borra nada.
        deposito.entregar("20261231T030000.000Z", "2026-08-01", "2026-08-31", filas[:18])
        assert (await cargar(entorno, deposito))[0].parciales == 0
        assert await contar(entorno, "numero = '" + NUEVO + "' AND origen = 'portal'") == 18
        deposito.entregar("20261231T040000.000Z", "2026-08-01", "2026-08-31", filas[:2])
        assert (await cargar(entorno, deposito))[0].parciales == 1
        assert await contar(entorno, "numero = '" + NUEVO + "' AND origen = 'portal'") == 18
    finally:
        await referencia.delete()

    # La web deja de tener la semana, pero lo del portal se conserva.
    assert (await cargar(entorno, deposito))[1].retiradas == 1
    assert await contar(entorno, "numero = '" + NUEVO + "'") == 18
    async with entorno.como("sincronizador") as conexion:
        await conexion.set_autocommit(True)
        assert (await sincronizar(entorno.firestore, conexion)).retiradas == 0


async def test_un_archivo_ilegible_se_avisa_una_vez_y_se_puede_recargar_todo(entorno: Entorno) -> None:
    deposito = DepositoSimulado({"entregas/20261231T050000.000Z_x.json": b"{}"})
    deposito.entregar("20261231T060000.000Z", "2024-02-01", "2024-02-29", [fila("MPT2024-EXT-0000099", "2024-02-05")])
    primera, _ = await cargar(entorno, deposito)
    assert (primera.rechazadas, primera.entregas) == (1, 1)
    assert (await cargar(entorno, deposito))[0] == ResultadoHistorico()
    assert (await cargar(entorno, deposito, desde_cero=True))[0].entregas == 1
    assert await contar(entorno, "numero = 'MPT2024-EXT-0000099'") == 1
