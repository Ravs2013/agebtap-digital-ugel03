import test from 'node:test';
import assert from 'node:assert/strict';
import { datosIniciales } from '../src/local/datosIniciales.js';
import { CUENTAS_LOCALES } from '../src/local/cuentas.js';
import { addDoc, collection, deleteField, doc, getDoc, getDocs, onSnapshot, orderBy, query, runTransaction, setDoc, updateDoc, where } from '../src/local/firebase/firestore.js';

test('el entorno local abre con los mismos datos para una misma fecha', () => {
  const dia = new Date('2026-06-15T12:00:00-05:00');
  assert.deepEqual(datosIniciales(dia), datosIniciales(dia));
});

test('cada cuenta local tiene su perfil y la dirección apunta a una institución existente', () => {
  const docs = datosIniciales();
  CUENTAS_LOCALES.forEach((c) => assert.equal(docs[`usuarios/${c.uid}`]?.rol, c.rol));
  const direccion = CUENTAS_LOCALES.find((c) => c.rol === 'director');
  assert.ok(docs[`directorioCeba/${direccion.institucionId}`]);
});

test('todos los correos son del dominio reservado .example y los DNI empiezan en 99', () => {
  const texto = JSON.stringify(datosIniciales());
  const correos = texto.match(/[\w.+-]+@[\w.-]+/g);
  assert.ok(correos.length > 0);
  correos.forEach((c) => assert.match(c, /@ugel-sanaurelio\.example$/));
  const documentos = [...texto.matchAll(/"dni":"(\d+)"/g)].map((m) => m[1]);
  assert.ok(documentos.length > 0);
  documentos.forEach((d) => assert.match(d, /^99\d{6}$/));
});

test('el almacén en memoria combina, borra campos, filtra y ordena', async () => {
  const ref = doc(null, 'prueba', 'a');
  await setDoc(ref, { n: 2, grupo: 'x', sub: { uno: 1 } });
  await setDoc(ref, { sub: { dos: 2 } }, { merge: true });
  await updateDoc(ref, { 'sub.uno': deleteField() });
  assert.deepEqual((await getDoc(ref)).data(), { n: 2, grupo: 'x', sub: { dos: 2 } });
  await addDoc(collection(null, 'prueba'), { n: 1, grupo: 'x' });
  await addDoc(collection(null, 'prueba'), { n: 0, grupo: 'y' });
  const foto = await getDocs(query(collection(null, 'prueba'), where('grupo', '==', 'x'), orderBy('n')));
  assert.deepEqual(foto.docs.map((d) => d.data().n), [1, 2]);
  await assert.rejects(updateDoc(doc(null, 'prueba', 'no-existe'), { n: 1 }), { code: 'not-found' });
});

test('una transacción que falla no escribe nada', async () => {
  const ref = doc(null, 'prueba', 'transaccion');
  await assert.rejects(runTransaction(null, async (tx) => { tx.set(ref, { n: 1 }); throw new Error('corte'); }));
  assert.equal((await getDoc(ref)).exists(), false);
});

test('las suscripciones reciben los cambios hasta que se cancelan', async () => {
  const vistos = [];
  const cancelar = onSnapshot(doc(null, 'prueba', 'viva'), (d) => vistos.push(d.data()?.n));
  await setDoc(doc(null, 'prueba', 'viva'), { n: 1 });
  await new Promise((r) => { setTimeout(r); });
  cancelar();
  await setDoc(doc(null, 'prueba', 'viva'), { n: 2 });
  await new Promise((r) => { setTimeout(r); });
  assert.equal(vistos.at(-1), 1);
});
