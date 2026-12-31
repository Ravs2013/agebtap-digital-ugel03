/* Sustituto de `firebase/storage`: el archivo solo vive en la pestaña abierta. */
const archivos = new Map();

export const getStorage = () => ({});
export const ref = (_storage, ruta) => ({ ruta });

export async function uploadBytes(destino, blob) {
  archivos.set(destino.ruta, URL.createObjectURL(blob));
  return { ref: destino };
}

export const getDownloadURL = async ({ ruta }) => archivos.get(ruta);
