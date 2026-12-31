/* Sustituto en memoria de `firebase/firestore`: cubre solo lo que usa la aplicación.
   Los documentos se guardan por ruta («coleccion/id») y cada escritura avisa a las suscripciones afectadas. */
import { datosIniciales } from '../datosIniciales.js';
import { leerSesion, guardarSesion } from '../sesion.js';

export class Timestamp {
  constructor(ms) { this.ms = ms; }
  toDate() { return new Date(this.ms); }
  toMillis() { return this.ms; }
}

const AHORA = Symbol('serverTimestamp');
const BORRAR = Symbol('deleteField');
class Agregar { constructor(valores) { this.valores = valores; } }

export const serverTimestamp = () => AHORA;
export const deleteField = () => BORRAR;
export const arrayUnion = (...valores) => new Agregar(valores);

const esObjeto = (v) => v !== null && typeof v === 'object' && Object.getPrototypeOf(v) === Object.prototype;

function copiar(valor) {
  if (Array.isArray(valor)) return valor.map(copiar);
  if (esObjeto(valor)) return Object.fromEntries(Object.entries(valor).map(([k, v]) => [k, copiar(v)]));
  return valor;
}

function resolver(nuevo, previo) {
  if (nuevo === AHORA) return new Timestamp(Date.now());
  if (nuevo instanceof Agregar) {
    const lista = Array.isArray(previo) ? [...previo] : [];
    const vistos = new Set(lista.map((v) => JSON.stringify(v)));
    nuevo.valores.forEach((v) => !vistos.has(JSON.stringify(v)) && lista.push(copiar(v)));
    return lista;
  }
  if (Array.isArray(nuevo)) return nuevo.map((v) => resolver(v));
  if (esObjeto(nuevo)) return fusionar({}, nuevo, false);
  return nuevo;
}

/** `profundo` sigue a setDoc con merge: los objetos anidados se combinan en lugar de reemplazarse. */
function fusionar(base, cambios, profundo) {
  const salida = { ...base };
  Object.entries(cambios).forEach(([clave, valor]) => {
    if (valor === undefined) throw new Error(`Firestore no admite undefined (campo «${clave}»).`);
    if (valor === BORRAR) delete salida[clave];
    else if (profundo && esObjeto(valor) && Object.keys(valor).length > 0) salida[clave] = fusionar(esObjeto(salida[clave]) ? salida[clave] : {}, valor, true);
    else salida[clave] = resolver(valor, salida[clave]);
  });
  return salida;
}

/** updateDoc admite rutas con puntos («jurado.nombre»). */
function actualizar(base, cambios) {
  const salida = copiar(base);
  Object.entries(cambios).forEach(([ruta, valor]) => {
    const partes = ruta.split('.');
    const ultima = partes.pop();
    let destino = salida;
    partes.forEach((p) => { destino = destino[p] = esObjeto(destino[p]) ? destino[p] : {}; });
    if (valor === BORRAR) delete destino[ultima];
    else destino[ultima] = resolver(valor, destino[ultima]);
  });
  return salida;
}

/* ── Almacén ── */
const almacen = new Map(Object.entries(datosIniciales()));
const cambiados = leerSesion('documentos') || {};
const revivir = (v) => {
  if (Array.isArray(v)) return v.map(revivir);
  if (!esObjeto(v)) return v;
  return '__ms' in v ? new Timestamp(v.__ms) : Object.fromEntries(Object.entries(v).map(([k, x]) => [k, revivir(x)]));
};
Timestamp.prototype.toJSON = function toJSON() { return { __ms: this.ms }; };
Object.entries(cambiados).forEach(([ruta, datos]) => (datos ? almacen.set(ruta, revivir(datos)) : almacen.delete(ruta)));

const suscripciones = new Set();
const coleccionDe = (ruta) => ruta.slice(0, ruta.lastIndexOf('/'));

function escribir(operaciones) {
  const rutas = operaciones.map((operacion) => operacion());
  rutas.forEach((ruta) => { cambiados[ruta] = almacen.get(ruta) ?? null; });
  guardarSesion('documentos', cambiados);
  suscripciones.forEach((s) => rutas.some((r) => r === s.ruta || coleccionDe(r) === s.ruta) && s.avisar());
}

const opGuardar = (ref, datos, opciones) => () => {
  const previo = opciones?.merge ? almacen.get(ref.path) || {} : {};
  almacen.set(ref.path, fusionar(previo, datos, Boolean(opciones?.merge)));
  return ref.path;
};
const opActualizar = (ref, datos) => () => {
  if (!almacen.has(ref.path)) throw Object.assign(new Error(`No existe ${ref.path}.`), { code: 'not-found' });
  almacen.set(ref.path, actualizar(almacen.get(ref.path), datos));
  return ref.path;
};
const opBorrar = (ref) => () => { almacen.delete(ref.path); return ref.path; };

/* ── Referencias y consultas ── */
export const getFirestore = () => ({});
export const enableMultiTabIndexedDbPersistence = async () => {};
const unir = (partes) => partes.join('/');
export const collection = (_db, ...partes) => ({ tipo: 'coleccion', path: unir(partes), filtros: [] });
export const doc = (_db, ...partes) => ({ tipo: 'documento', path: unir(partes), id: String(partes.at(-1)).split('/').pop() });

const leerCampo = (datos, campo) => campo.split('.').reduce((v, p) => v?.[p], datos);
const comparable = (v) => (v instanceof Timestamp ? v.ms : v);

export const where = (campo, operador, valor) => {
  if (operador !== '==') throw new Error(`El entorno local no admite el operador «${operador}».`);
  return (lista) => lista.filter((d) => leerCampo(d.data(), campo) === valor);
};
export const orderBy = (campo, sentido = 'asc') => (lista) => lista
  .filter((d) => leerCampo(d.data(), campo) !== undefined)
  .sort((a, b) => {
    const [x, y] = [a, b].map((d) => comparable(leerCampo(d.data(), campo)));
    const orden = x < y ? -1 : Number(x > y);
    return sentido === 'desc' ? -orden : orden;
  });
export const query = (base, ...filtros) => ({ ...base, filtros: [...base.filtros, ...filtros] });

const fotoDocumento = (ref) => {
  const datos = almacen.get(ref.path);
  return { id: ref.id, ref, exists: () => datos !== undefined, data: () => copiar(datos) };
};

function fotoConsulta(consulta) {
  const documentos = [...almacen.keys()].filter((r) => coleccionDe(r) === consulta.path).sort().map((r) => fotoDocumento(doc(null, r)));
  const docs = consulta.filtros.reduce((lista, filtro) => filtro(lista), documentos);
  return { docs, empty: docs.length === 0, size: docs.length, forEach: (f) => docs.forEach(f) };
}

export const getDoc = async (ref) => fotoDocumento(ref);
export const getDocs = async (consulta) => fotoConsulta(consulta);
export const setDoc = async (ref, datos, opciones) => escribir([opGuardar(ref, datos, opciones)]);
export const updateDoc = async (ref, datos) => escribir([opActualizar(ref, datos)]);
export const deleteDoc = async (ref) => escribir([opBorrar(ref)]);

export async function addDoc(coleccion, datos) {
  const ref = doc(null, coleccion.path, crypto.randomUUID());
  await setDoc(ref, datos);
  return ref;
}

function lote() {
  const operaciones = [];
  return {
    operaciones,
    set: (ref, datos, opciones) => operaciones.push(opGuardar(ref, datos, opciones)),
    update: (ref, datos) => operaciones.push(opActualizar(ref, datos)),
    delete: (ref) => operaciones.push(opBorrar(ref)),
  };
}

export function writeBatch() {
  const { operaciones, ...metodos } = lote();
  return { ...metodos, commit: async () => escribir(operaciones) };
}

export async function runTransaction(_db, tarea) {
  const { operaciones, ...metodos } = lote();
  const resultado = await tarea({ ...metodos, get: getDoc });
  escribir(operaciones);
  return resultado;
}

export function onSnapshot(origen, alCambiar) {
  const foto = () => (origen.tipo === 'documento' ? fotoDocumento(origen) : fotoConsulta(origen));
  const suscripcion = { ruta: origen.path, avisar: () => queueMicrotask(() => suscripciones.has(suscripcion) && alCambiar(foto())) };
  suscripciones.add(suscripcion);
  suscripcion.avisar();
  return () => suscripciones.delete(suscripcion);
}
