/** Convierte una respuesta de la encuesta de satisfacción en su valor de 1 (totalmente en desacuerdo) a 4 (totalmente de acuerdo). */
export function valorDeRespuesta(respuesta) {
  if (respuesta === undefined || respuesta === null) return null;
  const texto = String(respuesta).toLowerCase().trim();
  if (/^[1-4]/.test(texto)) return Number(texto[0]);
  const total = texto.includes('totalmente');
  if (texto.includes('en desacuerdo')) return total ? 1 : 2;
  if (texto.includes('de acuerdo')) return total ? 4 : 3;
  return null;
}
