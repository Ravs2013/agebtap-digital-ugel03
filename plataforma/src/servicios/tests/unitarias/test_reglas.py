"""Reglas puras: sin red ni bases de datos."""

import csv
from datetime import date
from pathlib import Path
from uuid import uuid4

import pytest
from pydantic import ValidationError

from agebatp.actividades.modelos import (
    Accion,
    Estado,
    ResumenActividad,
    calcular_avance,
    conservar_marcas,
    leer_estado,
    leer_resumen,
)
from agebatp.actividades.planificacion import buscar_cruces, fechas_repetidas
from agebatp.cache import CacheBreve
from agebatp.configuracion import ConfiguracionMCP
from agebatp.errores import PermisoDenegado
from agebatp.expedientes.esinad import leer_semana
from agebatp.monitoreo.fichas import leer_informe, nivel_de, ultimo_numero
from agebatp.personas.modelos import Persona, Rol
from agebatp.personas.padron import FilaPadron, leer_padron
from agebatp.personas.permisos import Permiso, exigir_institucion, puede
from agebatp.privacidad import depurar, normalizar
from agebatp.tiempo import es_semana, leer_fecha, rango_semana, semana_iso


def persona(rol: Rol, **datos: object) -> Persona:
    return Persona.model_validate({"id": uuid4(), "correo": "p@prueba.pe", "nombre": "P", "rol": rol, **datos})


def test_la_semana_usa_el_anio_iso() -> None:
    assert semana_iso(date(2027, 1, 1)) == "2026-W53"
    assert rango_semana("2026-W53") == (date(2026, 12, 28), date(2027, 1, 3))
    assert es_semana("2026-W53")
    assert not es_semana("2025-W53")
    assert not es_semana("2026-W00")


@pytest.mark.parametrize(
    ("texto", "esperada"),
    [
        ("2026-03-09", date(2026, 3, 9)),
        ("09/03/2026 10:15", date(2026, 3, 9)),
        ("31/02/2026", None),
        ("", None),
        (None, None),
    ],
)
def test_fechas_de_la_version_anterior(texto: str | None, esperada: date | None) -> None:
    assert leer_fecha(texto) == esperada


def test_el_avance_coincide_con_la_web() -> None:
    assert calcular_avance(1, 0, 3) == 33
    assert calcular_avance(1, 2, 3) == 67
    assert calcular_avance(9, 0, 3) == 100
    assert calcular_avance(0, 2, 0) == 50


def test_estados_que_escribio_el_mcp_anterior() -> None:
    assert leer_estado({"estado": "completada"}) is Estado.COMPLETADO
    assert leer_estado({"status": "cancelada"}) is Estado.CANCELADO
    assert leer_estado({"progress": 40}) is Estado.EN_PROCESO


def test_las_acciones_hechas_se_conservan_al_reordenar() -> None:
    antes = [Accion(numero=1, texto="Visitar", hecha=True), Accion(numero=2, texto="Informar", hecha=False)]
    assert conservar_marcas(antes, ["Informar", "visitar "]) == {"1": True}


def test_depurar_quita_lo_privado() -> None:
    limpio = depurar(
        {
            "docenteDNI": "12345678",
            "firmaDocente": "data:image/png;base64,AAAA",
            "nota": "El DNI: 12345678 firmó",
            "passwordTemporal": "x",
            "foto": "data:image/png;base64,AAAA",
            "anidado": [{"dni": "87654321", "nombre": "Ana"}],
        }
    )
    assert limpio == {
        "docenteDNI": "*****678",
        "nota": "El DNI: *****678 firmó",
        "anidado": [{"dni": "*****321", "nombre": "Ana"}],
    }
    assert normalizar("  Ñandú  ÉXITO ") == "nandu exito"


def test_nivel_de_logro() -> None:
    assert [nivel_de(n) for n in (None, 1.0, 1.5, 2.5, 3.49, 3.5)] == [None, "I", "II", "III", "III", "IV"]


def test_matriz_de_permisos() -> None:
    assert puede(persona(Rol.ADMIN), Permiso.AUDITORIA_LEER)
    assert not puede(persona(Rol.PERSONAL), Permiso.INSTITUCIONES_ESCRIBIR)
    assert not puede(persona(Rol.DIRECTOR), Permiso.EXPEDIENTES_LEER)
    assert not puede(persona(Rol.ADMIN, activo=False), Permiso.ACTIVIDADES_LEER)


def test_la_direccion_solo_alcanza_a_su_institucion() -> None:
    director = persona(Rol.DIRECTOR, institucion_tipo="CEBA", institucion_id="a")
    exigir_institucion(director, Permiso.INSTITUCIONES_ESCRIBIR, "CEBA", "a")
    for tipo, identificador in (("CEBA", "b"), ("CETPRO", "a")):
        with pytest.raises(PermisoDenegado):
            exigir_institucion(director, Permiso.INSTITUCIONES_LEER, tipo, identificador)


def test_semana_de_esinad_recupera_los_campos_de_la_clave() -> None:
    clave = "mpt2026-1|registrado|oficio|05/01/2026|02/01/2026|archivo|ceba uno"
    semana = leer_semana(
        "2026-W02",
        {
            "movimientos": [
                {"personId": 1, "hash": clave},
                {"personId": 1, "hash": clave.upper()},
                {"personId": 1, "hash": "incompleta|x"},
                {"personId": None, "hash": clave},
            ],
            "documentos": [
                {
                    "personId": 1,
                    "tipoDocumento": "Informe 1-2026",
                    "categoria": "INFORME",
                    "expediente": "MPT2026-1",
                    "asuntoExpediente": "Solicita visita",
                }
            ],
        },
    )
    assert semana.rechazados == 2
    [movimiento] = semana.movimientos.values()
    assert (movimiento.numero, movimiento.fecha_derivacion) == ("MPT2026-1", date(2026, 1, 5))
    assert semana.expedientes["MPT2026-1"].asunto == "Solicita visita"
    assert semana.expedientes["MPT2026-1"].fecha_ingreso == date(2026, 1, 2)


def _entorno(monkeypatch: pytest.MonkeyPatch, **valores: str) -> None:
    base = {
        "ENTORNO": "produccion",
        "PROYECTO": "p",
        "BD_SERVIDOR": "h",
        "BD_USUARIO": "u",
        "URL_PUBLICA": "https://mcp.prueba/mcp",
        "EMISOR": "https://id.prueba/realms/r",
    }
    for nombre, valor in (base | valores).items():
        monkeypatch.setenv(f"AGEBATP_{nombre}", valor)


def test_produccion_exige_https_y_rechaza_el_emulador(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("FIRESTORE_EMULATOR_HOST", raising=False)
    _entorno(monkeypatch)
    assert ConfiguracionMCP().direccion_claves == "https://id.prueba/realms/r/protocol/openid-connect/certs"
    _entorno(monkeypatch, EMISOR="http://id.prueba/realms/r")
    with pytest.raises(ValidationError, match="https"):
        ConfiguracionMCP()
    _entorno(monkeypatch)
    monkeypatch.setenv("FIRESTORE_EMULATOR_HOST", "localhost:1")
    with pytest.raises(ValidationError, match="local"):
        ConfiguracionMCP()


def test_padron(tmp_path: Path) -> None:
    archivo = tmp_path / "personas.csv"

    def escribir(*filas: dict[str, str]) -> None:
        with archivo.open("w", newline="") as salida:
            escritor = csv.DictWriter(salida, fieldnames=list(FilaPadron.model_fields), restval="")
            escritor.writeheader()
            escritor.writerows(filas)

    ana = {"correo": "ana@prueba.pe", "nombre": "Ana", "rol": "personal", "activo": "true"}
    escribir(ana)
    [fila] = leer_padron(archivo)
    assert fila.activo and fila.especialista_id is None
    escribir(ana, ana | {"correo": "ANA@prueba.pe"})
    with pytest.raises(ValueError, match="repetidos"):
        leer_padron(archivo)
    escribir(ana | {"rol": "director"})
    with pytest.raises(ValidationError, match="institucion"):
        leer_padron(archivo)


async def test_la_cache_carga_una_sola_vez() -> None:
    import asyncio  # noqa: PLC0415

    cargas = 0

    async def cargar() -> int:
        nonlocal cargas
        cargas += 1
        await asyncio.sleep(0.01)
        return cargas

    cache: CacheBreve[str, int] = CacheBreve(segundos=60)
    assert set(await asyncio.gather(*(cache.obtener("a", cargar) for _ in range(20)))) == {1}
    cache.olvidar("a")
    assert await cache.obtener("a", cargar) == 2


def test_repetir_cada_mes_respeta_el_fin_de_mes() -> None:
    fechas = fechas_repetidas(date(2027, 1, 31), "mensual", date(2027, 4, 30), 50)
    assert fechas == [date(2027, 1, 31), date(2027, 2, 28), date(2027, 3, 31), date(2027, 4, 30)]
    assert fechas_repetidas(date(2026, 12, 21), "quincenal", date(2027, 1, 4), 50) == [
        date(2026, 12, 21),
        date(2027, 1, 4),
    ]
    assert len(fechas_repetidas(date(2026, 1, 1), "semanal", date(2030, 1, 1), 50)) == 51


def _actividad(
    identificador: str, horario: str, dia: str = "2026-06-10", fin: str = "", **datos: object
) -> ResumenActividad:
    documento = {"title": identificador, "date": dia, "endDate": fin or dia, "time": horario, "assigned": [3], **datos}
    return leer_resumen(identificador, documento, {3: "Ana"}, date(2026, 6, 1))


@pytest.mark.parametrize(
    ("a", "b", "se_cruzan"),
    [
        (("09:00 - 11:00", "2026-06-10"), ("10:30 - 12:00", "2026-06-10"), True),
        (("09:00 - 11:00", "2026-06-10"), ("11:00 - 12:00", "2026-06-10"), False),
        (("09:00 - 11:00", "2026-06-10"), ("10:00", "2026-06-10"), True),
        (("09:00", "2026-06-10"), ("09:00 - 10:00", "2026-06-10"), True),
        (("09:00 - 11:00", "2026-06-10"), ("09:00 - 11:00", "2026-06-11"), False),
        (("09:00 - 11:00", "2026-06-10"), ("", "2026-06-10"), False),
    ],
)
def test_cruces(a: tuple[str, str], b: tuple[str, str], se_cruzan: bool) -> None:
    assert bool(buscar_cruces([_actividad("a", *a), _actividad("b", *b)])) is se_cruzan


def test_cruces_de_varios_dias_y_canceladas() -> None:
    larga = _actividad("larga", "09:00 - 11:00", "2026-06-08", "2026-06-12")
    [cruce] = buscar_cruces([larga, _actividad("b", "10:00 - 10:30")])
    assert (cruce.fecha, cruce.nombre) == (date(2026, 6, 10), "Ana")
    assert not buscar_cruces([larga, _actividad("b", "10:00 - 10:30", estado="cancelado")])
    assert not buscar_cruces([larga, _actividad("b", "10:00 - 10:30", assigned=[4])])


def test_ultimo_numero_de_informe() -> None:
    escritos = ["012", "INFORME N.° 015-2026-UGEL03", "2026", "", "9"]
    informes = [leer_informe(str(i), {"fecha": "2026-05-01", "informe": {"numero": n}}) for i, n in enumerate(escritos)]
    informes.append(leer_informe("anterior", {"fecha": "2025-05-01", "informe": {"numero": "300"}}))
    assert ultimo_numero(informes, 2026) == 15
    assert ultimo_numero(informes, 2024) is None
