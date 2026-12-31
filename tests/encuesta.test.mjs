import test from "node:test";
import assert from "node:assert/strict";
import { valorDeRespuesta } from "../src/utils/encuesta.js";

test("cada respuesta de la encuesta tiene su propio valor", () => {
  assert.equal(valorDeRespuesta("Totalmente en desacuerdo"), 1);
  assert.equal(valorDeRespuesta("En desacuerdo"), 2);
  assert.equal(valorDeRespuesta("De acuerdo"), 3);
  assert.equal(valorDeRespuesta("Totalmente de acuerdo"), 4);
});

test("acepta respuestas numéricas e ignora las vacías", () => {
  assert.equal(valorDeRespuesta("3 - De acuerdo"), 3);
  assert.equal(valorDeRespuesta(4), 4);
  assert.equal(valorDeRespuesta(""), null);
  assert.equal(valorDeRespuesta(undefined), null);
});
