from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    supabase_url: str = ""
    supabase_anon_key: str = ""
    supabase_service_role_key: str = ""
    jamendo_client_id: str = ""
    youtube_api_key: str = ""
    musixmatch_api_key: str = ""
    lastfm_api_key: str = ""
    theaudiodb_api_key: str = ""
    ticketmaster_api_key: str = ""

    afterhours_jwt_secret: str = "afterhours-local-dev-secret-change-in-production"
    afterhours_db_path: str = "./data/afterhours.db"
    afterhours_cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    afterhours_feed_cooldown_hours: float = 12.0
    afterhours_catalog_refresh_minutes: int = 60
    afterhours_provider_timeout_sec: float = 12.0

    @property
    def use_supabase(self) -> bool:
        return bool(self.supabase_url.strip() and self.supabase_service_role_key.strip())

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.afterhours_cors_origins.split(",") if o.strip()]

    @property
    def resolved_db_path(self) -> Path:
        p = Path(self.afterhours_db_path)
        if not p.is_absolute():
            p = Path(__file__).resolve().parents[2] / p
        p.parent.mkdir(parents=True, exist_ok=True)
        return p


@lru_cache
def get_settings() -> Settings:
    return Settings()
