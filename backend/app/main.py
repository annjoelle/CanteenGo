"""CanteenGo API. All routes live under /api/v1; docs at /api/docs in development."""

from fastapi import APIRouter, FastAPI
from sqlalchemy import text

from app.auth.router import router as auth_router
from app.catalog.router import router as catalog_router
from app.db import engine
from app.errors import install_error_handlers

app = FastAPI(
    title="CanteenGo API",
    version="0.1.0",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
    redoc_url=None,
)
install_error_handlers(app)

api = APIRouter(prefix="/api/v1")
api.include_router(auth_router)
api.include_router(catalog_router)


@api.get("/health", tags=["meta"])
def health() -> dict:
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return {"status": "ok", "database": "ok"}


app.include_router(api)
