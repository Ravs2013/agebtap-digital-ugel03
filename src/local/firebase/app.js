/* Sustituto en memoria de `firebase/app` para el entorno local. */
export const initializeApp = (config = {}, name = '[DEFAULT]') => ({ name, options: config });
export const deleteApp = async () => {};
