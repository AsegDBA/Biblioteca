from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from backend.app.config import COOKIE_SECURE, SESSION_SECRET
from backend.app.database import Base, SessionLocal, engine
from backend.app.routes import router
from backend.app.seed import seed_database
from backend.app.web import ROOT, templates


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed_database(db)
    yield


app = FastAPI(
    title="Biblioteca Digital",
    description="Gestión SSR de libros, préstamos, devoluciones y usuarios.",
    version="1.0.0",
    lifespan=lifespan,
)
app.add_middleware(
    SessionMiddleware,
    secret_key=SESSION_SECRET,
    session_cookie="biblioteca_session",
    same_site="lax",
    https_only=COOKIE_SECURE,
)
app.mount(
    "/static",
    StaticFiles(directory=str(ROOT / "frontend" / "static")),
    name="static",
)
app.include_router(router)


@app.exception_handler(404)
async def not_found(request: Request, _: Exception):
    return templates.TemplateResponse(
        request=request,
        name="error.html",
        context={"message": "No se encontró el recurso solicitado."},
        status_code=404,
    )


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
