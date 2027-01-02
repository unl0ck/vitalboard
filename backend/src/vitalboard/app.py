from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import APIRouter, FastAPI
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy import text

from vitalboard.accounts import admin
from vitalboard.accounts import router as accounts
from vitalboard.config import Settings, get_settings
from vitalboard.db import Db, get_engine
from vitalboard.imports import data
from vitalboard.imports import router as imports
from vitalboard.insights import router as insights
from vitalboard.metrics import router as metrics
from vitalboard.observability import RequestLog
from vitalboard.samples import router as samples
from vitalboard.sync import apps_router
from vitalboard.sync.freereps import router as freereps
from vitalboard.sync.health_connect import errors as health_connect_errors
from vitalboard.sync.health_connect import router as health_connect
from vitalboard.web import SecurityMiddleware
from vitalboard.workouts import router as workouts

health = APIRouter(tags=["system"])


@health.get("/health")
async def healthcheck(db: Db) -> dict[str, str]:
    await db.execute(text("SELECT 1"))
    return {"status": "ok"}


# Jedes Modul bringt seinen Router mit. Ein neues Modul wird nur hier eingetragen.
API_ROUTERS = [
    health,
    accounts.auth,
    accounts.me,
    admin.router,
    metrics.router,
    imports.router,
    data.router,
    samples.router,
    workouts.router,
    insights.router,
    apps_router.router,
    health_connect.router,
]


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    yield
    await get_engine().dispose()


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    app = FastAPI(
        title="Vitalboard", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None
    )
    app.add_middleware(SecurityMiddleware, https=settings.secure)
    # Zuletzt hinzugefügt heißt ganz außen: Auch abgelehnte Anfragen werden erfasst.
    app.add_middleware(RequestLog)
    app.add_exception_handler(
        health_connect_errors.HealthConnectError, health_connect_errors.handle
    )
    app.add_exception_handler(freereps.SyncError, freereps.handle)
    # Bringt die vollen Pfade selbst mit, auch außerhalb von /api.
    app.include_router(freereps.router)
    api = APIRouter(prefix="/api")
    for router in API_ROUTERS:
        api.include_router(router)
    app.include_router(api)
    if settings.static_dir is not None:
        _serve_frontend(app, settings.static_dir.resolve())
    return app


def _serve_frontend(app: FastAPI, root: Path) -> None:
    @app.get("/{path:path}", include_in_schema=False, response_model=None)
    def frontend(path: str) -> FileResponse | JSONResponse:
        file = (root / path).resolve()
        if file.is_relative_to(root) and file.is_file():
            return FileResponse(file)
        if path.startswith(("api/", "assets/")):
            return JSONResponse({"detail": "Nicht gefunden"}, 404)
        # Alle übrigen Adressen gehören dem Router im Browser.
        return FileResponse(root / "index.html")
