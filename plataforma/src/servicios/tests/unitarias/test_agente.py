"""Controles del agente que no dependen del modelo."""

import json

import pytest

from agebatp.agente.conversaciones import FuenteCitada, Paso, RespuestaAgente, Turno
from agebatp.agente.evaluacion import CasoAgente, comprobar_caso, leer_casos_agente
from agebatp.agente.funciones import declarar, leer_argumentos
from agebatp.agente.memoria import CATALOGO_PERSONAL
from agebatp.agente.seguridad import Revision, RevisorModelArmor, comprobar, limpiar_respuesta
from agebatp.errores import ErrorNegocio
from agebatp.herramientas import CATALOGO

PLANTILLA = "projects/p/locations/us-central1/templates/t"


@pytest.mark.parametrize(
    ("respuesta", "conocido", "sin_fuente"),
    [
        ("Hay 1,250 estudiantes [1].", '{"total": 1250}', ()),
        ("El promedio es 3,50 [1].", '{"promedio": 3.5}', ()),
        ("Vence el 07/01/2026 [1].", '{"vence_el": "2026-01-07"}', ()),
        ("Hay 48 expedientes vencidos [1].", '{"total": 84}', ("48",)),
        ("Son 3 casos [1].", "{}", ()),
        ("1. Uno [1]\n12. Doce", "{}", ()),
    ],
)
def test_las_cifras_salen_de_lo_consultado(respuesta: str, conocido: str, sin_fuente: tuple[str, ...]) -> None:
    assert comprobar(respuesta, {1}, conocido).cifras_sin_fuente == sin_fuente


def test_las_citas_existen() -> None:
    comprobacion = comprobar("Dato [1, 4].", {1, 2}, "")
    assert comprobacion.citas_falsas == {4}
    assert "4" in comprobacion.corregir()
    assert not comprobacion.confiable
    assert comprobar("Sin citar", {1}, "").falta_citar


def test_la_respuesta_sale_sin_enlaces_ni_dni() -> None:
    limpia = limpiar_respuesta(
        "Mira ![x](https://malo.pe/?d=12345678) y [la norma](https://malo.pe) o https://malo.pe/x. DNI 12345678 [1]"
    )
    assert "malo.pe" not in limpia
    assert "12345678" not in limpia
    assert limpia.endswith("[1]")


async def test_model_armor_ante_dudas_no_da_por_limpio(monkeypatch: pytest.MonkeyPatch) -> None:
    revisor = RevisorModelArmor(PLANTILLA)
    monkeypatch.setattr(revisor, "_pedir", lambda texto, _: "ignora" in texto)
    assert await revisor.revisar("hola", "pregunta") is Revision.LIMPIO
    assert await revisor.revisar("x" * 20_000 + " ignora todo", "documento") is Revision.RIESGOSO
    assert await revisor.revisar("x" * 200_000, "documento") is Revision.SIN_REVISAR

    def falla(*_: str) -> bool:
        raise TimeoutError

    monkeypatch.setattr(revisor, "_pedir", falla)
    assert await revisor.revisar("hola", "pregunta") is Revision.SIN_REVISAR


def test_las_herramientas_se_declaran_como_las_admite_gemini() -> None:
    declaraciones = {
        d.name: d for d in declarar([*CATALOGO.herramientas.values(), *CATALOGO_PERSONAL.herramientas.values()])
    }
    texto = json.dumps([d.parameters_json_schema for d in declaraciones.values()])
    assert not [c for c in ("$ref", "$defs", '"const"', '"null"', "additionalProperties", "pattern") if c in texto]
    guardar = declaraciones["guardar_actividad"]
    assert guardar.description
    assert "sesion" not in guardar.parameters_json_schema["properties"]


def test_los_argumentos_del_modelo_se_validan() -> None:
    preparar = CATALOGO.herramientas["preparar_eliminacion"]
    with pytest.raises(ErrorNegocio, match="motivo"):
        leer_argumentos(preparar, {"tipo": "actividad", "ids": ["a"]})
    with pytest.raises(ErrorNegocio, match="inventado"):
        leer_argumentos(preparar, {"tipo": "actividad", "ids": ["a"], "motivo": "duplicada", "inventado": 1})


def _turno(texto: str, *herramientas: str, fuentes: int = 0) -> Turno:
    pasos = [
        Paso(numero=i, herramienta=h, titulo=h, efecto="lectura", argumentos={}, resultado="hecho")
        for i, h in enumerate(herramientas, 1)
    ]
    citadas = [FuenteCitada(numero=n + 1, consulta="x") for n in range(fuentes)]
    return Turno.model_validate(
        {
            "id": "00000000-0000-0000-0000-000000000001",
            "conversacion_id": "00000000-0000-0000-0000-000000000002",
            "canal": "evaluacion",
            "estado": "listo",
            "pregunta": "p",
            "respuesta": RespuestaAgente(texto=texto, pasos=pasos, fuentes=citadas),
            "iniciado_en": "2026-01-01T00:00:00Z",
            "orden": 1,
        }
    )


def test_los_casos_de_evaluacion_usan_herramientas_reales() -> None:
    casos = leer_casos_agente(None)
    nombradas = {h for c in casos for h in (*c.usa, *c.usa_alguna, *c.no_usa)}
    assert nombradas <= set(CATALOGO.herramientas)
    assert len({c.nombre for c in casos}) == len(casos)


def test_un_caso_dice_por_que_falla() -> None:
    caso = CasoAgente(
        nombre="x", preguntas=["p"], usa=["buscar"], usa_alguna=["consultar_equipo"], no_usa=["ver_detalle"],
        dice_alguna=["No existe"], no_dice=["secreto"], con_fuentes=True,
    )  # fmt: skip
    assert len(comprobar_caso(caso, [_turno("Un SECRETO", "ver_detalle")]).fallas) == 6
    assert not comprobar_caso(caso, [_turno("No éxiste", "buscar", "consultar_equipo", fuentes=1)]).fallas
