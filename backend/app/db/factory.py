from app.core.config import Settings
from app.db.sqlite_store import SQLiteStore
from app.db.store import DatabaseStore
from app.db.supabase_store import SupabaseStore


def create_store(settings: Settings) -> DatabaseStore:
    if settings.use_supabase:
        return SupabaseStore(settings.supabase_url, settings.supabase_service_role_key)
    return SQLiteStore(settings.resolved_db_path)
