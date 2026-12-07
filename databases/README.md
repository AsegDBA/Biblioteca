# Base de datos

La aplicación usa PostgreSQL. La configuración local está en
`docker-compose.yml`; el volumen `biblioteca_data` conserva los datos entre
reinicios. En producción, configura `DATABASE_URL` con una URL de PostgreSQL.

El esquema y las relaciones se definen en `backend/app/models.py`; al iniciar,
FastAPI crea las tablas y ejecuta `backend/app/seed.py` para insertar el
catálogo inicial y, si se configura, la cuenta administrativa. No se debe
guardar credenciales de producción en este directorio ni en el repositorio.
