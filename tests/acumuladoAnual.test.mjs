import test from "node:test";
import assert from "node:assert/strict";
import { anioDeSemana, aniosConDatos, calcularAcumuladoAnual, valoresDelAnio } from "../src/utils/acumuladoAnual.js";

const fila = (personId, procesados, pendientes, informes = 0) => ({ personId, procesados, pendientes, informes, totalReal: informes });
const semanas = [
  { semana: "2027-W02", entries: [fila(1, 7, 3, 2)] },
  { semana: "2026-W53", entries: [fila(1, 20, 9, 5), fila(2, 4, 1)] },
  { semana: "2027-W01", entries: [fila(1, 5, 8, 1)] },
  { semana: "2026-W02", entries: [fila(1, 10, 2)] },
];
const calcular = (anio, previos) => calcularAcumuladoAnual({ semanas, anio, idsPersonal: [1, 2], previos });

test("cada año suma solo sus semanas y toma los pendientes de la última", () => {
  const a2026 = calcular("2026");
  assert.equal(a2026[1].procesados, 30);
  assert.equal(a2026[1].informes, 5);
  assert.equal(a2026[1].pendientes, 9);
  const a2027 = calcular("2027");
  assert.equal(a2027[1].procesados, 12);
  assert.equal(a2027[1].totalReal, 3);
  assert.equal(a2027[1].pendientes, 3);
  assert.equal(a2027[2].procesados, 0);
});

test("un año sin semanas empieza en cero", () => {
  assert.equal(calcular("2028")[1].procesados, 0);
});

test("los pendientes corregidos a mano se conservan solo en su año", () => {
  const guardados = { resumen: { 1: { procesados: 30, pendientes: 4, pendientesManual: 4 } } };
  assert.equal(calcular("2026", valoresDelAnio(guardados, "2026"))[1].pendientes, 4);
  assert.equal(calcular("2027", valoresDelAnio(guardados, "2027"))[1].pendientes, 3);
});

test("2026 se lee del resumen anterior hasta que tenga su propio documento", () => {
  const resumen = { 1: { procesados: 30 } };
  const propio = { 1: { procesados: 31 } };
  assert.equal(valoresDelAnio({ resumen }, "2026"), resumen);
  assert.equal(valoresDelAnio({ resumen, 2026: propio }, "2026"), propio);
  assert.deepEqual(valoresDelAnio({ resumen }, "2027"), {});
});

test("los años disponibles incluyen los guardados y el año en curso", () => {
  assert.equal(anioDeSemana("2026-W53"), "2026");
  assert.deepEqual(aniosConDatos(["2026-W02"], { resumen: {} }, "2027"), ["2027", "2026"]);
});
