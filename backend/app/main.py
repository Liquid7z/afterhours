from contextlib import asynccontextmanager
import logging
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import router
from app.core.config import get_settings
from app.db.factory import create_store
from app.db.seed import ensure_seeded
from app.services.music_catalog import MusicCatalogService

logging.basicConfig(level=logging.INFO)


def _find_frontend_dist() -> Path | None:
    backend_dir = Path(__file__).resolve().parents[1]
    repo_root = Path(__file__).resolve().parents[2]
    candidates = [
        backend_dir / "frontend_dist",
        repo_root / "frontend" / "dist",
    ]
    for c in candidates:
        if (c / "index.html").is_file():
            return c
    return None


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    store = create_store(settings)
    catalog = MusicCatalogService(
        jamendo_client_id=settings.jamendo_client_id,
        youtube_api_key=settings.youtube_api_key,
    )
    await store.init()
    await ensure_seeded(store, catalog)
    app.state.store = store
    app.state.catalog = catalog
    try:
        yield
    finally:
        await catalog.close()
        await store.close()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="AFTERHOURS API",
        description="Social Music Discovery & Taste Intelligence Platform",
        version="1.0.0",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(router)

    dist_dir = _find_frontend_dist()
    if dist_dir is not None:
        assets_dir = dist_dir / "assets"
        if assets_dir.is_dir():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        @app.get("/", include_in_schema=False)
        @app.get("/{full_path:path}", include_in_schema=False)
        async def serve_spa(full_path: str = ""):
            if full_path.startswith("api/") or full_path == "api":
                raise HTTPException(status_code=404, detail="API route not found")
            candidate = (dist_dir / full_path).resolve()
            if full_path and candidate.is_file() and str(candidate).startswith(str(dist_dir.resolve())):
                return FileResponse(str(candidate))
            return FileResponse(str(dist_dir / "index.html"))

    return app


app = create_app()
