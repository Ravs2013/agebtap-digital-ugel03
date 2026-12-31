import test from "node:test";
import assert from "node:assert/strict";
import evidencias from "../functions/evidencias.js";

const { nombreSeguro, rutaDeEvidencia, validarSolicitud } = evidencias;
const solicitud = { actividadNombre: "Reunión", fecha: "2026-03-10", base64: "aG9sYQ==", filename: "acta.pdf" };

test("rechaza solicitudes incompletas, con fecha inválida o demasiado grandes", () => {
  assert.equal(validarSolicitud(solicitud), null);
  assert.match(validarSolicitud({ ...solicitud, filename: " " }), /Faltan datos/);
  assert.match(validarSolicitud({ ...solicitud, base64: 5 }), /Faltan datos/);
  assert.match(validarSolicitud({ ...solicitud, fecha: "2026-13-01" }), /fecha/);
  assert.match(validarSolicitud({ ...solicitud, base64: "a".repeat(10 * 1024 * 1024) }), /máximo/);
});

test("guarda por año, mes y actividad, y conserva las tildes", () => {
  assert.deepEqual(rutaDeEvidencia("Reunión: ñandú/2026", "2027-01-05"), ["EVIDENCIAS-ACTIVIDADES", "2027", "Enero", "Reunión ñandú2026"]);
  assert.equal(nombreSeguro("../acta.pdf"), ".._acta.pdf");
});
