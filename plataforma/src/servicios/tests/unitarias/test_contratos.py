"""Los contratos se rechazan al leerlos, no cuando alguien ya está preguntando."""

from typing import Any

import pytest
from pydantic import ValidationError

from agebatp.semantica.contrato import Contrato, a_sql, leer_contratos

BASE: dict[str, Any] = {
    "id": "concepto_base",
    "version": 1,
    "nombre": "Base",
    "area": "Prueba",
    "definicion": "Prueba",
    "unidad": "registros",
    "fuente": "actividades",
    "calculo": "conteo",
}


def contrato(**cambios: Any) -> Contrato:
    return Contrato.model_validate(BASE | cambios)


@pytest.mark.parametrize(
    "cambios",
    [
        {"id": "Con Espacios"},
        {"campo_desconocido": 1},
        {"calculo": "suma"},
        {"valor": "avance"},
        {"regla": "avance > :minimo"},
        {"parametros": {"minimo": 3}},
        {"otras_fuentes": ["actividades"]},
        {"validaciones": [{"id": "una", "descripcion": "x", "regla": "true"}] * 2},
    ],
)
def test_contratos_incoherentes(cambios: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        contrato(**cambios)


def test_sustitucion_en_la_regla() -> None:
    otro = contrato(id="otro_concepto", regla="avance >= :minimo", parametros={"minimo": 50})
    principal = contrato(
        regla="{{otro_concepto}} AND titulo LIKE '10%' AND fecha_fin::date > :inicio AND avance < :minimo",
        parametros={"minimo": 90},
    )
    assert a_sql(principal.regla, principal, {otro.id: otro}) == (
        "(avance >= 50) AND titulo LIKE '10%%' AND fecha_fin::date > %(inicio)s::date AND avance < 90"
    )
    assert principal.depende_de == ["otro_concepto"]


def test_referencias_que_no_sirven() -> None:
    uno, dos = contrato(id="uno_mismo", regla="{{dos_mismo}}"), contrato(id="dos_mismo", regla="{{uno_mismo}}")
    with pytest.raises(ValueError, match="dependen uno del otro"):
        a_sql(uno.regla, uno, {c.id: c for c in (uno, dos)})
    with pytest.raises(ValueError, match="no existe"):
        a_sql(uno.regla, uno, {})
    ajeno = contrato(id="dos_mismo", fuente="fichas")
    with pytest.raises(ValueError, match="no declara las fuentes"):
        a_sql(uno.regla, uno, {ajeno.id: ajeno})


def test_contratos_del_repositorio() -> None:
    contratos = leer_contratos()
    nombres: dict[str, str] = {}
    for c in contratos.values():
        for termino in {c.nombre.lower(), *(s.lower() for s in c.sinonimos)}:
            assert termino not in nombres, f"«{termino}» está en {c.id} y en {nombres[termino]}"
            nombres[termino] = c.id
        assert set(c.depende_de) <= set(contratos)
