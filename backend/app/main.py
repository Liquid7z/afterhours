import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timezone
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
from app.db.sqlite_store import SQLiteStore
from app.services.music_catalog import MusicCatalogService

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("afterhours.startup")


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


async def _periodic_catalog_refresh(app: FastAPI, interval_minutes: int) -> None:
    interval_sec = max(300, interval_minutes * 60)
    while True:
        await asyncio.sleep(interval_sec)
        try:
            fresh = await app.state.catalog.refresh_all_songs()
            if fresh:
                await app.state.store.upsert_tracks(fresh)
                app.state.last_catalog_sync_at = datetime.now(timezone.utc).isoformat()
                logger.info("Periodic catalog refresh updated %d tracks.", len(fresh))
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning("Periodic catalog refresh failed: %s", exc)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    store = create_store(settings)
    catalog = MusicCatalogService(
        jamendo_client_id=settings.jamendo_client_id,
        youtube_api_key=settings.youtube_api_key,
        musixmatch_api_key=settings.musixmatch_api_key,
        lastfm_api_key=settings.lastfm_api_key,
        theaudiodb_api_key=settings.theaudiodb_api_key,
        ticketmaster_api_key=settings.ticketmaster_api_key,
        provider_timeout_sec=settings.afterhours_provider_timeout_sec,
    )
    app.state.storage_warning = None
    await store.init()
    try:
        await ensure_seeded(store, catalog)
    except Exception as exc:
        if settings.use_supabase:
            logger.warning(
                "Supabase initialization failed (%s). Run supabase/setup_all.sql in Supabase SQL Editor. Falling back to local SQLite store so app remains online.",
                exc,
            )
            await store.close()
            store = SQLiteStore(settings.resolved_db_path)
            await store.init()
            await ensure_seeded(store, catalog)
            app.state.storage_warning = (
                "Supabase tables unavailable (run supabase/setup_all.sql in Supabase SQL Editor). Using local SQLite fallback."
            )
        else:
            raise
    app.state.store = store
    app.state.catalog = catalog
    app.state.last_catalog_sync_at = datetime.now(timezone.utc).isoformat()
    refresh_task = asyncio.create_task(
        _periodic_catalog_refresh(app, settings.afterhours_catalog_refresh_minutes)
    )
    try:
        yield
    finally:
        refresh_task.cancel()
        try:
            await refresh_task
        except asyncio.CancelledError:
            pass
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
