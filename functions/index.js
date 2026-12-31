const { onCall, HttpsError } = require("firebase-functions/v2/https");
const { initializeApp } = require("firebase-admin/app");
const { getFirestore } = require("firebase-admin/firestore");
const { uploadFileToDrive } = require("./gdrive");
const { nombreSeguro, rutaDeEvidencia, validarSolicitud } = require("./evidencias");

initializeApp();

const ROLES_DEL_AREA = ["admin", "jefatura", "personal", "admin_cye"];

/** Guarda una evidencia en la unidad compartida: EVIDENCIAS-ACTIVIDADES / año / mes / actividad. */
exports.subirEvidenciaActividad = onCall(
  {
    secrets: ["GDRIVE_SA_JSON", "GDRIVE_SHARED_DRIVE_ID"],
    cors: true
  },
  async (request) => {
    if (!request.auth) {
      throw new HttpsError("unauthenticated", "Inicie sesión para subir evidencias.");
    }
    const usuario = await getFirestore().doc(`usuarios/${request.auth.uid}`).get();
    if (!ROLES_DEL_AREA.includes(usuario.get("rol"))) {
      throw new HttpsError("permission-denied", "Solo el personal del área puede subir evidencias.");
    }

    const { actividadNombre, fecha, base64, filename } = request.data ?? {};
    const problema = validarSolicitud({ actividadNombre, fecha, base64, filename });
    if (problema) {
      throw new HttpsError("invalid-argument", problema);
    }

    const saJson = process.env.GDRIVE_SA_JSON;
    const sharedDriveId = process.env.GDRIVE_SHARED_DRIVE_ID;
    if (!saJson || !sharedDriveId) {
      throw new HttpsError("failed-precondition", "Falta configurar el acceso a Google Drive.");
    }

    try {
      const { webViewLink } = await uploadFileToDrive({
        saJson,
        sharedDriveId,
        pathSegments: rutaDeEvidencia(actividadNombre, fecha),
        filename: nombreSeguro(filename),
        fileBuffer: Buffer.from(base64, "base64")
      });
      return { ok: true, linkDrive: webViewLink };
    } catch (error) {
      console.error("Error al subir una evidencia a Google Drive:", error);
      throw new HttpsError("internal", "No se pudo guardar el archivo en Google Drive. Inténtelo de nuevo.");
    }
  }
);
