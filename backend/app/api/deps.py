from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import Settings, get_settings
from app.core.security import decode_access_token
from app.db.store import DatabaseStore
from app.services.music_catalog import MusicCatalogService

bearer_scheme = HTTPBearer(auto_error=False)


def get_store(request: Request) -> DatabaseStore:
    return request.app.state.store


def get_catalog(request: Request) -> MusicCatalogService:
    return request.app.state.catalog


async def get_optional_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    store: DatabaseStore = Depends(get_store),
    settings: Settings = Depends(get_settings),
) -> dict | None:
    if not creds:
        return None
    payload = decode_access_token(creds.credentials, settings.afterhours_jwt_secret)
    if not payload or not payload.get("sub"):
        return None
    return await store.get_user_by_id(payload["sub"])


async def get_current_user(
    user: dict | None = Depends(get_optional_user),
) -> dict:
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )
    return user
