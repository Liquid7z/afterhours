from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.core.config import get_settings
from app.db.factory import create_store
from app.db.seed import ensure_seeded
from app.services.music_catalog import MusicCatalogService

logging.basicConfig(level=logging.INFO)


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
    return app


app = create_app()
