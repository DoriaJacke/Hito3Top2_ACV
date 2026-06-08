import time
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from prometheus_fastapi_instrumentator import Instrumentator
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from .database import engine, Base
from .routers import flights, routes, aircraft

logger = logging.getLogger("skyconnect")

app = FastAPI(
    title="SkyConnect Airlines API",
    description=(
        "Sistema optimizado para Hito 3 — Caché Redis + métricas Prometheus.\n\n"
        "Los endpoints `GET /flights`, `GET /routes` y `GET /aircraft` "
        "utilizan Redis como capa de caché (cache-aside).\n\n"
        "Para pruebas sin caché: `CACHE_ENABLED=false`."
    ),
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

Instrumentator(
    should_group_status_codes=False,
    should_ignore_untemplated=True,
    excluded_handlers=["/metrics", "/health"],
).instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)

app.include_router(flights.router)
app.include_router(routes.router)
app.include_router(aircraft.router)


@app.on_event("startup")
def startup() -> None:
    """
    Espera a que PostgreSQL esté listo y crea las tablas si aún no existen.
    El init.sql ya las crea con datos; este create_all es un fallback para
    entornos locales sin Docker.
    """
    retries = 10
    for attempt in range(1, retries + 1):
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            Base.metadata.create_all(bind=engine)
            logger.info("Conexión a PostgreSQL exitosa.")
            return
        except OperationalError:
            logger.warning("Esperando a PostgreSQL… intento %d/%d", attempt, retries)
            time.sleep(2)
    raise RuntimeError("No se pudo conectar a PostgreSQL después de %d intentos." % retries)


@app.get("/health", tags=["health"])
def health():
    return {"status": "ok"}
