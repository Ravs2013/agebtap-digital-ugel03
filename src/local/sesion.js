/* Los cambios se guardan en sessionStorage: sobreviven a una recarga y se borran al cerrar la pestaña. */
const PREFIJO = 'planificador-local:';

export function leerSesion(clave) {
  try {
    return JSON.parse(sessionStorage.getItem(PREFIJO + clave));
  } catch {
    return null;
  }
}

export function guardarSesion(clave, valor) {
  try {
    sessionStorage.setItem(PREFIJO + clave, JSON.stringify(valor));
  } catch {
    // Sin almacenamiento disponible, la aplicación sigue funcionando en memoria.
  }
}
