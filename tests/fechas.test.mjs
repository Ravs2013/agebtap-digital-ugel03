import test from "node:test";
import assert from "node:assert/strict";
import { fechaLocal, hoyISO } from "../src/utils/fechas.js";

test("de noche en Lima la fecha sigue siendo la de hoy, aunque en UTC ya sea mañana", () => {
  assert.equal(hoyISO(new Date("2026-10-31T23:30:00-05:00")), "2026-10-31");
  assert.equal(hoyISO(new Date("2026-11-01T00:00:00-05:00")), "2026-11-01");
});

test("el primer día del mes no retrocede al mes anterior", () => {
  const fecha = fechaLocal("2026-11-01");
  assert.deepEqual([fecha.getFullYear(), fecha.getMonth(), fecha.getDate()], [2026, 10, 1]);
});
