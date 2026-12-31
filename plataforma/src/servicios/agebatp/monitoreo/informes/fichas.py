"""Una ficha leída de un archivo, y las reglas que la comprueban. Las cifras salen de aquí, no del modelo."""

import re
from collections.abc import Sequence
from datetime import date
from typing import Annotated, Any, Final

from pydantic import Field

from agebatp.consulta import Modelo
from agebatp.monitoreo.fichas import Programa, nivel_de
from agebatp.privacidad import normalizar
from agebatp.tiempo import hoy_lima, leer_fecha

CRITERIOS: Final[dict[Programa, tuple[str, ...]]] = {
    "EBA": (
        "Involucra activamente a los estudiantes en el proceso de aprendizaje",
        "Promueve el razonamiento, la creatividad y/o el pensamiento crítico",
        "Evalúa el progreso de los aprendizajes para retroalimentar a los estudiantes y adecuar su enseñanza",
        "Propicia un ambiente de respeto y proximidad",
        "Regula positivamente la conducta de los estudiantes",
    ),
    "ETP": (
        "Planifica la sesión de aprendizaje",
        "Promueve el involucramiento de los estudiantes en el proceso de aprendizaje",
        "Promueve el dominio de procedimientos y técnicas",
        "Acompaña el proceso de aprendizaje de los estudiantes",
        "Promueve un clima propicio para el aprendizaje",
    ),
}
NIVEL_ESPERADO: Final = 3

type Texto = Annotated[str | None, Field(description="Tal como está escrito; vacío si no aparece o no se lee")]


class CriterioLeido(Modelo):
    numero: Annotated[int, Field(description="Del 1 al 5, en el orden de la ficha")]
    nivel: Annotated[int | None, Field(description="Nivel marcado: 1, 2, 3 o 4. Vacío si no hay una marca clara")]
    evidencias: Texto = None


class CompromisoLeido(Modelo):
    desempeno_por_mejorar: Texto = None
    compromiso: Texto = None


class FichaLeida(Modelo):
    """Lo que está escrito en una ficha de monitoreo a un docente."""

    institucion: Texto = None
    codigo_modular: Texto = None
    docente: Texto = None
    dni_docente: Texto = None
    monitor: Texto = None
    fecha: Annotated[str | None, Field(description="Fecha de la observación, como DD/MM/AAAA")] = None
    hora_inicio: Texto = None
    hora_fin: Texto = None
    area_o_especialidad: Texto = None
    grado_o_ciclo: Texto = None
    seccion_o_turno: Texto = None
    unidad_o_actividad: Texto = None
    estudiantes_matriculados: int | None = None
    estudiantes_asistentes: int | None = None
    tiene_plan_de_estudios: bool | None = None
    tiene_unidad_didactica: bool | None = None
    tiene_sesion: bool | None = None
    tiene_silabo: bool | None = None
    criterios: list[CriterioLeido] = Field(default_factory=list)
    compromisos: list[CompromisoLeido] = Field(default_factory=list)
    observaciones: Texto = None


class Observacion(Modelo):
    """Algo que la persona debe revisar en la ficha original."""

    archivo: str
    campo: str
    detalle: str


class FichaComprobada(Modelo):
    archivo: str
    datos: FichaLeida
    fecha: date | None
    niveles: Annotated[tuple[int | None, ...], Field(description="Uno por criterio, en orden")]
    promedio: float | None
    nivel: str | None

    @property
    def completa(self) -> bool:
        return all(n is not None for n in self.niveles)

    @property
    def compromisos(self) -> list[CompromisoLeido]:
        return [c for c in self.datos.compromisos if c.compromiso or c.desempeno_por_mejorar]


def _aparece(valor: str, texto: str) -> bool:
    """Compara sin tildes, espacios ni signos: el lector óptico los pierde con facilidad."""

    def compacto(original: str) -> str:
        return re.sub(r"[^a-z0-9]", "", normalizar(original))

    return compacto(valor) in compacto(texto)


def comprobar_ficha(
    archivo: str, leida: FichaLeida, texto: str, *, hay_texto: bool
) -> tuple[FichaComprobada, list[Observacion]]:
    """Valida lo que leyó el modelo y lo contrasta con el texto que se extrajo aparte del mismo archivo."""
    observaciones: list[Observacion] = []

    def observar(campo: str, detalle: str) -> None:
        observaciones.append(Observacion(archivo=archivo, campo=campo, detalle=detalle))

    marcados = {c.numero: c.nivel for c in leida.criterios}
    niveles = tuple(n if (n := marcados.get(i)) in {1, 2, 3, 4} else None for i in range(1, 6))
    if faltan := [str(i) for i, n in enumerate(niveles, 1) if n is None]:
        observar("criterios", f"No se lee el nivel marcado en el criterio {', '.join(faltan)}.")
    notas = [n for n in niveles if n is not None]
    promedio = round(sum(notas) / len(notas), 2) if len(notas) == len(niveles) else None

    for campo, valor in (("docente", leida.docente), ("institución", leida.institucion)):
        if not valor:
            observar(campo, "No aparece en la ficha.")
        elif hay_texto and not _aparece(valor, texto):
            observar(campo, f"Se leyó «{valor}», pero no coincide con el texto del archivo.")
    if leida.dni_docente and not re.fullmatch(r"\d{8}", leida.dni_docente):
        observar("DNI", "No tiene 8 cifras.")
    elif leida.dni_docente and hay_texto and not _aparece(leida.dni_docente, texto):
        observar("DNI", "No coincide con el texto del archivo.")
    fecha = leer_fecha(leida.fecha)
    if fecha is None:
        observar("fecha", "No se lee la fecha de la observación.")
    elif fecha > hoy_lima():
        observar("fecha", f"Es posterior a hoy: {fecha:%d/%m/%Y}.")
        fecha = None
    matriculados, asistentes = leida.estudiantes_matriculados, leida.estudiantes_asistentes
    if matriculados is not None and asistentes is not None and asistentes > matriculados:
        observar("estudiantes", f"Hay más asistentes ({asistentes}) que matriculados ({matriculados}).")
    if hay_texto:
        for numero, compromiso in enumerate(leida.compromisos, 1):
            if compromiso.compromiso and not _parecido(compromiso.compromiso, texto):
                observar(f"compromiso {numero}", "Su texto no coincide con el del archivo.")
    ficha = FichaComprobada(
        archivo=archivo, datos=leida, fecha=fecha, niveles=niveles, promedio=promedio, nivel=nivel_de(promedio)
    )
    return ficha, observaciones


def _parecido(escrito: str, texto: str) -> bool:
    palabras = {p for p in re.findall(r"[a-z0-9]+", normalizar(escrito)) if len(p) > 3}
    presentes = set(re.findall(r"[a-z0-9]+", normalizar(texto)))
    return not palabras or len(palabras & presentes) >= 0.6 * len(palabras)


def comprobar_conjunto(fichas: Sequence[FichaComprobada]) -> list[Observacion]:
    """Un informe es de una sola institución, con una ficha por docente."""
    observaciones = []
    nombres = {normalizar(f.datos.institucion): f.datos.institucion for f in fichas if f.datos.institucion}
    if len(nombres) > 1:
        observaciones.append(
            Observacion(archivo="todas", campo="institución", detalle=f"No coincide: {', '.join(nombres.values())}.")
        )
    vistos: dict[str, str] = {}
    for ficha in fichas:
        clave = normalizar(ficha.datos.docente or "")
        if clave and clave in vistos:
            observaciones.append(
                Observacion(archivo=ficha.archivo, campo="docente", detalle=f"Ya está en {vistos[clave]}.")
            )
        vistos.setdefault(clave, ficha.archivo)
    return observaciones


def a_docente_web(ficha: FichaComprobada, programa: Programa) -> dict[str, Any]:
    """La ficha con la forma que edita el asistente de informes de la web."""
    d = ficha.datos
    documentos = {
        "planEstudios": bool(d.tiene_plan_de_estudios),
        "unidadDidactica": bool(d.tiene_unidad_didactica),
        "sesionAprendizaje": bool(d.tiene_sesion),
        "silabo": bool(d.tiene_silabo),
    }
    fecha = ficha.fecha.isoformat() if ficha.fecha else ""
    compromisos = [
        {"desempenoPorMejorar": c.desempeno_por_mejorar or "", "compromisoMejora": c.compromiso or ""}
        for c in ficha.compromisos
    ]
    evidencias = {c.numero: c.evidencias or "" for c in d.criterios}
    contenido: dict[str, Any]
    if programa == "EBA":
        contenido = {
            "datosGenerales": {
                "institucionEducativa": d.institucion or "",
                "codigoModular": d.codigo_modular or "",
                "docenteObservado": d.docente or "",
                "grado": d.grado_o_ciclo or "",
                "seccion": d.seccion_o_turno or "",
                "areaCurricular": d.area_o_especialidad or "",
                "fecha": fecha,
                "horaInicio": d.hora_inicio or "",
                "horaFin": d.hora_fin or "",
                "estudiantesMatriculados": d.estudiantes_matriculados,
                "estudiantesAsistentes": d.estudiantes_asistentes,
                "nombreMonitor": d.monitor or "",
            },
            "instrumento1": {
                "criterios": [
                    {"titulo": titulo, "nivel": ficha.niveles[i], "conductasObservables": evidencias.get(i + 1, "")}
                    for i, titulo in enumerate(CRITERIOS["EBA"])
                ]
            },
        }
    else:
        contenido = {
            "datosGeneralesCETPRO": {
                "nombreCETPRO": d.institucion or "",
                "codigoModular": d.codigo_modular or "",
                "docenteNombre": d.docente or "",
                "docenteDNI": d.dni_docente or "",
                "monitorNombre": d.monitor or "",
            },
            "datosSesion": {
                "ciclo": d.grado_o_ciclo or "",
                "especialidad": d.area_o_especialidad or "",
                "nombreActividad": d.unidad_o_actividad or "",
                "turno": d.seccion_o_turno or "",
                "matriculados": d.estudiantes_matriculados,
                "presentes": d.estudiantes_asistentes,
                "fechaObservacion": fecha,
                "horaInicio": d.hora_inicio or "",
                "horaTermino": d.hora_fin or "",
            },
            "rubricasETP": [
                {"titulo": titulo, "nivel": ficha.niveles[i], "evidencias": evidencias.get(i + 1, "")}
                for i, titulo in enumerate(CRITERIOS["ETP"])
            ],
        }
    return {
        "nombre": d.docente or "",
        "dni": d.dni_docente or "",
        "documentosPedagogicos": documentos,
        "ficha": {
            **contenido,
            "documentosPedagogicos": documentos,
            "compromisosMejora": compromisos,
            "observacionesFicha": d.observaciones or "",
        },
        "compromisosMejora": compromisos,
        "promedioGeneral": ficha.promedio or 0,
        "nivelGeneralLabel": f"NIVEL {ficha.nivel}" if ficha.nivel else "",
    }
