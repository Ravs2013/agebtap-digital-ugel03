/* Acumulado de producción por año.
   Cada año se guarda en monitoreoAcumulado/{año}. El documento "resumen" es el
   acumulado de 2026 previo a esta separación: se lee, pero ya no se modifica. */
const ANIO_RESUMEN = "2026";
const CAMPOS_SUMADOS = ["procesados", "informes", "oficios", "oficiosMultiples", "memorandums", "totalReal"];

const enCero = () => ({ procesados: 0, pendientes: 0, informes: 0, oficios: 0, oficiosMultiples: 0, memorandums: 0, totalReal: 0 });

/** Año al que pertenece una semana ISO: "2026-W53" → "2026". */
export function anioDeSemana(semana) {
  return String(semana || "").slice(0, 4);
}

/** Valores guardados de un año, a partir de los documentos de monitoreoAcumulado ({ id: values }). */
export function valoresDelAnio(guardados, anio) {
  return guardados[anio] || (anio === ANIO_RESUMEN ? guardados.resumen : null) || {};
}

/** Años con información, del más reciente al más antiguo; siempre incluye el año en curso. */
export function aniosConDatos(semanas, guardados, anioEnCurso) {
  const anios = new Set([anioEnCurso, ...semanas.map(anioDeSemana)]);
  Object.keys(guardados).forEach(id => anios.add(id === "resumen" ? ANIO_RESUMEN : id));
  return [...anios].filter(a => /^\d{4}$/.test(a)).sort().reverse();
}

/**
 * Suma las semanas de un año por persona. Los pendientes son los de la última semana
 * registrada, salvo que ese mismo año tenga un valor corregido a mano (pendientesManual).
 */
export function calcularAcumuladoAnual({ semanas, anio, idsPersonal, previos = {} }) {
  const acumulado = {};
  idsPersonal.forEach(id => { acumulado[id] = enCero(); });

  const delAnio = semanas
    .filter(s => anioDeSemana(s.semana) === anio)
    .sort((a, b) => a.semana.localeCompare(b.semana));

  delAnio.forEach(({ entries }) => entries.forEach(e => {
    acumulado[e.personId] ||= enCero();
    CAMPOS_SUMADOS.forEach(campo => { acumulado[e.personId][campo] += e[campo] || 0; });
  }));

  delAnio.at(-1)?.entries.forEach(e => { acumulado[e.personId].pendientes = e.pendientes || 0; });

  Object.entries(acumulado).forEach(([id, valores]) => {
    const manual = previos[id]?.pendientesManual;
    if (manual !== undefined) {
      valores.pendientes = manual;
      valores.pendientesManual = manual;
    }
  });
  return acumulado;
}
