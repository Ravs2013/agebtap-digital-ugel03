import test from 'node:test';
import assert from 'node:assert/strict';
import { redactarEjemplo } from '../src/local/redaccionEjemplo.js';
import { datosIniciales } from '../src/local/datosIniciales.js';

const { docentes } = datosIniciales()['informesMonitoreo/INF-1'];
const solicitud = (texto) => ({ contents: [{ role: 'user', parts: [{ text: texto }] }] });

test('el informe usa las cifras y los compromisos registrados', () => {
  const informe = JSON.parse(redactarEjemplo(solicitud(`Institución: HORIZONTE AZUL\nDocentes Monitoreados: ${JSON.stringify(docentes)}\n`)));
  const matriculados = docentes.reduce((n, d) => n + d.datosSesion.matriculados, 0);
  assert.match(informe.asunto, /HORIZONTE AZUL/);
  assert.ok(informe.analisis[0].startsWith(`De ${matriculados} estudiantes`));
  assert.equal(informe.conclusionesTabla.length, docentes.length);
  docentes.forEach((d) => assert.ok(informe.analisis.some((p) => p.startsWith(d.nombre))));
});

test('el oficio cambia según el tono solicitado', () => {
  const pedir = (tono) => JSON.parse(redactarEjemplo(solicitud(`Genera un Oficio de ${tono} en base a los datos:\nDocentes Monitoreados: ${JSON.stringify(docentes)}\n`)));
  assert.match(pedir('felicitacion').asunto, /FELICITACIÓN/);
  assert.match(pedir('recomendacion').asunto, /RECOMENDACIÓN/);
});

test('una solicitud que el ejemplo no cubre devuelve null', () => {
  assert.equal(redactarEjemplo(solicitud('Lee esta ficha escaneada.')), null);
});
