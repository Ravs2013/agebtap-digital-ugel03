import assert from 'node:assert/strict';
import test from 'node:test';
import { destinoDeEnlace, leerEventos } from '../src/api/eventos.js';

const enPartes = (texto, largo) => {
    const bytes = new TextEncoder().encode(texto);
    return new ReadableStream({
        start(control) {
            for (let i = 0; i < bytes.length; i += largo) control.enqueue(bytes.slice(i, i + largo));
            control.close();
        },
    });
};

test('lee los eventos aunque lleguen partidos, incluso a mitad de una tilde', async () => {
    const texto = ': sigo trabajando\n\nevent: paso\ndata: {"titulo":"Buscar institución"}\n\n'
        + 'event: respuesta\ndata: {"estado":"listo"}\n\nevent: paso\ndata: {"titulo":"incompl';
    for (const largo of [1, 7, 1000]) {
        const eventos = [];
        for await (const evento of leerEventos(enPartes(texto, largo))) eventos.push(evento);
        assert.deepEqual(eventos, [
            { nombre: 'paso', datos: { titulo: 'Buscar institución' } },
            { nombre: 'respuesta', datos: { estado: 'listo' } },
        ]);
    }
});

test('cada enlace de un aviso abre su pestaña', () => {
    assert.deepEqual(destinoDeEnlace('/?actividad=ACT-1'), { pestana: 'actividades', actividad: 'ACT-1' });
    assert.deepEqual(destinoDeEnlace('/?informe=INF-1'), { pestana: 'monitoreo', seccion: 'informes', informe: 'INF-1' });
    assert.deepEqual(destinoDeEnlace('/?modulo=reclamos'), { pestana: 'reclamos' });
    assert.equal(destinoDeEnlace('/'), null);
    assert.equal(destinoDeEnlace(null), null);
});
