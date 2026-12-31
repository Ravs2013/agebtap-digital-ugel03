/* ════════════════════════════════════════════════════════════════
   Firestore Data Access Layer — AGEBATP UGEL San Aurelio
   ════════════════════════════════════════════════════════════════ */

import { db, firebaseConfig } from "./config";
import { initializeApp, deleteApp } from "firebase/app";
import { getAuth, createUserWithEmailAndPassword } from "firebase/auth";
import {
  collection,
  doc,
  addDoc,
  setDoc,
  updateDoc,
  deleteDoc,
  getDocs,
  onSnapshot,
  query,
  orderBy,
  where,
  writeBatch,
  serverTimestamp,
  runTransaction,
  deleteField
} from "firebase/firestore";
import { PERSONAL_ESINAD, computePersonas, claveDoc } from "../utils/esinadHelpers";
import { anioDeSemana, calcularAcumuladoAnual, valoresDelAnio } from "../utils/acumuladoAnual";

// Helper to safely convert Firestore timestamps to ISO strings for compatibility
function mapDoc(docSnap) {
  if (!docSnap.exists()) return null;
  const data = docSnap.data();
  return {
    id: docSnap.id,
    ...data,
    createdAt: data.createdAt?.toDate ? data.createdAt.toDate().toISOString() : data.createdAt,
    updatedAt: data.updatedAt?.toDate ? data.updatedAt.toDate().toISOString() : data.updatedAt
  };
}

// ── USUARIOS ──
export function subscribeUsuarios(callback) {
  const q = query(collection(db, "usuarios"));
  return onSnapshot(q, (snapshot) => {
    const list = snapshot.docs.map(mapDoc);
    callback(list);
  }, (err) => console.error("Error subscribing to usuarios:", err));
}

// ── ACTIVIDADES ──
export function subscribeActividades(callback) {
  const q = query(collection(db, "actividades"), orderBy("date", "asc"));
  return onSnapshot(q, (snapshot) => {
    const list = snapshot.docs.map(mapDoc).map(a => {
      const progress = (a.progreso !== undefined && a.progreso !== null) ? a.progreso : (a.progress ?? 0);
      const guardado = a.estado ?? a.status ?? 'pendiente';
      const status = guardado === 'completada' ? 'completado' : guardado;
      return { ...a, title: a.title || 'Sin título', date: a.date || '', assigned: a.assigned || [], actions: a.actions || [], progress, progreso: progress, status, estado: status };
    });
    callback(list);
  }, (err) => console.error("Error subscribing to actividades:", err));
}

export async function addActividad(data) {
  const id = data.id || `ACT-${Date.now()}`;
  const ref = doc(db, "actividades", id);
  const docData = {
    ...data,
    id,
    checklist: data.checklist || {},
    progress: data.progress || 0,
    progreso: data.progreso || 0,
    status: data.status || "pendiente",
    estado: data.estado || "pendiente",
    createdAt: serverTimestamp(),
    updatedAt: serverTimestamp()
  };
  await setDoc(ref, docData);
  return id;
}

export async function updateActividad(id, data) {
  const ref = doc(db, "actividades", id);
  await updateDoc(ref, {
    ...data,
    updatedAt: serverTimestamp()
  });
}

// ── EVIDENCIAS (Subcolección de Actividades) ──
export function subscribeEvidencias(actId, callback) {
  const q = query(collection(db, "actividades", actId, "evidencias"), orderBy("createdAt", "desc"));
  return onSnapshot(q, (snapshot) => {
    const list = snapshot.docs.map(mapDoc);
    callback(list);
  }, (err) => console.error(`Error subscribing to evidencias for ${actId}:`, err));
}

export async function addEvidencia(actId, data) {
  const collRef = collection(db, "actividades", actId, "evidencias");
  const docData = {
    ...data,
    createdAt: serverTimestamp()
  };
  const docRef = await addDoc(collRef, docData);
  return docRef.id;
}

// ── MONITOREO SEMANAL ──
export function subscribeMonitoreoSemanal(callback) {
  const q = query(collection(db, "monitoreoSemanal"));
  return onSnapshot(q, (snapshot) => {
    const list = snapshot.docs.map(mapDoc);
    callback(list);
  }, (err) => console.error("Error subscribing to monitoreoSemanal:", err));
}

export async function setMonitoreoSemanal(semana, data) {
  const ref = doc(db, "monitoreoSemanal", semana);
  await setDoc(ref, {
    ...data,
    semana,
    updatedAt: serverTimestamp()
  });
}

// ── MONITOREO ACUMULADO ──
export function subscribeMonitoreoAcumulado(callback) {
  const q = query(collection(db, "monitoreoAcumulado"));
  return onSnapshot(q, (snapshot) => {
    const list = snapshot.docs.map(mapDoc);
    callback(list);
  }, (err) => console.error("Error subscribing to monitoreoAcumulado:", err));
}

export async function setMonitoreoAcumulado(id, data) {
  const ref = doc(db, "monitoreoAcumulado", id);
  await setDoc(ref, {
    ...data,
    id,
    updatedAt: serverTimestamp()
  });
}

// ── E-SINAD SEMANAS ──
export function subscribeEsinadSemanas(callback) {
  const q = query(collection(db, "esinadSemanas"));
  return onSnapshot(q, (snapshot) => {
    const list = snapshot.docs.map(mapDoc).sort((a, b) =>
      String(a.semana || a.id).localeCompare(String(b.semana || b.id))
    );
    callback(list);
  }, (err) => console.error("Error subscribing to esinadSemanas:", err));
}

/**
 * Fusión transaccional idempotente a esinadSemanas y monitoreoSemanal.
 * Lee el documento existente → fusiona documentos (por tipoDocumento)
 * y movimientos (por hash) → recalcula personas → escribe con merge y sincroniza monitoreoSemanal.
 * Re-ejecutar con los mismos datos da el mismo resultado (idempotente).
 */
export async function mergeEsinadSemana(weekId, nuevosDocs, nuevosMov, meta = {}) {
  const ref = doc(db, "esinadSemanas", weekId);
  const monRef = doc(db, "monitoreoSemanal", weekId);
  await runTransaction(db, async (tx) => {
    const snap = await tx.get(ref);
    const monSnap = await tx.get(monRef);
    const prev = snap.exists() ? snap.data() : {};
    const prevMon = monSnap.exists() ? monSnap.data() : {};

    // documentos: fusiona por tipoDocumento (clave única)
    const dMap = new Map();
    (prev.documentos || []).forEach(d => dMap.set(claveDoc(d), d));
    nuevosDocs.forEach(d => {
      const rest = { ...d };
      delete rest.semana;
      dMap.set(claveDoc(d), { ...(dMap.get(claveDoc(d)) || {}), ...rest });
    });
    const documentos = [...dMap.values()];

    // movimientos: fusiona por hash
    const mMap = new Map();
    (prev.movimientos || []).forEach(m => mMap.set(m.hash, m));
    nuevosMov.forEach(m => mMap.set(m.hash, { personId: m.personId, hash: m.hash }));
    const movimientos = [...mMap.values()];

    const personas = computePersonas(documentos, movimientos);
    const payload = {
      id: weekId,
      semana: weekId,
      documentos,
      movimientos,
      personas,
      totalFilas: movimientos.length,
      fechaCarga: new Date().toISOString(),
      nombreArchivo: meta.nombreArchivo || "Carga manual",
      origen: meta.origen || "manual",
    };
    if (!snap.exists()) payload.createdAt = serverTimestamp();
    tx.set(ref, payload, { merge: true });

    // Sincronizar monitoreoSemanal/{weekId} preservando pendientes previos si existieran
    const prevEntriesMap = new Map((prevMon.entries || []).map(e => [e.personId, e]));
    const monEntries = PERSONAL_ESINAD.map(p => {
      const pe = personas.find(x => x.personId === p.id) || {};
      const oldEntry = prevEntriesMap.get(p.id) || {};
      const inf = pe.informes || 0;
      const ofi = pe.oficios || 0;
      const ofm = pe.oficiosMultiples || 0;
      const mem = pe.memorandums || 0;
      return {
        personId: p.id,
        nombre: p.nombreCompleto || p.nombre,
        shortName: p.shortName,
        rol: p.rol,
        tipo: p.tipo,
        procesados: pe.procesadosSinad || 0,
        pendientes: oldEntry.pendientes || 0,
        informes: inf,
        oficios: ofi,
        oficiosMultiples: ofm,
        memorandums: mem,
        totalReal: pe.totalReal ?? (inf + ofi + ofm + mem),
      };
    });
    tx.set(monRef, {
      semana: weekId,
      entries: monEntries,
      updatedAt: serverTimestamp(),
    });
  });
}

/** Recalcula el acumulado de un año a partir de sus semanas, sin tocar los demás años. */
export async function recalcAndSaveMonitoreoAcumulado(anio) {
  const [semanasSnap, acumuladosSnap] = await Promise.all([
    getDocs(collection(db, "monitoreoSemanal")),
    getDocs(collection(db, "monitoreoAcumulado")),
  ]);
  const guardados = Object.fromEntries(acumuladosSnap.docs.map(d => [d.id, d.data().values]));
  const values = calcularAcumuladoAnual({
    semanas: semanasSnap.docs.map(d => ({ semana: d.data().semana || d.id, entries: d.data().entries || [] })),
    anio,
    idsPersonal: PERSONAL_ESINAD.map(p => p.id),
    previos: valoresDelAnio(guardados, anio),
  });
  await setMonitoreoAcumulado(anio, { values });
}

/** Elimina una semana de E-SINAD y del monitoreo semanal, y recalcula el acumulado de su año. */
export async function deleteEsinadSemanaAndSync(semana) {
  const batch = writeBatch(db);
  batch.delete(doc(db, "esinadSemanas", semana));
  batch.delete(doc(db, "monitoreoSemanal", semana));
  await batch.commit();
  await recalcAndSaveMonitoreoAcumulado(anioDeSemana(semana));
}

// ── CUENTAS DE DIRECTORES ──
const ROLES_QUE_PUEDEN_SER_DIRECTOR = [undefined, "publico", "director"];

/**
 * Crea la cuenta de cada director y guarda su perfil. Usa una instancia aparte de Firebase para no cerrar la sesión actual.
 * Si el correo ya pertenece a alguien con otro rol, por ejemplo personal de la UGEL, no lo modifica.
 */
async function crearCuentasDirectores(directores) {
  const validos = directores.filter(d => d.email?.includes("@") && d.dni?.trim().length >= 6);
  if (validos.length === 0) return;

  const secundaria = initializeApp(firebaseConfig, `AltaDirectores-${Date.now()}`);
  try {
    const authSecundaria = getAuth(secundaria);
    for (const d of validos) {
      const email = d.email.trim().toLowerCase();
      const dni = d.dni.trim();
      try {
        let uid;
        try {
          uid = (await createUserWithEmailAndPassword(authSecundaria, email, dni)).user.uid;
        } catch (error) {
          if (error.code !== "auth/email-already-in-use") throw error;
          const existentes = await getDocs(query(collection(db, "usuarios"), where("email", "==", email)));
          const perfil = existentes.docs[0];
          if (!perfil || !ROLES_QUE_PUEDEN_SER_DIRECTOR.includes(perfil.data().rol)) continue;
          uid = perfil.id;
        }
        await setDoc(doc(db, "usuarios", uid), {
          nombre: d.nombre.trim(),
          email,
          rol: "director",
          institucionId: d.institucionId,
          institucionTipo: d.institucionTipo,
          cargo: d.cargo || "Director",
          dni,
          debeCambiarPassword: true,
          updatedAt: serverTimestamp()
        }, { merge: true });
      } catch (error) {
        console.error(`No se pudo registrar la cuenta del director de ${d.institucionId}:`, error.code || error.message);
      }
    }
  } finally {
    await deleteApp(secundaria).catch(() => {});
  }
}

function datosDeDirector(institucion, institucionId, institucionTipo) {
  const nombre = [institucion.nombres, institucion.apellidoPaterno, institucion.apellidoMaterno].filter(Boolean).join(" ");
  return {
    email: institucion.correoInstitucional,
    dni: institucion.dni && String(institucion.dni),
    nombre: nombre || institucion.nombre || "",
    institucionId,
    institucionTipo,
    cargo: institucion.cargo
  };
}

// ── DIRECTORIO CEBA ──
export function subscribeDirectorioCeba(callback) {
  const q = query(collection(db, "directorioCeba"), orderBy("nombre", "asc"));
  return onSnapshot(q, (snapshot) => {
    const list = snapshot.docs.map(mapDoc);
    callback(list);
  }, (err) => console.error("Error subscribing to directorioCeba:", err));
}

export async function addCeba(data) {
  const collRef = collection(db, "directorioCeba");
  const docRef = await addDoc(collRef, {
    ...data,
    createdAt: serverTimestamp(),
    updatedAt: serverTimestamp()
  });
  
  await crearCuentasDirectores([datosDeDirector(data, docRef.id, "CEBA")]);

  return docRef.id;
}

export async function updateCeba(id, data) {
  const ref = doc(db, "directorioCeba", id);
  await updateDoc(ref, {
    ...data,
    updatedAt: serverTimestamp()
  });

  await crearCuentasDirectores([datosDeDirector(data, id, "CEBA")]);
}

export async function deleteCeba(id) {
  const ref = doc(db, "directorioCeba", id);
  await deleteDoc(ref);
}

function slugify(text) {
  return (text || '').trim().toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/(^-|-$)/g, '').substring(0, 60) || `auto-${Date.now()}`;
}

function getCebaId(item) {
  return (item.codigoModularAvanzado && String(item.codigoModularAvanzado).trim()) ||
         (item.codigoModularInicialIntermedio && String(item.codigoModularInicialIntermedio).trim()) ||
         (item.codModular && String(item.codModular).trim()) ||
         (item.codigoLocal && `local-${String(item.codigoLocal).trim()}`) ||
         slugify(item.nombre);
}

const CAMPOS_LEGACY_CEBA = [
  "alumnosInicial", "alumnosIntermedio", "alumnosAvanzado",
  "docentesInicial", "docentesIntermedio", "docentesAvanzado",
  "aulasInicial", "aulasIntermedio", "aulasAvanzado",
];

export async function batchSetCebas(items, userId, userName, opciones = {}) {
  const { limpiarLegacy = false } = opciones;
  // Firestore writeBatch max = 500 operations; chunk if needed
  const BATCH_SIZE = 450;
  const directoresToCreate = [];

  for (let i = 0; i < items.length; i += BATCH_SIZE) {
    const chunk = items.slice(i, i + BATCH_SIZE);
    const batch = writeBatch(db);
    chunk.forEach((item) => {
      const id = getCebaId(item);
      const ref = doc(db, "directorioCeba", id);
      const payload = {
        ...item,
        id,
        actualizadoPor: userName || userId || 'sistema',
        actualizadoEn: serverTimestamp(),
        updatedAt: serverTimestamp()
      };

      if (limpiarLegacy) {
        CAMPOS_LEGACY_CEBA.forEach(k => { payload[k] = deleteField(); });
      }
      if (JSON.stringify(item).length > 900000) {
        console.error(`[Directorio] Documento demasiado grande: ${item.nombre}`);
      }

      batch.set(ref, payload, { merge: true });

      directoresToCreate.push(datosDeDirector(item, id, "CEBA"));
    });
    await batch.commit();
  }

  await crearCuentasDirectores(directoresToCreate);
}

// ── DIRECTORIO CETPRO ──
export function subscribeDirectorioCetpro(callback) {
  const q = query(collection(db, "directorioCetpro"), orderBy("nombre", "asc"));
  return onSnapshot(q, (snapshot) => {
    const list = snapshot.docs.map(mapDoc);
    callback(list);
  }, (err) => console.error("Error subscribing to directorioCetpro:", err));
}

export async function addCetpro(data) {
  const collRef = collection(db, "directorioCetpro");
  const docRef = await addDoc(collRef, {
    ...data,
    createdAt: serverTimestamp(),
    updatedAt: serverTimestamp()
  });

  await crearCuentasDirectores([datosDeDirector(data, docRef.id, "CETPRO")]);

  return docRef.id;
}

export async function updateCetpro(id, data) {
  const ref = doc(db, "directorioCetpro", id);
  await updateDoc(ref, {
    ...data,
    updatedAt: serverTimestamp()
  });

  await crearCuentasDirectores([datosDeDirector(data, id, "CETPRO")]);
}

export async function deleteCetpro(id) {
  const ref = doc(db, "directorioCetpro", id);
  await deleteDoc(ref);
}

function getCetproId(item) {
  return (item.codigoModular && String(item.codigoModular).trim()) ||
         (item.codModular && String(item.codModular).trim()) ||
         (item.codigoLocal && `local-${String(item.codigoLocal).trim()}`) ||
         slugify(item.nombre);
}

export async function batchSetCetpros(items, userId, userName) {
  const BATCH_SIZE = 450;
  const directoresToCreate = [];

  for (let i = 0; i < items.length; i += BATCH_SIZE) {
    const chunk = items.slice(i, i + BATCH_SIZE);
    const batch = writeBatch(db);
    chunk.forEach((item) => {
      const id = getCetproId(item);
      const ref = doc(db, "directorioCetpro", id);
      if (JSON.stringify(item).length > 900000) {
        console.error(`[Directorio] Documento demasiado grande: ${item.nombre}`);
      }
      batch.set(ref, {
        ...item,
        id,
        actualizadoPor: userName || userId || 'sistema',
        actualizadoEn: serverTimestamp(),
        updatedAt: serverTimestamp()
      }, { merge: true });

      directoresToCreate.push(datosDeDirector(item, id, "CETPRO"));
    });
    await batch.commit();
  }

  await crearCuentasDirectores(directoresToCreate);
}

// ── CONFIGURACION GENERAL ──
export function subscribeConfig(id, callback) {
  const ref = doc(db, "config", id);
  return onSnapshot(ref, (snapshot) => {
    callback(mapDoc(snapshot));
  }, (err) => console.error(`Error subscribing to config ${id}:`, err));
}

export async function setConfig(id, data) {
  const ref = doc(db, "config", id);
  await setDoc(ref, {
    ...data,
    id,
    updatedAt: serverTimestamp()
  });
}

// ── RECLAMACIONES ──
export async function addReclamacion(data) {
  // Generate code: REC-YYYY-XXXXX
  const year = new Date().getFullYear();
  const rand = Math.floor(10000 + Math.random() * 90000);
  const codigo = `REC-${year}-${rand}`;
  
  const id = codigo;
  const ref = doc(db, "reclamaciones", id);
  const docData = {
    ...data,
    codigo,
    id,
    estado: 'pendiente',
    createdAt: serverTimestamp(),
    updatedAt: serverTimestamp()
  };
  await setDoc(ref, docData);
  return docData;
}

// ── MONITOREO DOCENTE (EBA / ETP) ──
function colMonitoreoDocente(programa) {
  return programa === 'ETP' ? 'monitoreoDocenteEtp' : 'monitoreoDocenteEba';
}

export function subscribeMonitoreoDocente(programa, callback) {
  const colName = colMonitoreoDocente(programa);
  const q = query(collection(db, colName), orderBy("fechaEjecucionISO", "desc"));
  return onSnapshot(q, (snapshot) => {
    const list = snapshot.docs.map(mapDoc);
    callback(list);
  }, (err) => console.error(`Error subscribing to ${colName}:`, err));
}

export async function batchSetMonitoreoDocente(programa, items, userId, userName) {
  const colName = colMonitoreoDocente(programa);
  const BATCH_SIZE = 450;
  
  for (let i = 0; i < items.length; i += BATCH_SIZE) {
    const chunk = items.slice(i, i + BATCH_SIZE);
    const batch = writeBatch(db);
    chunk.forEach(record => {
      const id = record.id;
      const ref = doc(db, colName, id);
      batch.set(ref, {
        ...record,
        cargadoPor: userName,
        cargadoPorUid: userId,
        createdAt: record.createdAt || serverTimestamp(),
        updatedAt: serverTimestamp()
      }, { merge: true });
    });
    await batch.commit();
  }
}

export async function deleteMonitoreoDocente(programa, id) {
  const colName = colMonitoreoDocente(programa);
  const ref = doc(db, colName, id);
  await deleteDoc(ref);
}

export async function updateMonitoreoDocente(programa, id, data) {
  const colName = colMonitoreoDocente(programa);
  const ref = doc(db, colName, id);
  await updateDoc(ref, {
    ...data,
    updatedAt: serverTimestamp()
  });
}

// ── MONITOREO DIRECTOR (EBA / ETP) ──
function colMonitoreoDirector(programa) {
  return programa === 'ETP' ? 'monitoreoDirectorEtp' : 'monitoreoDirectorEba';
}

export function subscribeMonitoreoDirector(programa, callback) {
  const colName = colMonitoreoDirector(programa);
  const q = query(collection(db, colName), orderBy("fechaEjecucionISO", "desc"));
  return onSnapshot(q, (snapshot) => {
    const list = snapshot.docs.map(mapDoc);
    callback(list);
  }, (err) => console.error(`Error subscribing to ${colName}:`, err));
}

export async function batchSetMonitoreoDirector(programa, items, userId, userName) {
  const colName = colMonitoreoDirector(programa);
  const BATCH_SIZE = 450;
  
  for (let i = 0; i < items.length; i += BATCH_SIZE) {
    const chunk = items.slice(i, i + BATCH_SIZE);
    const batch = writeBatch(db);
    chunk.forEach(record => {
      const id = record.id;
      const ref = doc(db, colName, id);
      batch.set(ref, {
        ...record,
        cargadoPor: userName,
        cargadoPorUid: userId,
        createdAt: record.createdAt || serverTimestamp(),
        updatedAt: serverTimestamp()
      }, { merge: true });
    });
    await batch.commit();
  }
}

export async function deleteMonitoreoDirector(programa, id) {
  const colName = colMonitoreoDirector(programa);
  const ref = doc(db, colName, id);
  await deleteDoc(ref);
}

// ── INFORMES Y OFICIOS DE MONITOREO ──
export function subscribeInformesMonitoreo(callback) {
  const q = query(collection(db, "informesMonitoreo"), orderBy("createdAt", "desc"));
  return onSnapshot(q, (snapshot) => {
    const list = snapshot.docs.map(mapDoc);
    callback(list);
  }, (err) => console.error("Error subscribing to informesMonitoreo:", err));
}

export async function addInformeMonitoreo(data) {
  const id = data.id || `INF-${Date.now()}`;
  const ref = doc(db, "informesMonitoreo", id);
  const docData = {
    ...data,
    id,
    createdAt: serverTimestamp(),
    updatedAt: serverTimestamp()
  };
  await setDoc(ref, docData);
  return id;
}

export async function updateInformeMonitoreo(id, data) {
  const ref = doc(db, "informesMonitoreo", id);
  await updateDoc(ref, {
    ...data,
    updatedAt: serverTimestamp()
  });
}

export async function deleteInformeMonitoreo(id) {
  const ref = doc(db, "informesMonitoreo", id);
  await deleteDoc(ref);
}

