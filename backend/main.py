from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from backend.api.companion_api import router as companion_router
from backend.api.health_api import router as health_router
from backend.api.skeleton_api import router as skeleton_router
from backend.config import APP_NAME, APP_VERSION


FRONTEND_DIR = Path(__file__).resolve().parents[1] / "frontend"


def create_app() -> FastAPI:
    app = FastAPI(title=APP_NAME, version=APP_VERSION)
    app.include_router(health_router, prefix="/api")
    app.include_router(skeleton_router, prefix="/api")
    app.include_router(companion_router, prefix="/api")
    app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
    return app


app = create_app()
