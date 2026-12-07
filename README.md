# Biblioteca digital

Aplicación web SSR para administrar libros, usuarios, préstamos, devoluciones,
solicitudes de prórroga y adeudos. El backend usa FastAPI, Jinja2 y PostgreSQL;
la documentación interactiva de la API está disponible en `/docs`.

## Requisitos

- Python 3.11 o posterior
- Docker Desktop (para PostgreSQL local), o una instancia PostgreSQL

## Estructura

```text
backend/                 FastAPI, modelos, seguridad y reglas de negocio
frontend/templates/      Vistas renderizadas en el servidor (Jinja2)
frontend/static/         Estilos servidos por FastAPI
frontend/pages/          Página estática de acceso para GitHub Pages
databases/               Documentación de PostgreSQL y persistencia
.github/workflows/       Despliegue de la página en GitHub Pages
```

## Ejecución local

1. Copia `.env.example` a `.env` y configura al menos `SESSION_SECRET`,
   `ADMIN_EMAIL` y `ADMIN_PASSWORD`.
2. Inicia la base de datos:

   ```powershell
   docker compose up -d db
   ```

3. Instala dependencias e inicia Uvicorn desde la raíz:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   uvicorn backend.app.main:app --reload
   ```

4. Abre <http://127.0.0.1:8000>. La aplicación crea las tablas y carga 20
   libros de ejemplo al iniciar.

El primer administrador se crea si las variables `ADMIN_EMAIL` y
`ADMIN_PASSWORD` están definidas. Cambia la contraseña y el secreto de sesión
antes de publicar la aplicación. Los usuarios que se registran desde el sitio
son clientes y no pueden asignarse el rol de administración.

### Si PostgreSQL rechaza la contraseña

Si aparece `password authentication failed for user "biblioteca"`, FastAPI ya
alcanzó PostgreSQL; el usuario o contraseña de `DATABASE_URL` no coincide con
la cuenta de ese servidor. Para desarrollo local, el `.env.example` usa el
usuario y la contraseña `biblioteca`. Entra a pgAdmin con una cuenta
administradora, abre Query Tool sobre la base `postgres` y ejecuta:

```sql
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'biblioteca') THEN
        ALTER ROLE biblioteca WITH LOGIN PASSWORD '123456';
    ELSE
        CREATE ROLE biblioteca WITH LOGIN PASSWORD '123456';
    END IF;
END
$$;
```

Si la base `biblioteca` todavía no existe, créala desde pgAdmin o ejecuta
`CREATE DATABASE biblioteca OWNER biblioteca;` conectado a `postgres`. Si ya
existe, conserva sus datos y ejecuta `ALTER DATABASE biblioteca OWNER TO
biblioteca;` conectado a `postgres`. Después, confirma que `DATABASE_URL` en
`.env` tenga usuario, contraseña, host, puerto y nombre de base correctos; si
usas una contraseña distinta, actualiza solamente esa URL. Reinicia Uvicorn.
No borres volúmenes ni bases de datos para resolver un error de autenticación.

## Reglas del sistema

- Un usuario puede tener hasta `MAX_ACTIVE_LOANS` préstamos activos (3 por
  defecto).
- Un préstamo o una prórroga puede durar como máximo 30 días.
- La mora se calcula por día vencido y su tarifa se establece en
  `LATE_FEE_PER_DAY` (10 MXN por defecto). Las fracciones de día no generan
  cargos; los cargos se consolidan al devolver el libro.
- Cada préstamo admite una solicitud de prórroga pendiente a la vez. La
  administración puede aprobarla o rechazarla.
- La búsqueda admite texto libre, título e ISBN.

Las variables están documentadas en `.env.example`. `DATABASE_URL` debe ser
una URL PostgreSQL, por ejemplo
`postgresql+psycopg://biblioteca:biblioteca@localhost:5432/biblioteca`.

## Despliegue

FastAPI sirve las páginas renderizadas del lado del servidor; GitHub Pages no
puede ejecutar Python, Uvicorn ni conectarse de forma privada a PostgreSQL. El
workflow `.github/workflows/deploy-pages.yml` publica una página estática de
acceso desde `frontend/pages`. Para usarla, despliega el backend y PostgreSQL
en un proveedor compatible con Docker (por ejemplo Render), configura sus
variables de entorno y pega la URL pública del backend en la página de GitHub
Pages. El botón abre la aplicación SSR alojada por separado.

El `Dockerfile` y `render.yaml` proporcionan la configuración inicial del
backend. Configura los secretos en el proveedor; no publiques `.env` ni
credenciales reales.

## Pruebas

```powershell
pip install -r requirements.txt
python -m unittest discover -s tests -v
```
