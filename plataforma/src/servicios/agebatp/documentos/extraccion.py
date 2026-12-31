"""Texto de un archivo, en bloques con su página. Lo que está escaneado pasa por el lector óptico."""

import asyncio
import io
import re
import zipfile
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field, replace
from datetime import date
from pathlib import PurePath
from typing import Final, Literal, Protocol

import docx
from docx.table import Table
from PIL import Image, ImageOps, ImageSequence, UnidentifiedImageError
from pypdf import PageObject, PdfReader, PdfWriter
from pypdf.errors import PyPdfError

from agebatp.errores import ErrorNegocio

type TipoBloque = Literal["titulo", "texto", "tabla"]

TIPOS_ADMITIDOS: Final = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".txt": "text/plain",
    ".md": "text/markdown",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".tif": "image/tiff",
    ".tiff": "image/tiff",
}
TAMANO_MAXIMO: Final = 100 * 1024 * 1024
PAGINAS_MAXIMAS: Final = 500
PAGINAS_POR_LECTURA: Final = 15
_BYTES_POR_LECTURA: Final = 20 * 1024 * 1024
_DESCOMPRIMIDO_MAXIMO: Final = 300 * 1024 * 1024
_LETRAS_MINIMAS: Final = 40
_LADO_MAXIMO: Final = 3_500

_ENCABEZADO: Final = re.compile(
    r"^(T[IÍ]TULO|CAP[IÍ]TULO|SECCI[OÓ]N|SUBCAP[IÍ]TULO|ANEXO|ART[IÍ]CULO|DISPOSICI[OÓ]N(ES)?)\b.{0,150}$"
    r"|^([IVX]{1,5}|\d{1,2}(\.\d{1,2}){0,2})[.)]\s+[A-ZÁÉÍÓÚÑ][^.;]{2,110}$",
    re.IGNORECASE,
)
_NUMERADO: Final = re.compile(r"^([IVX]{1,5}|\d{1,2}(\.\d{1,2}){0,2})[.)]\s")
_FIN_DE_PARRAFO: Final = re.compile(r"[.:;!?]$")
_INICIO_DE_ELEMENTO: Final = re.compile(r"^([-•▪*]|\(?[a-z0-9]{1,3}[.)])\s")
_MESES: Final = (
    "enero febrero marzo abril mayo junio julio agosto setiembre octubre noviembre diciembre".split()  # noqa: SIM905
)
_FECHA: Final = re.compile(
    rf"\b(\d{{1,2}})\s+de\s+({'|'.join(_MESES)}|septiembre)\s+(?:de|del)\s+(\d{{4}})\b", re.IGNORECASE
)
_EXPEDIENTE: Final = re.compile(r"\b[A-Z]{2,6}\d{4}-[A-Z]{2,5}-\d{1,9}\b", re.IGNORECASE)


@dataclass(frozen=True)
class Bloque:
    tipo: TipoBloque
    texto: str
    pagina: int | None = None


@dataclass
class Extraccion:
    bloques: list[Bloque]
    paginas: int | None = None
    paginas_ocr: int = 0
    avisos: list[str] = field(default_factory=list)


class LectorOptico(Protocol):
    async def leer(self, pdf: bytes) -> list[Bloque]:
        """Bloques de un PDF de hasta 15 páginas, numeradas desde 1."""


class ArchivoNoAdmitido(ErrorNegocio):
    """El archivo no se puede leer, y volver a intentarlo no cambiará nada."""


def fecha_del_documento(texto: str) -> date | None:
    """Primera fecha escrita con el mes en letras, como «12 de mayo de 2026»."""
    for encontrado in _FECHA.finditer(texto):
        dia, mes, anio = encontrado.groups()
        try:
            return date(int(anio), _MESES.index(mes.lower().replace("septiembre", "setiembre")) + 1, int(dia))
        except ValueError:
            continue
    return None


def expedientes_citados(texto: str) -> list[str]:
    return sorted({e.upper() for e in _EXPEDIENTE.findall(texto)})


def _limpiar(linea: str) -> str:
    return " ".join(linea.replace("\x00", "").replace("\u00ad", "").split())


def _es_titulo(linea: str) -> bool:
    letras = [c for c in linea if c.isalpha()]
    if len(letras) < 3 or len(linea) > 160:
        return False
    en_mayusculas = all(c.isupper() for c in letras) and len(linea) <= 120 and not linea.endswith((".", ",", ";"))
    return bool(_ENCABEZADO.match(linea)) or (en_mayusculas and len(linea.split()) >= 2)


def bloques_de_lineas(lineas: Iterable[str], pagina: int | None) -> list[Bloque]:
    """Une las líneas cortadas de un párrafo y separa los títulos."""
    bloques: list[Bloque] = []
    parrafo: list[str] = []

    def cerrar() -> None:
        if parrafo:
            bloques.append(Bloque("texto", " ".join(parrafo), pagina))
            parrafo.clear()

    for original in lineas:
        linea = _limpiar(original)
        if not linea:
            cerrar()
        elif _es_titulo(linea):
            cerrar()
            bloques.append(Bloque("titulo", linea, pagina))
        else:
            if parrafo and (_INICIO_DE_ELEMENTO.match(linea) or _NUMERADO.match(linea)):
                cerrar()
            if parrafo and parrafo[-1].endswith("-") and linea[0].islower():
                parrafo[-1] = parrafo[-1][:-1] + linea
            else:
                parrafo.append(linea)
            if _FIN_DE_PARRAFO.search(linea) and len(linea) < 60:
                cerrar()
    cerrar()
    return bloques


def _repetidas(paginas: Sequence[list[str]]) -> set[str]:
    """Encabezados y pies: líneas de los bordes que se repiten en más de la mitad de las páginas."""
    if len(paginas) < 3:
        return set()
    cuenta = Counter(clave for lineas in paginas for clave in {_sin_numeros(x) for x in (*lineas[:2], *lineas[-2:])})
    return {clave for clave, veces in cuenta.items() if clave and veces > len(paginas) / 2}


def _sin_numeros(linea: str) -> str:
    return re.sub(r"\d+", "#", _limpiar(linea))


def _tiene_imagenes(pagina: PageObject) -> bool:
    try:
        recursos = pagina.get("/Resources")
        objetos = recursos.get_object().get("/XObject") if recursos is not None else None
        return bool(objetos and objetos.get_object())
    except (PyPdfError, AttributeError, KeyError):
        return True


def _es_legible(texto: str) -> bool:
    """Falso si casi no hay letras o si la fuente del PDF no se pudo traducir a texto."""
    visibles = [c for c in texto if not c.isspace()]
    letras = sum(c.isalnum() for c in visibles)
    raras = sum(c == "\ufffd" or not c.isprintable() for c in visibles) + 6 * len(re.findall(r"\(cid:\d+\)", texto))
    return letras >= _LETRAS_MINIMAS and letras > 0.5 * len(visibles) and raras < 0.05 * len(visibles)


def _abrir_pdf(contenido: bytes) -> PdfReader:
    try:
        lector = PdfReader(io.BytesIO(contenido))
        if lector.is_encrypted and not lector.decrypt(""):
            raise ArchivoNoAdmitido("El PDF pide una contraseña. Guárdalo sin ella y vuelve a dejarlo.")
        paginas = len(lector.pages)
    except (PyPdfError, ValueError, KeyError, RecursionError) as error:
        raise ArchivoNoAdmitido("El PDF está dañado y no se puede abrir.") from error
    if not paginas:
        raise ArchivoNoAdmitido("El PDF no tiene páginas.")
    if paginas > PAGINAS_MAXIMAS:
        raise ArchivoNoAdmitido(f"El PDF tiene {paginas} páginas; el máximo es {PAGINAS_MAXIMAS}. Divídelo.")
    return lector


def _separar(lector: PdfReader, paginas: Sequence[int]) -> bytes:
    escritor = PdfWriter()
    for numero in paginas:
        escritor.add_page(lector.pages[numero - 1])
    salida = io.BytesIO()
    escritor.write(salida)
    return salida.getvalue()


def _leer_pdf(contenido: bytes) -> tuple[PdfReader, list[list[str]], list[int]]:
    lector = _abrir_pdf(contenido)
    lineas: list[list[str]] = []
    por_leer: list[int] = []
    for numero, pagina in enumerate(lector.pages, 1):
        try:
            texto = pagina.extract_text() or ""
        except Exception:  # pypdf lanza errores muy distintos ante una página mal formada
            texto = ""
            por_leer.append(numero)
        else:
            if not _es_legible(texto) and (_tiene_imagenes(pagina) or texto.strip()):
                por_leer.append(numero)
        lineas.append(texto.splitlines())
    return lector, lineas, por_leer


async def _leer_escaneadas(
    lector: PdfReader, paginas: Sequence[int], optico: LectorOptico, bloques: dict[int, list[Bloque]]
) -> None:
    contenido = await asyncio.to_thread(_separar, lector, paginas)
    if len(contenido) > _BYTES_POR_LECTURA and len(paginas) > 1:
        mitad = len(paginas) // 2
        await _leer_escaneadas(lector, paginas[:mitad], optico, bloques)
        await _leer_escaneadas(lector, paginas[mitad:], optico, bloques)
        return
    for bloque in await optico.leer(contenido):
        numero = paginas[min(max(bloque.pagina or 1, 1), len(paginas)) - 1]
        bloques.setdefault(numero, []).append(replace(bloque, pagina=numero))


async def _extraer_pdf(contenido: bytes, optico: LectorOptico | None) -> Extraccion:
    lector, lineas, por_leer = await asyncio.to_thread(_leer_pdf, contenido)
    repetidas = _repetidas(lineas)
    bloques = {
        numero: bloques_de_lineas((x for x in pagina if _sin_numeros(x) not in repetidas), numero)
        for numero, pagina in enumerate(lineas, 1)
    }
    avisos: list[str] = []
    leidas = 0
    if por_leer and optico is None:
        avisos.append(f"{len(por_leer)} páginas escaneadas sin leer: falta configurar el lector óptico.")
    elif por_leer and optico is not None:
        for numero in por_leer:
            bloques[numero] = []
        for i in range(0, len(por_leer), PAGINAS_POR_LECTURA):
            await _leer_escaneadas(lector, por_leer[i : i + PAGINAS_POR_LECTURA], optico, bloques)
        vacias = [n for n in por_leer if not bloques[n]]
        leidas = len(por_leer) - len(vacias)
        if vacias:
            avisos.append(f"Sin texto reconocible en las páginas {', '.join(map(str, vacias[:20]))}.")
    return Extraccion([b for n in sorted(bloques) for b in bloques[n]], len(lineas), leidas, avisos)


def _tabla(tabla: Table) -> str:
    filas = []
    for fila in tabla.rows:
        celdas: list[str] = []
        previa = None
        for celda in fila.cells:
            if celda._tc is not previa:  # una celda combinada se repite en cada columna que ocupa
                celdas.append(_limpiar(celda.text))
            previa = celda._tc
        if any(celdas):
            filas.append(" | ".join(celdas))
    return "\n".join(filas)


def _extraer_docx(contenido: bytes) -> Extraccion:
    try:
        with zipfile.ZipFile(io.BytesIO(contenido)) as comprimido:
            if sum(i.file_size for i in comprimido.infolist()) > _DESCOMPRIMIDO_MAXIMO:
                raise ArchivoNoAdmitido("El documento de Word es demasiado grande.")
        documento = docx.Document(io.BytesIO(contenido))
    except (zipfile.BadZipFile, KeyError, ValueError) as error:
        raise ArchivoNoAdmitido("El documento de Word está dañado y no se puede abrir.") from error
    bloques: list[Bloque] = []
    for parte in documento.iter_inner_content():
        if isinstance(parte, Table):
            if texto := _tabla(parte):
                bloques.append(Bloque("tabla", texto))
        elif texto := _limpiar(parte.text):
            estilo = (parte.style.name or "").lower() if parte.style else ""
            titulo = estilo.startswith(("heading", "título", "titulo", "title")) or _es_titulo(texto)
            bloques.append(Bloque("titulo" if titulo else "texto", texto))
    return Extraccion(bloques)


def imagen_a_pdf(contenido: bytes) -> bytes:
    """El lector óptico no recibe imágenes sueltas: cada una, o cada hoja de un TIFF, pasa a ser una página."""
    try:
        with Image.open(io.BytesIO(contenido)) as imagen:
            hojas = []
            for cuadro in ImageSequence.Iterator(imagen):
                hoja = ImageOps.exif_transpose(cuadro).convert("RGB")
                hoja.thumbnail((_LADO_MAXIMO, _LADO_MAXIMO))
                hojas.append(hoja)
                if len(hojas) > PAGINAS_MAXIMAS:
                    raise ArchivoNoAdmitido(f"La imagen tiene más de {PAGINAS_MAXIMAS} hojas.")
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as error:
        raise ArchivoNoAdmitido("La imagen está dañada o es demasiado grande.") from error
    salida = io.BytesIO()
    hojas[0].save(salida, "PDF", save_all=True, append_images=hojas[1:], resolution=200)
    return salida.getvalue()


def _decodificar(contenido: bytes) -> str:
    try:
        return contenido.decode("utf-8-sig")
    except UnicodeDecodeError:
        return contenido.decode("cp1252", errors="replace")


async def extraer(nombre: str, contenido: bytes, optico: LectorOptico | None) -> Extraccion:
    extension = PurePath(nombre).suffix.lower()
    if extension not in TIPOS_ADMITIDOS:
        raise ArchivoNoAdmitido(
            f"No se leen archivos {extension or 'sin extensión'}. "
            "Guárdalo como PDF o DOCX. También se admiten imágenes y texto."
        )
    if not contenido:
        raise ArchivoNoAdmitido("El archivo está vacío.")
    if len(contenido) > TAMANO_MAXIMO:
        raise ArchivoNoAdmitido(f"El archivo pesa más de {TAMANO_MAXIMO // 1024 // 1024} MB.")
    match extension:
        case ".pdf":
            extraccion = await _extraer_pdf(contenido, optico)
        case ".docx":
            extraccion = await asyncio.to_thread(_extraer_docx, contenido)
        case ".txt" | ".md":
            extraccion = Extraccion(bloques_de_lineas(_decodificar(contenido).splitlines(), None))
        case _:
            extraccion = await _extraer_pdf(await asyncio.to_thread(imagen_a_pdf, contenido), optico)
    if not extraccion.bloques:
        raise ArchivoNoAdmitido(" ".join(["No se encontró texto en el archivo.", *extraccion.avisos]))
    return extraccion
