# Cambios

## 2.0.0 (sin publicar)

- Base nueva en Python, con PostgreSQL para personas, expedientes y auditoría, y Firestore compartido con la web actual.
- Servidor MCP con 31 herramientas, permisos por persona y varias instancias.
- Inicio de sesión con Keycloak: una cuenta por persona, con segundo factor.
- Capa semántica: 18 definiciones con su regla, su fuente, su versión y su aprobación, y verificación diaria.
- Búsqueda en documentos con OCR, vectores, re-ranking y cita de la página, según el acceso de cada persona.
- Agente de la web con las herramientas del MCP, memoria, aprobación humana, comprobación de cifras y evaluación.
- Informes de monitoreo a partir de fichas en PDF o foto, con borrador para revisar y salida en Word.
- Fichas de los informes aprobados en el Drive de la jefatura, en carpetas por año, programa, mes e institución.
- Histórico completo de E-SINAD desde 2023, con las exportaciones originales como respaldo y el enlace a cada carpeta de documentos.
- Respaldo automático de Firestore, con una copia mensual que no vence.
- Avisos en la web, por correo y por WhatsApp, resumen diario de plazos y control de reclamos.
- Alta y baja de personal sin contraseñas de por medio.
- Papelera, confirmación en dos pasos y auditoría de cada consulta y cambio.
- Creación y reasignación de varias actividades con vista previa, y aviso de horarios que se cruzan.
- Plazos de reclamos y resultados de concursos para la IA, sin datos de ciudadanos ni de estudiantes.
- WhatsApp con el mismo agente para el equipo, y documentos públicos para la ciudadanía.
- Copias programadas de Firestore y PostgreSQL.
- Instalación en un servidor propio, sin servicios de pago: Workers AI, Tesseract, archivos locales y tareas programadas propias.
- Infraestructura en Google Cloud con Terraform, y despliegue desde GitHub Actions sin claves guardadas.
