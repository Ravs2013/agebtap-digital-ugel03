const FECHA_LIMA = new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Lima', year: 'numeric', month: '2-digit', day: '2-digit' });

/** Fecha de hoy en Lima, como YYYY-MM-DD. `toISOString()` da la fecha UTC, que desde las 19:00 ya es la de mañana. */
export function hoyISO(ahora = new Date()) {
  return FECHA_LIMA.format(ahora);
}

/** Convierte YYYY-MM-DD en un Date del mismo día local. `new Date('2026-11-01')` es medianoche UTC: en Lima, 31 de octubre. */
export function fechaLocal(valor) {
  return new Date(/^\d{4}-\d{2}-\d{2}$/.test(valor) ? `${valor}T12:00:00` : valor);
}
