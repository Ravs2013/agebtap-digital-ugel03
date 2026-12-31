/* ════════════════════════════════════════════════════════════════
   Archivos de actividades — AGEBATP UGEL San Aurelio
   ════════════════════════════════════════════════════════════════ */

import { storage, app } from "./config";
import { ref, uploadBytes, getDownloadURL } from "firebase/storage";
import { getFunctions, httpsCallable } from "firebase/functions";

const USA_STORAGE = import.meta.env.VITE_USE_FIREBASE_STORAGE === "true";

function aBlob(archivo) {
  if (archivo instanceof File) return archivo;
  const bytes = Uint8Array.from(atob(archivo.base64), (c) => c.charCodeAt(0));
  return new Blob([bytes], { type: archivo.mimeType });
}

function aBase64(archivo) {
  return new Promise((resolve, reject) => {
    const lector = new FileReader();
    lector.onload = () => resolve(lector.result.split(",")[1]);
    lector.onerror = () => reject(lector.error);
    lector.readAsDataURL(archivo);
  });
}

/**
 * Guarda un adjunto de una actividad y devuelve su dirección. Si Firebase Storage no está activo o falla, va a Google Drive.
 *
 * @param {object} params
 * @param {string} params.actividadId
 * @param {string} params.actividadNombre
 * @param {string} params.fecha - YYYY-MM-DD
 * @param {File|{name: string, base64: string, mimeType: string}} params.file
 */
export async function uploadAdjunto({ actividadId, actividadNombre, fecha, file }) {
  if (USA_STORAGE) {
    try {
      const destino = ref(storage, `evidencias/${actividadId}/${Date.now()}_${file.name}`);
      const { ref: guardado } = await uploadBytes(destino, aBlob(file));
      return await getDownloadURL(guardado);
    } catch (error) {
      console.warn("No se pudo guardar en Firebase Storage. Se intenta en Google Drive:", error.code || error.message);
    }
  }
  return uploadEvidenciaDrive({ actividadNombre, fecha, file });
}

/**
 * Sube una evidencia a Google Drive con la función `subirEvidenciaActividad`, que crea las carpetas:
 *   EVIDENCIAS-ACTIVIDADES / Año / Mes / NombreActividad / (archivo)
 *
 * @param {object} params
 * @param {string} params.actividadNombre
 * @param {string} params.fecha - YYYY-MM-DD
 * @param {File|{name: string, base64: string}} params.file
 * @returns {Promise<string>} Enlace del archivo en Drive.
 */
export async function uploadEvidenciaDrive({ actividadNombre, fecha, file }) {
  const subir = httpsCallable(getFunctions(app), "subirEvidenciaActividad");
  const { data } = await subir({
    actividadNombre,
    fecha,
    base64: file instanceof File ? await aBase64(file) : file.base64,
    filename: file.name || "evidencia"
  });
  if (!data.ok || !data.linkDrive) throw new Error(`No se pudo guardar «${file.name}».`);
  return data.linkDrive;
}
