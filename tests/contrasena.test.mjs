import test from "node:test";
import assert from "node:assert/strict";
import { generarContrasena } from "../src/utils/contrasena.js";

test("la contraseña es legible y no se repite", () => {
  const muestras = Array.from({ length: 500 }, generarContrasena);
  for (const muestra of muestras) assert.match(muestra, /^[a-hjkmnp-z2-9]{4}(-[a-hjkmnp-z2-9]{4}){2}$/);
  assert.equal(new Set(muestras).size, muestras.length);
});
