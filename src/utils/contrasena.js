// Sin caracteres que se confunden al copiarlos a mano: 0/o, 1/l/i.
const ALFABETO = 'abcdefghjkmnpqrstuvwxyz23456789';

/** Contraseña aleatoria fácil de dictar, por ejemplo `k7mw-p3xe-hn9t`. */
export function generarContrasena() {
  // Se descartan los bytes que darían más peso a unas letras que a otras.
  const limite = 256 - (256 % ALFABETO.length);
  const letras = [];
  while (letras.length < 12) {
    for (const byte of crypto.getRandomValues(new Uint8Array(24))) {
      if (byte < limite && letras.length < 12) letras.push(ALFABETO[byte % ALFABETO.length]);
    }
  }
  return letras.join('').replace(/(.{4})(?=.)/g, '$1-');
}
