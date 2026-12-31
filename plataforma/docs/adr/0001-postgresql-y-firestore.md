# 0001. PostgreSQL y Firestore, cada uno para lo suyo

**Estado:** aceptada

## Contexto

La web actual lee y escribe Firestore en tiempo real. Las preguntas de la jefatura cruzan expedientes, personas y semanas, y la auditoría
necesita garantías que Firestore no ofrece. La web guarda además los expedientes dentro de documentos semanales, sin campos propios.

## Decisión

PostgreSQL guarda personas, expedientes, seguimiento y auditoría. Firestore conserva lo que la web edita. Una tarea copia los expedientes
cada 30 minutos, y la copia es repetible.

Cada dato se escribe en un solo lugar. PostgreSQL será también la base de la capa semántica y de la búsqueda en documentos, con `pgvector`.

## Alternativas

- **Solo Firestore**: menos piezas, pero cada cruce se programa a mano y descarga colecciones completas.
- **Solo PostgreSQL**: el mejor destino, pero obliga a reescribir la web antes de entregar algo útil.

## Consecuencias

- La web actual sigue funcionando sin cambios.
- Los expedientes tienen hasta 30 minutos de retraso. Cada respuesta indica la fecha de la copia.
- Las consultas a Firestore leen colecciones pequeñas completas y filtran en el servidor. Si una crece a decenas de miles de documentos,
  pasa a PostgreSQL.
