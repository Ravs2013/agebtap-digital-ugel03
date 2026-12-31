"""Extracción, división en fragmentos y traducción de lo que responden los servicios de Google."""

import io
from datetime import date
from types import SimpleNamespace
from typing import Any

import pytest
from google.cloud import documentai
from PIL import Image

from agebatp.documentos import google as nube
from agebatp.documentos.busqueda import citar, codigos_de, fundir
from agebatp.documentos.extraccion import (
    ArchivoNoAdmitido,
    Bloque,
    bloques_de_lineas,
    expedientes_citados,
    extraer,
    fecha_del_documento,
)
from agebatp.documentos.fragmentos import TAMANO, fragmentar
from agebatp.documentos.ingesta import bloques_de_informe
from agebatp.privacidad import ocultar_dni_sueltos
from tests.archivos import NORMA, imagen, pdf, word
from tests.integracion.modelos import LectorDePrueba


async def test_pdf_con_texto_no_gasta_lector_optico() -> None:
    lector = LectorDePrueba([])
    extraccion = await extraer("norma.pdf", pdf(NORMA, encabezado="UGEL 03 - Página"), lector)
    assert lector.pedidos == [] and extraccion.paginas == 3 and extraccion.avisos == []
    textos = [b.texto for b in extraccion.bloques]
    assert not any("Página" in t for t in textos)  # el encabezado repetido se descarta
    assert Bloque("titulo", "Artículo 2. Plazo para el informe", 2) in extraccion.bloques
    # Las líneas cortadas vuelven a ser un párrafo.
    assert any(t.startswith("La presente directiva") and t.endswith("jurisdicción.") for t in textos)


async def test_solo_las_paginas_escaneadas_pasan_por_el_lector() -> None:
    lector = LectorDePrueba([f"Texto leído de la hoja {n}" for n in range(1, 18)])
    paginas: list[Any] = [NORMA[0], *[None] * 17, NORMA[2]]
    extraccion = await extraer("mixto.pdf", pdf(paginas), lector)
    assert lector.pedidos == [15, 2]  # el servicio admite 15 páginas por pedido
    assert extraccion.paginas_ocr == 17
    leidos = [(b.pagina, b.texto) for b in extraccion.bloques if "hoja" in b.texto]
    assert leidos[0] == (2, "Texto leído de la hoja 1") and leidos[-1] == (18, "Texto leído de la hoja 17")
    assert [b.pagina for b in extraccion.bloques] == sorted(b.pagina or 0 for b in extraccion.bloques)


async def test_lo_que_no_se_pudo_leer_se_avisa() -> None:
    extraccion = await extraer("x.pdf", pdf([NORMA[0], None, None]), LectorDePrueba(["Solo la segunda se entiende"]))
    assert extraccion.paginas_ocr == 1 and "páginas 3" in extraccion.avisos[0]
    sin_lector = await extraer("x.pdf", pdf([NORMA[0], None]), None)
    assert "sin leer" in sin_lector.avisos[0]


async def test_word_conserva_el_orden_y_las_tablas() -> None:
    extraccion = await extraer("guia.DOCX", word(), None)
    assert [b.tipo for b in extraccion.bloques] == ["titulo", "texto", "tabla", "texto"]
    assert extraccion.bloques[2].texto == "Nivel | Rango\nIV | 3.5 a 4"


async def test_imagenes_y_tiff_de_varias_hojas() -> None:
    lector = LectorDePrueba(["Uno", "Dos", "Tres"])
    assert (await extraer("foto.png", imagen(), lector)).paginas == 1
    hojas = [Image.new("1", (300, 400), 1) for _ in range(2)]
    tiff = io.BytesIO()
    hojas[0].save(tiff, "TIFF", save_all=True, append_images=hojas[1:])
    assert (await extraer("fax.tif", tiff.getvalue(), lector)).paginas == 2
    assert lector.pedidos == [1, 2]


@pytest.mark.parametrize(
    ("nombre", "contenido", "motivo"),
    [
        ("viejo.doc", b"x", "PDF o DOCX"),
        ("sin_extension", b"x", "sin extensión"),
        ("vacio.pdf", b"", "vacío"),
        ("roto.pdf", b"esto no es un pdf", "dañado"),
        ("roto.docx", b"esto no es un word", "dañado"),
        ("rota.png", b"esto no es una imagen", "dañada"),
        ("clave.pdf", pdf(NORMA, clave="secreta"), "contraseña"),
        ("blanco.pdf", pdf([[]]), "No se encontró texto"),
    ],
)
async def test_archivos_que_no_se_admiten(nombre: str, contenido: bytes, motivo: str) -> None:
    with pytest.raises(ArchivoNoAdmitido, match=motivo):
        await extraer(nombre, contenido, None)


def test_datos_del_documento() -> None:
    assert fecha_del_documento("Lima, 31 de febrero de 2026. Breña, 2 de Septiembre del 2025") == date(2025, 9, 2)
    assert fecha_del_documento("sin fecha") is None
    assert expedientes_citados("Exp. mpt2026-ext-55 y MPT2026-EXT-55, RD 145-2026") == ["MPT2026-EXT-55"]


def test_oculta_dni_sin_borrar_otros_numeros() -> None:
    original = "Rosa Paz | 12345678 | 20260512 | MPT2026-EXT-12345678 | 987654321 | S/ 12345678.50 | DNI: 87654321"
    assert ocultar_dni_sueltos(original) == (
        "Rosa Paz | *****678 | 20260512 | MPT2026-EXT-12345678 | 987654321 | S/ 12345678.50 | DNI: *****321"
    )


def test_fragmentos_por_seccion() -> None:
    bloques = [b for n, lineas in enumerate(NORMA, 1) for b in bloques_de_lineas(lineas, n)]
    fragmentos = fragmentar(bloques)
    plazo = next(f for f in fragmentos if "diez días" in f.texto)
    assert plazo.seccion and plazo.seccion.endswith("Artículo 2. Plazo para el informe")
    assert (plazo.pagina_inicio, plazo.pagina_fin) == (2, 2)
    assert "12345678" not in str(fragmentos)


def test_fragmentos_largos() -> None:
    frases = [f"Esta es la frase número {n} de un artículo muy largo." for n in range(200)]
    partes = fragmentar([Bloque("titulo", "Artículo 9"), Bloque("texto", " ".join(frases), 4)])
    assert len(partes) > 4 and all(len(p.texto) <= TAMANO + 250 for p in partes)
    assert all(any(f in p.texto for p in partes) for f in frases)  # no se pierde ni se parte ninguna frase
    assert partes[1].texto.split("\n")[0] in partes[0].texto  # la última frase da contexto a la parte siguiente
    tabla = "Distrito | Alumnos\n" + "\n".join(f"Distrito {n} | {n}" for n in range(300))
    de_tabla = fragmentar([Bloque("tabla", tabla, 1)])
    assert len(de_tabla) > 1 and all(p.texto.startswith("Distrito | Alumnos") for p in de_tabla)
    assert all(len(p.texto) <= TAMANO for p in fragmentar([Bloque("texto", "x" * 9_000)]))


def test_informe_sin_firmas_ni_dni() -> None:
    bloques = bloques_de_informe(
        {
            "informe": {
                "asunto": "Visita a CEBA Uno",
                "analisis": ["Se observó la sesión de la docente con DNI 12345678.", {"detalle": "Buen clima"}],
                "conclusionesTabla": [{"aspecto": "Planificación", "nivel": 3}],
                "firmaDataUrl": "data:image/png;base64,AAAA",
            }
        }
    )
    texto = " ".join(b.texto for b in bloques)
    assert "Planificación. 3" in texto and "Buen clima" in texto
    assert "12345678" not in texto and "base64" not in texto
    assert bloques_de_informe({"informe": None}) == []


def test_codigos_y_fusion() -> None:
    assert codigos_de("¿Qué dice la RM 145-2026-UGEL03 sobre los 30 días?") == ["%145-2026-UGEL03%"]
    assert codigos_de("nivel 100%_2026") == ["%2026%"] or codigos_de("sin números") == []
    assert fundir([[1, 2, 3], [3, 1], [9]])[0] == 1
    assert citar("Directiva 5", "Artículo 2", 2, 3) == "Directiva 5, Artículo 2, pp. 2-3"
    assert citar("Guía", None, None, None) == "Guía"


def test_respuesta_de_document_ai() -> None:
    def parrafo(texto: str, tipo: str = "paragraph", **mas: Any) -> dict[str, Any]:
        return {"text_block": {"text": texto, "type_": tipo, **mas}, "page_span": {"page_start": 2, "page_end": 2}}

    documento = documentai.Document(
        document_layout={
            "blocks": [
                parrafo("UGEL 03", "header"),
                parrafo("Artículo 1", "heading-1", blocks=[parrafo("Texto del  artículo")]),
                {
                    "table_block": {
                        "caption": "Niveles",
                        "header_rows": [{"cells": [{"blocks": [parrafo("Nivel")]}, {"blocks": [parrafo("Rango")]}]}],
                        "body_rows": [{"cells": [{"blocks": [parrafo("IV")]}, {"blocks": []}]}],
                    },
                    "page_span": {"page_start": 3},
                },
                {
                    "list_block": {"list_entries": [{"blocks": [parrafo("Primer punto")]}]},
                    "page_span": {"page_start": 3},
                },
            ]
        }
    )
    assert nube.bloques_de_documento(documento.document_layout.blocks) == [
        Bloque("titulo", "Artículo 1", 2),
        Bloque("texto", "Texto del artículo", 2),
        Bloque("texto", "Niveles", 3),
        Bloque("tabla", "Nivel | Rango\nIV | ", 3),
        Bloque("texto", "- Primer punto", 3),
    ]


async def test_un_vector_por_texto() -> None:
    """El modelo junta en un vector lo que recibe en una misma llamada, así que cada texto va aparte."""
    recibidos: list[Any] = []

    async def embed_content(*, model: str, contents: Any, config: Any) -> Any:
        recibidos.append(contents.parts[0].text)
        assert (model, config.output_dimensionality) == ("gemini-embedding-2", 1_536)
        return SimpleNamespace(embeddings=[SimpleNamespace(values=[float(len(recibidos))] * 1_536)])

    vectores = nube.VectoresGemini(SimpleNamespace(modelo_vectores="gemini-embedding-2"))  # type: ignore[arg-type]
    vectores._abierto = SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(embed_content=embed_content)))  # type: ignore[assignment]
    assert [v[0] for v in await vectores.de_documentos([("Guía", "uno"), ("Guía", "dos")])] == [1.0, 2.0]
    await vectores.de_consulta("¿qué plazo hay?")
    assert recibidos == [
        "title: Guía | text: uno",
        "title: Guía | text: dos",
        "task: search result | query: ¿qué plazo hay?",
    ]


async def test_puntajes_en_el_orden_pedido(monkeypatch: pytest.MonkeyPatch) -> None:
    ordenador = nube.OrdenadorGoogle("proyecto", "modelo")
    pedidos: list[dict[str, Any]] = []

    def pedir(cuerpo: dict[str, Any]) -> dict[str, Any]:
        pedidos.append(cuerpo)
        return {"records": [{"id": "1", "score": 0.9}, {"id": "0", "score": 0.1}]}

    monkeypatch.setattr(ordenador, "_pedir", pedir)
    assert await ordenador.puntuar("plazo", [("A", "a"), ("B", "b"), ("C", "c")]) == [0.1, 0.9, 0.0]
    assert pedidos[0]["records"][1] == {"id": "1", "title": "B", "content": "b"}
