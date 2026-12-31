import test from "node:test";
import assert from "node:assert/strict";
import { isoWeekId, semanaActual, semanaDeFila } from "../src/utils/esinadHelpers.js";

const enLima = (texto) => new Date(`${texto}-05:00`);

test("el cambio de año sigue la norma ISO", () => {
  assert.equal(semanaActual(enLima("2026-12-31T10:00:00")), "2026-W53");
  assert.equal(semanaActual(enLima("2027-01-01T10:00:00")), "2026-W53");
  assert.equal(semanaActual(enLima("2027-01-03T23:59:59")), "2026-W53");
  assert.equal(semanaActual(enLima("2027-01-04T00:00:00")), "2027-W01");
});

test("el domingo por la noche en Lima sigue en la misma semana", () => {
  assert.equal(semanaActual(enLima("2027-01-10T18:59:00")), "2027-W01");
  assert.equal(semanaActual(enLima("2027-01-10T19:00:00")), "2027-W01");
  assert.equal(semanaActual(enLima("2027-01-11T00:00:00")), "2027-W02");
});

test("el registro manual y E-SINAD coinciden todos los días de 2026 a 2030", () => {
  const fin = Date.UTC(2031, 0, 1);
  for (let t = Date.UTC(2026, 0, 1); t < fin; t += 86400000) {
    const dia = new Date(t).toISOString().slice(0, 10);
    const esinad = semanaDeFila({ fechaDerivacion: dia });
    assert.equal(esinad, isoWeekId(new Date(t)));
    for (const hora of ["00:00:00", "12:00:00", "23:59:59"]) {
      assert.equal(semanaActual(enLima(`${dia}T${hora}`)), esinad, `${dia} ${hora}`);
    }
  }
});
