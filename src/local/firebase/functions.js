/* Sustituto de `firebase/functions`: la función de evidencias responde sin subir el archivo. */
export const getFunctions = () => ({});

export const httpsCallable = (_funciones, nombre) => async () => {
  if (nombre !== 'subirEvidenciaActividad') throw new Error(`La función «${nombre}» no existe en el entorno local.`);
  return { data: { ok: true, linkDrive: 'https://ugel-sanaurelio.example/evidencia' } };
};
