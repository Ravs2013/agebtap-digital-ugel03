import JsPDF from 'jspdf';

const ROTULO = 'Documento de muestra';

/** Escribe el rótulo al pie de cada página, sea cual sea el tamaño u orientación. */
function rotular(doc) {
  const actual = doc.internal.getCurrentPageInfo().pageNumber;
  const total = doc.internal.getNumberOfPages();
  for (let i = 1; i <= total; i += 1) {
    doc.setPage(i);
    const ancho = doc.internal.pageSize.getWidth();
    const alto = doc.internal.pageSize.getHeight();
    doc.setFont('helvetica', 'bold');
    doc.setFontSize(8 * Math.max(1, Math.min(ancho, alto) / 210));
    doc.setTextColor(88, 88, 88);
    doc.text(ROTULO, ancho * 0.96, alto - 3, { align: 'right' });
  }
  doc.setPage(actual);
}

/** Documento PDF de la plataforma: rotula sus páginas una sola vez, al exportarse. */
export default function crearDocumento(opciones, ...resto) {
  const doc = new JsPDF(opciones, ...resto);
  let rotulado = false;
  ['output', 'save'].forEach((metodo) => {
    const original = doc[metodo];
    doc[metodo] = (...args) => {
      if (!rotulado) {
        rotulado = true;
        rotular(doc);
      }
      return original.apply(doc, args);
    };
  });
  return doc;
}
