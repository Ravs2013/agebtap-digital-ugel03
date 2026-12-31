# Desarrollo

Necesitas Docker y [uv](https://docs.astral.sh/uv/).

## Entorno local

```bash
cp .env.example .env
docker compose up --detach --build
cd src/servicios
uv run --env-file ../../.env agebatp base migrar
```

| Servicio | Dirección |
|---|---|
| MCP | `http://127.0.0.1:8080/mcp` |
| API de la web (`agebatp api`, en lugar del MCP) | `http://127.0.0.1:8080/docs` |
| Keycloak | `http://127.0.0.1:8180`, usuario y clave `admin` |
| PostgreSQL | `127.0.0.1:5432`, clave `solo-local` |
| Firestore | `127.0.0.1:8580` |

## Entrar con una persona de prueba

1. En Keycloak, dominio `agebatp`, crea un usuario con correo, marca el correo como verificado y ponle una clave. Al entrar te pedirá
   configurar una aplicación de códigos.
2. Crea `personas.csv` con ese correo. Git ignora los CSV.

   ```csv
   correo,nombre,rol,activo,uid_firebase,especialista_id,institucion_tipo,institucion_id
   ana@ejemplo.pe,Ana Prueba,personal,true,,1,,
   ```

3. Aplícalo, inicia el servidor y conéctate con cualquier cliente MCP:

   ```bash
   uv run --env-file ../../.env agebatp personas aplicar personas.csv
   uv run --env-file ../../.env agebatp mcp
   claude mcp add --transport http agebatp http://127.0.0.1:8080/mcp
   ```

## Pruebas

```bash
uv run pytest tests/unitarias                      # sin dependencias
uv run --env-file ../../.env pytest --cov          # con las dependencias de docker compose
```

Las de inicio de sesión usan un MCP en el puerto 58800. Keycloak fija esa dirección al importar el dominio, así que para ejecutarlas inícialo
con ella:

```bash
AGEBATP_URL_PUBLICA=http://127.0.0.1:58800/mcp docker compose up --detach --force-recreate identidad
```

Los modelos de Google se reemplazan en las pruebas por equivalentes predecibles, así que no hacen falta credenciales. Para usarlos de verdad
desde tu equipo, entra con `gcloud auth application-default login` y define `AGEBATP_PROYECTO_NUBE`, `AGEBATP_DEPOSITO` y
`AGEBATP_PROCESADOR_OCR`.

La prueba del lector óptico necesita `tesseract-ocr` y `tesseract-ocr-spa`; si faltan, se omite.

Antes de enviar un cambio:

```bash
uv run ruff format . && uv run ruff check . && uv run mypy
```

## Agregar una herramienta

1. Escribe la regla en el módulo del dato, sin mencionar MCP.
2. Agrega la función en `herramientas/consultas.py`, `cambios.py` o `conocimiento.py`. El primer parámetro es la sesión; los demás son los que ve el modelo.
   La descripción es la documentación de la función: di qué responde y cuándo usarla.
3. Declara el efecto (`lectura`, `cambio` o `eliminacion`) y el permiso. El servidor aplica cuota, permisos y auditoría.
   Si devuelve documentos completos, marca `texto_ajeno`: después de leerlos, el agente pide aprobación para cambiar algo.
4. Pruébala por el protocolo, con el rol que puede usarla y con uno que no.

El agente de la web la recibe sin más cambios. Agrega un caso a su [evaluación](agente.md#evaluación).

Antes de agregar una, revisa si basta un filtro más en una existente. Un catálogo corto hace que el modelo elija mejor.

Si lo que hace falta es una cifra nueva, no agregues una herramienta: [agrega una definición](capa-semantica.md#agregar-o-cambiar-una-definición).

## Cambiar la base de datos

Agrega un archivo numerado en `datos/migraciones/`. Los ya aplicados no se editan: el despliegue compara su huella y se detiene.
Una migración debe funcionar con la versión anterior del servidor, que sigue atendiendo mientras se publica la nueva.
