"""Archivos de prueba, creados en el momento."""

import io
from collections.abc import Sequence

import docx
from PIL import Image, ImageDraw
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

NORMA = [
    [
        "TÍTULO I",
        "DISPOSICIONES GENERALES",
        "Artículo 1. Objeto",
        "La presente directiva regula el acompañamiento pedagógico en los centros de educación",
        "básica alternativa de la jurisdicción.",
        "Lima, 12 de mayo de 2026",
    ],
    [
        "Artículo 2. Plazo para el informe",
        "La persona que monitorea entrega su informe dentro de los diez días hábiles posteriores a",
        "la visita, según la Resolución 145-2026-UGEL03.",
        "Artículo 3. Seguimiento",
        "El expediente MPT2026-EXT-55 registra las observaciones de la docente con DNI 12345678.",
    ],
    [
        "Artículo 4. Equipos",
        "Cada centro mantiene operativas las computadoras de su laboratorio durante el año escolar.",
    ],
]


def imagen(texto: str = "") -> bytes:
    lienzo = Image.new("RGB", (600, 800), "white")
    ImageDraw.Draw(lienzo).text((40, 40), texto, fill="black")
    salida = io.BytesIO()
    lienzo.save(salida, "PNG")
    return salida.getvalue()


def pdf(paginas: Sequence[Sequence[str] | None], encabezado: str | None = None, clave: str | None = None) -> bytes:
    """Una página por elemento; `None` es una página escaneada, solo con imagen."""
    salida = io.BytesIO()
    lienzo = Canvas(salida, pagesize=A4, encrypt=clave)
    for numero, lineas in enumerate(paginas, 1):
        if lineas is None:
            lienzo.drawImage(ImageReader(io.BytesIO(imagen("escaneado"))), 0, 0, 500, 700)
        else:
            if encabezado:
                lienzo.drawString(60, 810, f"{encabezado} {numero}")
            for i, linea in enumerate(lineas):
                lienzo.drawString(60, 770 - i * 18, linea)
        lienzo.showPage()
    lienzo.save()
    return salida.getvalue()


def word() -> bytes:
    documento = docx.Document()
    documento.add_heading("Guía de visita", level=1)
    documento.add_paragraph("Antes de la visita se revisa la ficha anterior.")
    tabla = documento.add_table(rows=2, cols=2)
    for celda, texto in zip([c for f in tabla.rows for c in f.cells], ["Nivel", "Rango", "IV", "3.5 a 4"], strict=True):
        celda.text = texto
    documento.add_paragraph("Después de la tabla.")
    salida = io.BytesIO()
    documento.save(salida)
    return salida.getvalue()
