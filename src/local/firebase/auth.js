/* Sustituto en memoria de `firebase/auth`. Las cuentas nuevas duran lo que dure la pestaña. */
import { CLAVE_LOCAL, CUENTAS_LOCALES } from '../cuentas.js';
import { leerSesion, guardarSesion } from '../sesion.js';

const cuentas = new Map(CUENTAS_LOCALES.map((c) => [c.email, { uid: c.uid, clave: CLAVE_LOCAL }]));
Object.entries(leerSesion('cuentas') || {}).forEach(([email, cuenta]) => cuentas.set(email, cuenta));

const instancias = new Map();
const fallo = (code) => Object.assign(new Error(code), { code });

const usuarioDe = (email) => ({
  uid: cuentas.get(email).uid,
  email,
  displayName: null,
  getIdToken: async () => 'local',
});

function guardarCuentas() {
  guardarSesion('cuentas', Object.fromEntries(cuentas));
}

function establecer(auth, usuario) {
  auth.currentUser = usuario;
  if (auth.principal) guardarSesion('usuario', usuario?.email || null);
  auth.oyentes.forEach((avisar) => avisar(usuario));
}

/** Cada aplicación tiene su propia sesión: crear cuentas desde una secundaria no cierra la principal. */
export function getAuth(app = { name: '[DEFAULT]' }) {
  if (!instancias.has(app.name)) {
    const principal = app.name === '[DEFAULT]';
    const email = principal ? leerSesion('usuario') : null;
    instancias.set(app.name, { principal, oyentes: new Set(), currentUser: cuentas.has(email) ? usuarioDe(email) : null });
  }
  return instancias.get(app.name);
}

export function onAuthStateChanged(auth, avisar) {
  auth.oyentes.add(avisar);
  queueMicrotask(() => auth.oyentes.has(avisar) && avisar(auth.currentUser));
  return () => auth.oyentes.delete(avisar);
}

export async function signInWithEmailAndPassword(auth, email, clave) {
  if (cuentas.get(email)?.clave !== clave) throw fallo('auth/invalid-credential');
  establecer(auth, usuarioDe(email));
  return { user: auth.currentUser };
}

export async function createUserWithEmailAndPassword(auth, email, clave) {
  if (cuentas.has(email)) throw fallo('auth/email-already-in-use');
  if (clave.length < 6) throw fallo('auth/weak-password');
  cuentas.set(email, { uid: `local-${crypto.randomUUID()}`, clave });
  guardarCuentas();
  establecer(auth, usuarioDe(email));
  return { user: auth.currentUser };
}

export const signOut = async (auth) => establecer(auth, null);

export const EmailAuthProvider = { credential: (email, clave) => ({ email, clave }) };

export async function reauthenticateWithCredential(_usuario, { email, clave }) {
  if (cuentas.get(email)?.clave !== clave) throw fallo('auth/invalid-credential');
}

export async function updatePassword(usuario, clave) {
  cuentas.get(usuario.email).clave = clave;
  guardarCuentas();
}
