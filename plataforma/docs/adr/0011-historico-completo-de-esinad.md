# 0011. El histórico de E-SINAD llega como archivos que no se modifican

**Estado:** aceptada

## Contexto

La web solo guarda 2026 y a las personas que cuentan en la producción. El área recibe pedidos de información de años anteriores y necesita un
respaldo digital. E-SINAD Sync ya exporta del portal todo lo que hay desde 2023, pero vive fuera de esta plataforma.

## Decisión

- E-SINAD Sync deja cada exportación en un depósito privado: las filas en JSON y el Excel original. Su identidad solo puede crear archivos ahí.
- La tarea `agebatp-sincronizador` carga las entregas nuevas en orden. Cada una reemplaza lo guardado para sus días.
- Las personas que no están en el equipo conservan su nombre, sin número de especialista, y no entran en la producción.
- Lo histórico se consulta cuando se busca, pero no cuenta como pendiente. Así no cambian las definiciones ya aprobadas ni salen miles de avisos.

## Alternativas

- **Escribir en PostgreSQL desde E-SINAD Sync**: expone la base fuera de Google y une las versiones de los dos sistemas.
- **Guardarlo en Firestore**: el acumulado de la web sumaría esos años, y cada consulta leería mucho más.
- **Copiar también los PDF**: ya están en Drive, y duplicarlos multiplica el costo.

## Consecuencias

- El respaldo y la base se pueden comparar en cualquier momento, y la base se puede rehacer con `sincronizar-expedientes --recargar`.
- Un documento borrado de Drive no se recupera desde aquí. E-SINAD Sync lo vuelve a bajar mientras el portal lo tenga.
