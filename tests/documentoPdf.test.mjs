import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';

test('todos los generadores usan el documento rotulado', () => {
  readdirSync('src/pdf').filter((f) => f.endsWith('.js') && f !== 'documento.js').forEach((f) => {
    assert.doesNotMatch(readFileSync(`src/pdf/${f}`, 'utf8'), /from ['"]jspdf['"]/, f);
  });
});
