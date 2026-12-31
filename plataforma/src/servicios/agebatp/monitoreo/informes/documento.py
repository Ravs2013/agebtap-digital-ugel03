"""Informe en Word, con el formato que usa el área."""

import io
from collections.abc import Mapping, Sequence
from datetime import date
from typing import Any, Final

import docx
from docx.document import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

from agebatp.monitoreo.informes.redaccion import MESES

TIPO: Final = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
_AREA: Final = "Área de Gestión de la Educación Básica Alternativa y Técnico Productiva (AGEBATP)"
_CONFORMIDAD: Final = (
    "Con la conformidad del funcionario que suscribe remítase el presente Informe y su anexo a la Jefatura para su "
    "trámite correspondiente."
)


def _textos(valor: Any) -> list[str]:
    elementos: Sequence[Any] = valor if isinstance(valor, list) else [valor]
    return [e.strip() for e in elementos if isinstance(e, str) and e.strip()]


def _parrafo(documento: Document, texto: str, *, negrita: bool = False, centrado: bool = False) -> None:
    parrafo = documento.add_paragraph()
    parrafo.alignment = WD_ALIGN_PARAGRAPH.CENTER if centrado else WD_ALIGN_PARAGRAPH.JUSTIFY
    parrafo.add_run(texto).bold = negrita


def _numerados(documento: Document, seccion: int, textos: Sequence[str]) -> None:
    for i, texto in enumerate(textos, 1):
        parrafo = documento.add_paragraph()
        parrafo.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        parrafo.paragraph_format.left_indent = Cm(1.25)
        parrafo.paragraph_format.first_line_indent = Cm(-1.25)
        parrafo.paragraph_format.tab_stops.add_tab_stop(Cm(1.25))
        parrafo.add_run(f"{seccion}.{i}\t").bold = True
        parrafo.add_run(texto)


def _firma(documento: Document, nombre: str, cargo: str) -> None:
    for texto in ("\n\n" + "_" * 40, nombre, cargo):
        _parrafo(documento, texto, centrado=True, negrita=texto == nombre)


def generar_word(datos: Mapping[str, Any], hoy: date) -> bytes:
    """Usa el informe tal como quedó después de la revisión de la persona."""
    informe: Mapping[str, Any] = datos["informe"]
    documento = docx.Document()
    seccion = documento.sections[0]
    seccion.page_width, seccion.page_height = Cm(21), Cm(29.7)
    seccion.left_margin = seccion.right_margin = Cm(2.5)
    seccion.top_margin = seccion.bottom_margin = Cm(2.5)
    estilo = documento.styles["Normal"]
    estilo.font.name, estilo.font.size = "Arial", Pt(10.5)
    estilo.element.rPr.rFonts.set(qn("w:eastAsia"), "Arial")
    estilo.paragraph_format.space_after = Pt(6)

    remitente = (str(datos.get("especialistaNombre") or ""), str(datos.get("especialistaCargo") or ""))
    jefatura = (str(datos.get("jefaturaNombre") or ""), str(datos.get("jefaturaCargo") or ""))
    numero = str(informe.get("numero") or "").strip() or "____"
    _parrafo(
        documento, f"INFORME N.° {numero}-{hoy.year}-MINEDU/VMGI-DRELM-UGEL03/DIR-AGEBATP", negrita=True, centrado=True
    )
    cabecera = documento.add_table(rows=0, cols=2)
    for etiqueta, valor in (
        ("A", "\n".join(p for p in jefatura if p)),
        ("De", "\n".join(p for p in remitente if p)),
        ("Asunto", str(informe.get("asunto") or "")),
        ("Referencia", str(informe.get("referencia") or "")),
        ("Fecha", f"Lima, {hoy.day} de {MESES[hoy.month - 1]} de {hoy.year}"),
    ):
        celdas = cabecera.add_row().cells
        celdas[0].width, celdas[1].width = Cm(3), Cm(13)
        celdas[0].paragraphs[0].add_run(etiqueta).bold = True
        celdas[1].paragraphs[0].add_run(f": {valor}")
    _parrafo(
        documento,
        f"\nTengo a bien dirigirme a su despacho, para hacer de su conocimiento las acciones realizadas como "
        f"especialista del {_AREA}.",
    )
    for orden, (titulo, campo) in enumerate((("I. ANTECEDENTES", "antecedentes"), ("II. ANÁLISIS", "analisis")), 1):
        _parrafo(documento, titulo, negrita=True)
        _numerados(documento, orden, _textos(informe.get(campo)))
    _parrafo(documento, "III. CONCLUSIONES", negrita=True)
    _numerados(documento, 3, _textos(informe.get("conclusiones")))
    if filas := [f for f in informe.get("conclusionesTabla") or [] if isinstance(f, dict)]:
        tabla = documento.add_table(rows=1, cols=4)
        tabla.style = "Table Grid"
        titulos = ("N°", "Docente", "Nudos críticos identificados", "Alternativas de solución propuestas")
        for celda, titulo in zip(tabla.rows[0].cells, titulos, strict=True):
            celda.paragraphs[0].add_run(titulo).bold = True
        for i, fila in enumerate(filas, 1):
            valores = (str(i), *(str(fila.get(c) or "") for c in ("docente", "nudoCritico", "alternativa")))
            for celda, valor in zip(tabla.add_row().cells, valores, strict=True):
                celda.text = valor
        for fila_word in tabla.rows:
            for celda, ancho in zip(fila_word.cells, (1, 3.5, 5.75, 5.75), strict=True):
                celda.width = Cm(ancho)
        documento.add_paragraph()
    _parrafo(documento, "IV. RECOMENDACIONES", negrita=True)
    _numerados(documento, 4, _textos(informe.get("recomendaciones")))
    _parrafo(documento, "Atentamente,")
    _firma(documento, *remitente)
    _parrafo(documento, f"\n{_CONFORMIDAD}")
    _firma(documento, *jefatura)
    salida = io.BytesIO()
    documento.save(salida)
    return salida.getvalue()
