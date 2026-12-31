const MESES = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"];

const MAXIMO_MB = 7;
// Base64 ocupa cuatro caracteres por cada tres bytes. Una llamada admite 10 MB en total.
const MAXIMO_BASE64 = Math.ceil((MAXIMO_MB * 1024 * 1024) / 3) * 4;

const esTexto = (valor) => typeof valor === "string" && valor.trim() !== "";

/** Devuelve el motivo por el que la solicitud no es válida, o `null` si lo es. */
function validarSolicitud({ actividadNombre, fecha, base64, filename }) {
  if (![actividadNombre, fecha, base64, filename].every(esTexto)) return "Faltan datos de la evidencia.";
  if (!/^\d{4}-(0[1-9]|1[0-2])-\d{2}$/.test(fecha)) return "La fecha de la actividad no es válida.";
  if (base64.length > MAXIMO_BASE64) return `El archivo supera el máximo de ${MAXIMO_MB} MB.`;
  return null;
}

function rutaDeEvidencia(actividadNombre, fecha) {
  const [anio, mes] = fecha.split("-");
  const carpeta = actividadNombre.replace(/[^\p{L}\p{N} ]/gu, "").trim().slice(0, 120) || "Sin nombre";
  return ["EVIDENCIAS-ACTIVIDADES", anio, MESES[Number(mes) - 1], carpeta];
}

/** Quita rutas y caracteres de control del nombre del archivo. */
function nombreSeguro(filename) {
  return filename.replace(/[\\/\p{Cc}]/gu, "_").trim().slice(-150);
}

module.exports = { nombreSeguro, rutaDeEvidencia, validarSolicitud };
