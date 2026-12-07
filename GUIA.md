# Guía de desarrollo y documentación

Esta guía describe cómo está organizada y cómo se desarrolla la Biblioteca
Digital. Está dirigida a quienes necesiten instalar el proyecto, entender sus
componentes, hacer cambios y mantener su documentación.

Para una instalación rápida, consulta también [README.md](./README.md). La
configuración de persistencia se describe en [databases/README.md](./databases/README.md).

## 1. Objetivo y alcance

La aplicación gestiona un catálogo de libros y sus ejemplares, cuentas de
usuario, préstamos, devoluciones, solicitudes de prórroga y adeudos. Las páginas
principales se renderizan en el servidor (SSR) con FastAPI y Jinja2. PostgreSQL
almacena la información.

La página de entrada para GitHub Pages es estática; no reemplaza el backend ni
la base de datos. Para una aplicación completa, el backend y PostgreSQL deben
estar disponibles en un proveedor de alojamiento.

## 2. Tecnologías

| Componente | Tecnología | Responsabilidad |
| --- | --- | --- |
| Backend y SSR | Python, FastAPI, Uvicorn | Rutas, lógica de aplicación y servidor HTTP |
| Plantillas | Jinja2 | Generar HTML en el servidor |
| Persistencia | PostgreSQL, SQLAlchemy y Psycopg | Modelos y operaciones con la base de datos |
| Interfaz | HTML y CSS | Plantillas responsivas y estilos |
| Sesiones | Starlette SessionMiddleware | Mantener la sesión de autenticación |
| Documentación de API | Swagger UI de FastAPI | Explorar los endpoints en `/docs` |
| Publicación estática | GitHub Actions y GitHub Pages | Publicar la página de acceso de `frontend/pages` |

## 3. Estructura del proyecto

```text
backend/
  app/
    config.py       Configuración y variables de entorno
    database.py     Engine, sesiones y clase base de SQLAlchemy
    logic.py        Reglas puras de fechas y mora
    main.py         Aplicación FastAPI, middleware e inicio
    models.py       Modelos de usuarios, libros, préstamos y prórrogas
    routes.py       Rutas HTTP y operaciones de la aplicación
    security.py     Hash y verificación de contraseñas
    seed.py         Catálogo de ejemplo y creación inicial del administrador
    web.py          Configuración compartida de plantillas
databases/
  README.md         Notas de PostgreSQL y persistencia
frontend/
  pages/            Página estática de acceso para GitHub Pages
  static/           CSS servido por FastAPI
  templates/        Plantillas Jinja2 SSR
tests/
  test_logic.py     Pruebas unitarias de fechas y mora
.github/workflows/
  deploy-pages.yml  Publicación de frontend/pages en GitHub Pages
.env.example        Ejemplo de configuración local
docker-compose.yml  PostgreSQL local y servicio web opcional
Dockerfile          Imagen del backend
render.yaml         Configuración inicial de despliegue en Render
requirements.txt    Dependencias Python
README.md           Descripción y puesta en marcha rápida
GUIA.md             Guía de desarrollo y mantenimiento documental
```

## 4. Arquitectura y flujo de una solicitud

1. El navegador solicita una página o envía un formulario.
2. FastAPI recibe la solicitud y ejecuta la ruta de `backend/app/routes.py`.
3. La ruta consulta o actualiza PostgreSQL mediante una sesión de SQLAlchemy.
4. Jinja2 combina los datos con una plantilla de `frontend/templates/`.
5. FastAPI devuelve el HTML renderizado al navegador.

Los archivos CSS se sirven desde `/static`. La página estática de GitHub Pages
no usa las sesiones ni la base de datos: guarda en el navegador la URL pública
del backend y abre esa aplicación.

## 5. Modelo de datos

- **User (`users`)**: nombre, correo único, hash de contraseña y rol
  (`borrower` o `admin`).
- **Book (`books`)**: título, autor, ISBN único, año, total de ejemplares y
  ejemplares disponibles.
- **Loan (`loans`)**: usuario, libro, fecha de préstamo, vencimiento,
  devolución y adeudo consolidado.
- **ExtensionRequest (`extension_requests`)**: préstamo y usuario asociados,
  mensaje, días solicitados, estado, respuesta administrativa y fechas.

Un usuario puede tener muchos préstamos. Un libro puede aparecer en muchos
préstamos históricos. Un préstamo puede tener solicitudes de prórroga.

Al arrancar, `main.py` crea las tablas que falten. `seed.py` carga los 20 libros
iniciales solo si el catálogo está vacío. También crea el administrador inicial
cuando `ADMIN_EMAIL` y `ADMIN_PASSWORD` están configurados y ese correo aún no
existe.

## 6. Reglas de negocio

- El límite de préstamos activos se configura con `MAX_ACTIVE_LOANS` (3 por
  defecto).
- El préstamo inicial debe durar entre 1 y 30 días.
- Cada solicitud de prórroga admite entre 1 y 30 días y debe ser resuelta por
  administración.
- Un préstamo solo puede tener una solicitud pendiente de prórroga a la vez.
- La mora se calcula por cada día completo de retraso con
  `LATE_FEE_PER_DAY` (10 MXN por defecto). El cargo se guarda al registrar la
  devolución; el panel calcula también una estimación para préstamos aún
  activos.
- La búsqueda del catálogo permite texto libre, título o ISBN.
- Las contraseñas se guardan como hash; no se almacenan en texto plano.

Las reglas de fechas y mora están separadas en `backend/app/logic.py` para
probarlas sin iniciar el servidor ni conectar a PostgreSQL.

## 7. Rutas principales

Las rutas web renderizan HTML o procesan formularios. Los formularios de
escritura requieren sesión CSRF. Las rutas administrativas requieren el rol
`admin`.

| Método y ruta | Acceso | Función |
| --- | --- | --- |
| `GET /` | Público / usuario | Inicio y préstamos activos de la cuenta |
| `GET /books` | Público | Catálogo y búsquedas por texto, título o ISBN |
| `GET, POST /register` | Público | Registro de clientes e inicio de sesión |
| `GET, POST /login` | Público | Autenticación |
| `POST /logout` | Usuario | Cerrar sesión |
| `POST /loans/{book_id}` | Usuario | Solicitar un préstamo |
| `POST /loans/{loan_id}/return` | Dueño del préstamo o admin | Registrar devolución |
| `POST /loans/{loan_id}/extensions` | Dueño del préstamo | Solicitar prórroga |
| `GET /admin` | Admin | Revisar usuarios, préstamos y prórrogas |
| `POST /admin/extensions/{request_id}/{decision}` | Admin | Aprobar o rechazar prórroga |
| `POST /admin/books` | Admin | Registrar libro |
| `POST /admin/books/{book_id}/edit` | Admin | Actualizar libro |
| `POST /admin/books/{book_id}/delete` | Admin | Eliminar libro sin historial de préstamos |
| `POST /admin/users/{user_id}/role` | Admin | Cambiar rol de otro usuario |
| `GET /health` | Público | Comprobación básica del servidor |
| `GET /docs` | Público | Swagger UI de FastAPI |

FastAPI genera también el esquema OpenAPI en `/openapi.json`.

## 8. Preparar el entorno local en Windows

### Requisitos

- Python 3.11 o posterior.
- PostgreSQL local con la base y el usuario configurados, o Docker Desktop.
- PowerShell abierto en la raíz del proyecto.

### Crear el entorno Python

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Si PowerShell no permite activar el entorno, se puede invocar directamente el
intérprete del entorno:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### Configurar la base de datos

1. Copia `.env.example` a `.env`.
2. Configura `DATABASE_URL` con el usuario, contraseña, host, puerto y base de
   datos correctos. Formato:

   ```text
   postgresql+psycopg://USUARIO:CONTRASENA@HOST:5432/BASE
   ```

3. Usa en `DATABASE_URL` la misma contraseña que tiene el rol PostgreSQL.
   Si la contraseña contiene caracteres reservados de URL, codifícalos o usa
   una contraseña local compuesta por letras y números.
4. Define `SESSION_SECRET`, `ADMIN_EMAIL` y `ADMIN_PASSWORD` para desarrollo.
   Los valores del archivo de ejemplo son solo locales: reemplázalos y no uses
   contraseñas de ejemplo en producción.

No agregues `.env` al repositorio ni compartas su contenido. `.gitignore`
excluye ese archivo.

Si se usa PostgreSQL instalado en Windows, `psql -U biblioteca -h localhost
-p 5432 -d biblioteca -W` permite probar la conexión con las credenciales
configuradas. El mensaje `password authentication failed` indica que la
contraseña de `DATABASE_URL` no coincide con la del rol en ese servidor.

Para usar el servicio de base de datos de Docker Compose en vez del PostgreSQL
local:

```powershell
docker compose up -d db
```

La URL de `DATABASE_URL` debe coincidir con las credenciales y el puerto
publicado en `docker-compose.yml`. El volumen de Docker conserva los datos;
no uses comandos que lo eliminen para solucionar errores de contraseña.

### Iniciar el servidor

Desde la raíz del proyecto:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload
```

Abre <http://127.0.0.1:8000>, <http://127.0.0.1:8000/docs> o
<http://127.0.0.1:8000/health>. Detén el proceso con `Ctrl+C`.

Si la terminal tiene una variable `DATABASE_URL` antigua, esta puede prevalecer
sobre `.env`. Para quitarla solo de la sesión PowerShell actual:

```powershell
Remove-Item Env:DATABASE_URL -ErrorAction SilentlyContinue
```

Luego reinicia Uvicorn para que vuelva a cargar la configuración.

## 9. Flujo de trabajo para desarrollar

1. Actualiza la rama de trabajo y crea una rama para el cambio.
2. Identifica el componente responsable: regla en `logic.py`, persistencia en
   `models.py`/`database.py`, rutas en `routes.py`, vista en `templates/` o
   estilos en `static/`.
3. Mantén las rutas, validaciones y permisos acordes con las reglas de negocio.
   No confíes solo en validaciones HTML: el servidor debe validar la entrada.
4. Añade o ajusta pruebas enfocadas cuando el cambio afecte reglas de negocio.
5. Ejecuta las pruebas y verifica la aplicación localmente.
6. Actualiza la documentación relacionada con el comportamiento nuevo.
7. Revisa que `.env`, claves y otros datos privados no se incluyan en los
   cambios.

### Ejecutar pruebas

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Actualmente `tests/test_logic.py` comprueba vencimientos, límite de 30 días y
cálculo de mora. Las pruebas unitarias no reemplazan una comprobación manual de
los formularios y permisos desde el navegador.

## 10. Cómo mantener la documentación

- **README.md**: conserva la introducción y los pasos más cortos para instalar,
  ejecutar, probar y desplegar.
- **GUIA.md**: documenta arquitectura, estructura, modelo de datos, reglas,
  rutas y flujo de desarrollo.
- **databases/README.md**: registra la configuración de PostgreSQL, persistencia
  y notas sobre el esquema.
- **Swagger (`/docs`)**: describe los endpoints expuestos por FastAPI. Si se
  agregan APIs JSON, documenta sus parámetros, respuestas y errores mediante
  los esquemas de FastAPI.

Al cambiar una regla, configuración, ruta, modelo o proceso de despliegue,
actualiza la sección correspondiente y comprueba que los ejemplos sigan
coincidiendo con el código. Usa nombres y rutas reales del repositorio; evita
copiar contraseñas o datos personales a la documentación.

## 11. Despliegue

GitHub Pages solo publica contenido estático. El workflow
`.github/workflows/deploy-pages.yml` sube `frontend/pages/` y se ejecuta en
pushes a `main` que cambien esa página o el workflow, o manualmente.

Para publicarlo:

1. Sube el repositorio a GitHub y habilita Pages con **GitHub Actions** como
   fuente de despliegue.
2. Despliega FastAPI y PostgreSQL en un proveedor compatible con Python/Docker.
   `Dockerfile` y `render.yaml` son puntos de partida para Render.
3. Configura `DATABASE_URL`, `SESSION_SECRET`, `ADMIN_EMAIL`,
   `ADMIN_PASSWORD` y `COOKIE_SECURE=true` en el proveedor, no en el código.
4. Abre la URL de GitHub Pages, introduce la URL pública HTTPS del backend y
   continúa al sitio SSR.

No configures GitHub Pages como si fuera el servidor FastAPI: Pages no ejecuta
Python ni ofrece una base de datos PostgreSQL.

## 12. Lista de comprobación antes de entregar

- [ ] Se puede iniciar PostgreSQL y conectar con las credenciales de `.env`.
- [ ] Uvicorn arranca sin errores y `/health` responde `{"status":"ok"}`.
- [ ] El catálogo muestra los 20 libros iniciales.
- [ ] Registro, autenticación, permisos y formularios principales funcionan.
- [ ] Se probaron préstamo, devolución, mora y decisión de prórroga.
- [ ] Pasan las pruebas unitarias.
- [ ] `/docs` carga y las instrucciones coinciden con la versión actual.
- [ ] `.env` y contraseñas reales no forman parte del commit.
- [ ] GitHub Pages y el backend se despliegan como servicios separados.
