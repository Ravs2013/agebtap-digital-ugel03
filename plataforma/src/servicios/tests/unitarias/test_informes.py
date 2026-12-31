"""Informes de monitoreo: qué se comprueba de las fichas y qué puede escribir el modelo."""

import io
import json
from datetime import date

import docx
import pytest

from agebatp.consulta import Modelo
from agebatp.monitoreo.informes.documento import generar_word
from agebatp.monitoreo.informes.fichas import (
    CRITERIOS,
    FichaComprobada,
    FichaLeida,
    a_docente_web,
    comprobar_conjunto,
    comprobar_ficha,
)
from agebatp.monitoreo.informes.redaccion import (
    armar_informe,
    calcular_resultados,
    datos_para_redactar,
    interpretar,
    textos_de,
)

TEXTO = "CEBA Uno. Docente: Rosa Díaz Paz. DNI 12345678. Compromiso: elaborar preguntas abiertas en cada sesión."


def leida(niveles: tuple[int | None, ...] = (3, 2, 3, 4, 3), **cambios: object) -> FichaLeida:
    return FichaLeida.model_validate(
        {
            "institucion": "CEBA Uno",
            "docente": "Rosa Díaz Paz",
            "dni_docente": "12345678",
            "fecha": "10/05/2026",
            "criterios": [{"numero": i, "nivel": n, "evidencias": f"e{i}"} for i, n in enumerate(niveles, 1)],
            "compromisos": [
                {
                    "desempeno_por_mejorar": "Rosa Díaz Paz formula preguntas cerradas",
                    "compromiso": "Elaborar preguntas abiertas en cada sesión",
                }
            ],
            **cambios,
        }
    )


def ficha(**cambios: object) -> FichaComprobada:
    return comprobar_ficha("a.pdf", leida(**cambios), TEXTO, hay_texto=True)[0]  # type: ignore[arg-type]


def test_una_ficha_clara_no_tiene_observaciones() -> None:
    comprobada, observaciones = comprobar_ficha("a.pdf", leida(), TEXTO, hay_texto=True)
    assert observaciones == []
    assert (comprobada.promedio, comprobada.nivel) == (3.0, "III")


@pytest.mark.parametrize(
    ("cambios", "campo"),
    [
        ({"docente": "Otra Persona"}, "docente"),
        ({"institucion": None}, "institución"),
        ({"dni_docente": "1234"}, "DNI"),
        ({"dni_docente": "87654321"}, "DNI"),
        ({"fecha": "10/05/2999"}, "fecha"),
        ({"fecha": "ayer"}, "fecha"),
        ({"estudiantes_matriculados": 10, "estudiantes_asistentes": 12}, "estudiantes"),
        ({"compromisos": [{"compromiso": "Comprar proyectores multimedia nuevos"}]}, "compromiso 1"),
    ],
)
def test_lo_dudoso_se_senala(cambios: dict[str, object], campo: str) -> None:
    _, observaciones = comprobar_ficha("a.pdf", leida(**cambios), TEXTO, hay_texto=True)  # type: ignore[arg-type]
    assert [o.campo for o in observaciones] == [campo]


def test_sin_todos_los_niveles_no_hay_promedio() -> None:
    comprobada, observaciones = comprobar_ficha("a.pdf", leida((3, None, 7, 4, 3)), TEXTO, hay_texto=True)
    assert (comprobada.promedio, comprobada.nivel, comprobada.completa) == (None, None, False)
    assert "2, 3" in observaciones[0].detalle


def test_un_informe_es_de_una_institucion() -> None:
    otra = ficha(institucion="CEBA Dos")
    campos = [o.campo for o in comprobar_conjunto([ficha(), otra])]
    assert campos == ["institución", "docente"]


def test_el_modelo_no_recibe_nombres_ni_dni() -> None:
    datos = datos_para_redactar([ficha()], "EBA")
    assert not [x for x in ("Rosa", "Díaz", "12345678", "CEBA Uno") if x in datos]
    assert "Docente 1 formula preguntas cerradas" in datos


BUENA = {
    "analisis": ["El Docente 1 muestra fortalezas en el clima del aula."],
    "conclusiones": [
        {
            "docente": "Docente 1",
            "nudo_critico": "Predominan las preguntas cerradas.",
            "alternativa": "Planificar preguntas abiertas.",
        }
    ],
    "recomendaciones": ["Acompañar al Docente 1 en su planificación.", "Dar seguimiento a los compromisos."],
}


class Redactor:
    def __init__(self, *textos: object) -> None:
        self.textos = [t if isinstance(t, str) else json.dumps(t) for t in textos]
        self.pedidos: list[str] = []

    async def redactar(self, instrucciones: str, datos: str, esquema: type[Modelo]) -> str:
        self.pedidos.append(datos)
        return self.textos.pop(0)


async def test_un_borrador_con_datos_inventados_se_rehace() -> None:
    redactor = Redactor(
        BUENA | {"analisis": ["Según la Resolución 145-2026, el 87 % mejoró."]}, BUENA | {"conclusiones": []}, BUENA
    )
    interpretacion, redactada = await interpretar(redactor, [ficha()], "EBA")
    assert redactada
    assert interpretacion.analisis == BUENA["analisis"]
    assert "No cites normas" in redactor.pedidos[1]
    assert "87" in redactor.pedidos[1]
    assert "Docente 1" in redactor.pedidos[2]


async def test_sin_un_borrador_valido_queda_lo_que_dice_la_ficha() -> None:
    interpretacion, redactada = await interpretar(Redactor("no es json", "{}", "[]"), [ficha()], "EBA")
    assert not redactada
    assert "preguntas cerradas" in interpretacion.conclusiones[0].nudo_critico


async def test_el_informe_lleva_las_cifras_calculadas_y_los_nombres() -> None:
    fichas = [ficha(), ficha(docente="Luis Prado", niveles=(2, 2, 2, 2, 2))]
    resultados = calcular_resultados(fichas, "EBA")
    assert (resultados.promedio, resultados.por_debajo, resultados.nivel) == (2.5, 1, "III")
    interpretacion, _ = await interpretar(Redactor("{}", "{}", "{}"), fichas, "EBA")
    informe, oficio = armar_informe(fichas, "EBA", interpretacion, textos_de(2026), "CEBA")
    completo = " ".join(informe["analisis"])
    assert "2.50" in completo
    assert "1 de 2" in completo
    assert [c["docente"] for c in informe["conclusionesTabla"]] == ["Rosa Díaz Paz", "Luis Prado"]
    assert oficio["asunto"].startswith("RECOMENDACIÓN")
    assert textos_de(1999) is None

    datos = {
        "informe": informe,
        "especialistaNombre": "Ana Personal",
        "especialistaCargo": "Especialista",
        "jefaturaNombre": "Julia Jefa",
    }
    word = docx.Document(io.BytesIO(generar_word(datos, date(2026, 6, 1))))
    escrito = "\n".join(p.text for p in word.paragraphs)
    assert "INFORME N.° ____-2026" in escrito
    assert "firmado digitalmente" not in escrito.lower()
    assert "Lima, 1 de junio de 2026" in word.tables[0].cell(4, 1).text
    assert word.tables[1].cell(1, 1).text == "Rosa Díaz Paz"


async def test_un_buen_resultado_se_felicita() -> None:
    fichas = [ficha(niveles=(4, 4, 4, 4, 4), compromisos=[])]
    interpretacion, _ = await interpretar(Redactor("{}", "{}", "{}"), fichas, "ETP")
    _, oficio = armar_informe(fichas, "ETP", interpretacion, None, "CETPRO")
    assert oficio["asunto"].startswith("FELICITACIÓN")


def test_la_ficha_toma_la_forma_que_edita_la_web() -> None:
    eba = a_docente_web(ficha(), "EBA")
    assert eba["ficha"]["instrumento1"]["criterios"][1]["nivel"] == 2
    assert eba["nivelGeneralLabel"] == "NIVEL III"
    etp = a_docente_web(ficha(), "ETP")
    assert [r["titulo"] for r in etp["ficha"]["rubricasETP"]] == list(CRITERIOS["ETP"])
    assert etp["ficha"]["datosGeneralesCETPRO"]["docenteDNI"] == "12345678"
