import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _jloads(val: Any, default: Any) -> Any:
    if val is None:
        return default
    if isinstance(val, (list, dict)):
        return val
    try:
        return json.loads(val)
    except Exception:
        return default


class SQLiteStore:
    backend_name = "sqlite_local"

    def __init__(self, db_path: Path):
        self.db_path = db_path
        self.conn: sqlite3.Connection | None = None

    async def init(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON;")
        self._create_tables()

    async def close(self) -> None:
        if self.conn is not None:
            self.conn.close()
            self.conn = None

    def _c(self) -> sqlite3.Connection:
        assert self.conn is not None, "SQLiteStore not initialized"
        return self.conn

    def _create_tables(self) -> None:
        c = self._c()
        c.executescript(
            """
            CREATE TABLE IF NOT EXISTS profiles (
              id TEXT PRIMARY KEY,
              email TEXT UNIQUE,
              username TEXT UNIQUE NOT NULL,
              display_name TEXT NOT NULL,
              password_hash TEXT,
              bio TEXT NOT NULL DEFAULT '',
              avatar_color TEXT NOT NULL DEFAULT '#ff3b6b',
              home_region TEXT NOT NULL DEFAULT 'Pan-India',
              city TEXT NOT NULL DEFAULT '',
              preferred_regions TEXT NOT NULL DEFAULT '[]',
              favorite_artists TEXT NOT NULL DEFAULT '[]',
              favorite_genres TEXT NOT NULL DEFAULT '[]',
              favorite_languages TEXT NOT NULL DEFAULT '[]',
              preferred_decades TEXT NOT NULL DEFAULT '[]',
              preferred_moods TEXT NOT NULL DEFAULT '[]',
              favorite_songs TEXT NOT NULL DEFAULT '[]',
              onboarding_completed INTEGER NOT NULL DEFAULT 0,
              is_demo INTEGER NOT NULL DEFAULT 0,
              created_at TEXT NOT NULL,
              updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS user_privacy_settings (
              user_id TEXT PRIMARY KEY REFERENCES profiles(id) ON DELETE CASCADE,
              save_listening_history INTEGER NOT NULL DEFAULT 1,
              private_session INTEGER NOT NULL DEFAULT 0,
              allow_tastematch INTEGER NOT NULL DEFAULT 1,
              show_public_activity INTEGER NOT NULL DEFAULT 1,
              show_public_social INTEGER NOT NULL DEFAULT 1,
              updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS tracks (
              id TEXT PRIMARY KEY,
              external_source TEXT NOT NULL,
              external_id TEXT NOT NULL,
              title TEXT NOT NULL,
              artist TEXT NOT NULL,
              album TEXT NOT NULL DEFAULT '',
              genre TEXT NOT NULL DEFAULT 'Indie',
              mood TEXT NOT NULL DEFAULT 'Chill',
              language TEXT NOT NULL DEFAULT 'Hindi',
              region TEXT NOT NULL DEFAULT 'Pan-India',
              state TEXT NOT NULL DEFAULT '',
              is_indian INTEGER NOT NULL DEFAULT 1,
              chart_rank INTEGER,
              chart_source TEXT NOT NULL DEFAULT '',
              category_tags TEXT NOT NULL DEFAULT '[]',
              decade TEXT NOT NULL DEFAULT '2020s',
              release_year INTEGER NOT NULL DEFAULT 2024,
              duration_sec INTEGER NOT NULL DEFAULT 30,
              highlight_start_sec INTEGER NOT NULL DEFAULT 0,
              stream_url TEXT NOT NULL,
              full_song_url TEXT,
              youtube_video_id TEXT,
              is_preview INTEGER NOT NULL DEFAULT 0,
              artwork_url TEXT NOT NULL DEFAULT '',
              license_note TEXT NOT NULL DEFAULT 'Authorized stream',
              attribution_url TEXT NOT NULL DEFAULT '',
              tags TEXT NOT NULL DEFAULT '[]',
              lyrics_moments TEXT NOT NULL DEFAULT '[]',
              lyrics_licensed INTEGER NOT NULL DEFAULT 0,
              synced_lyrics TEXT NOT NULL DEFAULT '[]',
              trending_score REAL NOT NULL DEFAULT 0,
              is_classic INTEGER NOT NULL DEFAULT 0,
              created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS listening_interactions (
              id TEXT PRIMARY KEY,
              user_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
              track_id TEXT NOT NULL REFERENCES tracks(id) ON DELETE CASCADE,
              event_type TEXT NOT NULL,
              listen_seconds INTEGER NOT NULL DEFAULT 0,
              completion_ratio REAL NOT NULL DEFAULT 0,
              time_of_day TEXT NOT NULL DEFAULT 'evening',
              context_mode TEXT NOT NULL DEFAULT 'feed',
              created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS liked_tracks (
              user_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
              track_id TEXT NOT NULL REFERENCES tracks(id) ON DELETE CASCADE,
              created_at TEXT NOT NULL,
              PRIMARY KEY (user_id, track_id)
            );

            CREATE TABLE IF NOT EXISTS playlists (
              id TEXT PRIMARY KEY,
              owner_id TEXT REFERENCES profiles(id) ON DELETE CASCADE,
              title TEXT NOT NULL,
              description TEXT NOT NULL DEFAULT '',
              mood TEXT NOT NULL DEFAULT 'Chill',
              is_public INTEGER NOT NULL DEFAULT 1,
              is_mood_curated INTEGER NOT NULL DEFAULT 0,
              cover_gradient TEXT NOT NULL DEFAULT 'from-rose-500 via-fuchsia-600 to-indigo-700',
              created_at TEXT NOT NULL,
              updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS playlist_tracks (
              playlist_id TEXT NOT NULL REFERENCES playlists(id) ON DELETE CASCADE,
              track_id TEXT NOT NULL REFERENCES tracks(id) ON DELETE CASCADE,
              position INTEGER NOT NULL DEFAULT 0,
              added_by TEXT REFERENCES profiles(id) ON DELETE SET NULL,
              added_at TEXT NOT NULL,
              PRIMARY KEY (playlist_id, track_id)
            );

            CREATE TABLE IF NOT EXISTS track_comments (
              id TEXT PRIMARY KEY,
              track_id TEXT NOT NULL REFERENCES tracks(id) ON DELETE CASCADE,
              user_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
              content TEXT NOT NULL,
              timestamp_sec INTEGER,
              quote_line TEXT,
              likes_count INTEGER NOT NULL DEFAULT 0,
              created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS track_vibes (
              id TEXT PRIMARY KEY,
              track_id TEXT NOT NULL REFERENCES tracks(id) ON DELETE CASCADE,
              user_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
              vibe_name TEXT NOT NULL,
              visual_preset TEXT NOT NULL,
              palette TEXT NOT NULL DEFAULT '["#ff3b6b", "#8b5cf6"]',
              caption TEXT NOT NULL DEFAULT '',
              created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS music_shares (
              id TEXT PRIMARY KEY,
              sender_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
              recipient_id TEXT REFERENCES profiles(id) ON DELETE SET NULL,
              track_id TEXT REFERENCES tracks(id) ON DELETE CASCADE,
              playlist_id TEXT REFERENCES playlists(id) ON DELETE CASCADE,
              share_type TEXT NOT NULL DEFAULT 'track',
              quote_text TEXT,
              card_theme TEXT NOT NULL DEFAULT 'neon-noir',
              share_slug TEXT UNIQUE NOT NULL,
              message TEXT NOT NULL DEFAULT '',
              created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS taste_snapshots (
              id TEXT PRIMARY KEY,
              user_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
              period_label TEXT NOT NULL,
              recorded_at TEXT NOT NULL,
              dominant_genres TEXT NOT NULL DEFAULT '{}',
              dominant_moods TEXT NOT NULL DEFAULT '{}',
              preferred_decades TEXT NOT NULL DEFAULT '{}',
              preferred_languages TEXT NOT NULL DEFAULT '{}',
              archetype TEXT NOT NULL DEFAULT 'Sonic Explorer',
              diversity_score REAL NOT NULL DEFAULT 0.5
            );

            CREATE TABLE IF NOT EXISTS user_follows (
              follower_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
              following_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
              created_at TEXT NOT NULL,
              PRIMARY KEY (follower_id, following_id)
            );

            CREATE TABLE IF NOT EXISTS user_taste_profiles (
              user_id TEXT PRIMARY KEY REFERENCES profiles(id) ON DELETE CASCADE,
              signal_fingerprint TEXT NOT NULL,
              profile_payload TEXT NOT NULL DEFAULT '{}',
              last_analyzed_at TEXT NOT NULL,
              updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS user_feed_history (
              user_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
              track_id TEXT NOT NULL REFERENCES tracks(id) ON DELETE CASCADE,
              shown_at TEXT NOT NULL,
              played_at TEXT,
              cooldown_until TEXT NOT NULL,
              session_id TEXT NOT NULL DEFAULT '',
              PRIMARY KEY (user_id, track_id)
            );

            CREATE TABLE IF NOT EXISTS disliked_tracks (
              user_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
              track_id TEXT NOT NULL REFERENCES tracks(id) ON DELETE CASCADE,
              created_at TEXT NOT NULL,
              PRIMARY KEY (user_id, track_id)
            );
            """
        )
        c.commit()
        self._ensure_india_columns()

    def _ensure_india_columns(self) -> None:
        c = self._c()
        profile_cols = {r["name"] for r in c.execute("PRAGMA table_info(profiles)").fetchall()}
        if "home_region" not in profile_cols:
            c.execute("ALTER TABLE profiles ADD COLUMN home_region TEXT NOT NULL DEFAULT 'Pan-India'")
        if "city" not in profile_cols:
            c.execute("ALTER TABLE profiles ADD COLUMN city TEXT NOT NULL DEFAULT ''")
        if "preferred_regions" not in profile_cols:
            c.execute("ALTER TABLE profiles ADD COLUMN preferred_regions TEXT NOT NULL DEFAULT '[]'")
        track_cols = {r["name"] for r in c.execute("PRAGMA table_info(tracks)").fetchall()}
        if "region" not in track_cols:
            c.execute("ALTER TABLE tracks ADD COLUMN region TEXT NOT NULL DEFAULT 'Pan-India'")
        if "is_indian" not in track_cols:
            c.execute("ALTER TABLE tracks ADD COLUMN is_indian INTEGER NOT NULL DEFAULT 1")
        if "chart_rank" not in track_cols:
            c.execute("ALTER TABLE tracks ADD COLUMN chart_rank INTEGER")
        if "chart_source" not in track_cols:
            c.execute("ALTER TABLE tracks ADD COLUMN chart_source TEXT NOT NULL DEFAULT ''")
        if "category_tags" not in track_cols:
            c.execute("ALTER TABLE tracks ADD COLUMN category_tags TEXT NOT NULL DEFAULT '[]'")
        if "state" not in track_cols:
            c.execute("ALTER TABLE tracks ADD COLUMN state TEXT NOT NULL DEFAULT ''")
        if "highlight_start_sec" not in track_cols:
            c.execute("ALTER TABLE tracks ADD COLUMN highlight_start_sec INTEGER NOT NULL DEFAULT 0")
        if "full_song_url" not in track_cols:
            c.execute("ALTER TABLE tracks ADD COLUMN full_song_url TEXT")
        if "youtube_video_id" not in track_cols:
            c.execute("ALTER TABLE tracks ADD COLUMN youtube_video_id TEXT")
        if "lyrics_licensed" not in track_cols:
            c.execute("ALTER TABLE tracks ADD COLUMN lyrics_licensed INTEGER NOT NULL DEFAULT 0")
        if "synced_lyrics" not in track_cols:
            c.execute("ALTER TABLE tracks ADD COLUMN synced_lyrics TEXT NOT NULL DEFAULT '[]'")
        c.commit()

    def _row_to_user(self, row: sqlite3.Row | None) -> dict[str, Any] | None:
        if row is None:
            return None
        d = dict(row)
        for k in (
            "preferred_regions",
            "favorite_artists",
            "favorite_genres",
            "favorite_languages",
            "preferred_decades",
            "preferred_moods",
            "favorite_songs",
        ):
            d[k] = _jloads(d.get(k), [])
        d["onboarding_completed"] = bool(d.get("onboarding_completed", 0))
        d["is_demo"] = bool(d.get("is_demo", 0))
        return d

    def _row_to_track(self, row: sqlite3.Row | None) -> dict[str, Any] | None:
        if row is None:
            return None
        d = dict(row)
        d["is_preview"] = bool(d.get("is_preview", 0))
        d["is_classic"] = bool(d.get("is_classic", 0))
        d["is_indian"] = bool(d.get("is_indian", 1))
        d["lyrics_licensed"] = bool(d.get("lyrics_licensed", 0))
        d["tags"] = _jloads(d.get("tags"), [])
        d["category_tags"] = _jloads(d.get("category_tags"), [])
        d["lyrics_moments"] = _jloads(d.get("lyrics_moments"), [])
        d["synced_lyrics"] = _jloads(d.get("synced_lyrics"), [])
        return d

    def _row_to_privacy(self, row: sqlite3.Row | None, user_id: str) -> dict[str, Any]:
        if row is None:
            return {
                "user_id": user_id,
                "save_listening_history": True,
                "private_session": False,
                "allow_tastematch": True,
                "show_public_activity": True,
                "show_public_social": True,
                "updated_at": _now_iso(),
            }
        d = dict(row)
        for k in (
            "save_listening_history",
            "private_session",
            "allow_tastematch",
            "show_public_activity",
            "show_public_social",
        ):
            d[k] = bool(d.get(k, 1))
        return d

    async def get_user_by_id(self, user_id: str) -> dict[str, Any] | None:
        row = self._c().execute("SELECT * FROM profiles WHERE id = ?", (user_id,)).fetchone()
        return self._row_to_user(row)

    async def get_user_by_login(self, email_or_username: str) -> dict[str, Any] | None:
        key = email_or_username.strip().lower()
        row = (
            self._c()
            .execute(
                "SELECT * FROM profiles WHERE lower(email) = ? OR lower(username) = ?",
                (key, key),
            )
            .fetchone()
        )
        return self._row_to_user(row)

    async def create_user(self, data: dict[str, Any]) -> dict[str, Any]:
        c = self._c()
        uid = data.get("id") or str(uuid.uuid4())
        now = data.get("created_at") or _now_iso()
        c.execute(
            """
            INSERT INTO profiles (
              id, email, username, display_name, password_hash, bio, avatar_color,
              home_region, city, preferred_regions,
              favorite_artists, favorite_genres, favorite_languages, preferred_decades,
              preferred_moods, favorite_songs, onboarding_completed, is_demo, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                uid,
                data.get("email"),
                data["username"],
                data["display_name"],
                data.get("password_hash"),
                data.get("bio", ""),
                data.get("avatar_color", "#ff3b6b"),
                data.get("home_region", "Pan-India"),
                data.get("city", ""),
                json.dumps(data.get("preferred_regions", [])),
                json.dumps(data.get("favorite_artists", [])),
                json.dumps(data.get("favorite_genres", [])),
                json.dumps(data.get("favorite_languages", [])),
                json.dumps(data.get("preferred_decades", [])),
                json.dumps(data.get("preferred_moods", [])),
                json.dumps(data.get("favorite_songs", [])),
                int(bool(data.get("onboarding_completed", False))),
                int(bool(data.get("is_demo", False))),
                now,
                now,
            ),
        )
        c.execute(
            """
            INSERT OR IGNORE INTO user_privacy_settings (
              user_id, save_listening_history, private_session, allow_tastematch,
              show_public_activity, show_public_social, updated_at
            ) VALUES (?, 1, 0, 1, 1, 1, ?)
            """,
            (uid, now),
        )
        c.commit()
        user = await self.get_user_by_id(uid)
        assert user is not None
        return user

    async def update_user_preferences(self, user_id: str, updates: dict[str, Any]) -> dict[str, Any] | None:
        c = self._c()
        json_fields = {
            "preferred_regions",
            "favorite_artists",
            "favorite_genres",
            "favorite_languages",
            "preferred_decades",
            "preferred_moods",
            "favorite_songs",
        }
        allowed = json_fields | {"bio", "display_name", "avatar_color", "home_region", "city", "onboarding_completed"}
        sets: list[str] = []
        vals: list[Any] = []
        for k, v in updates.items():
            if k not in allowed or v is None:
                continue
            sets.append(f"{k} = ?")
            if k in json_fields:
                vals.append(json.dumps(v))
            elif k == "onboarding_completed":
                vals.append(int(bool(v)))
            else:
                vals.append(v)
        if sets:
            sets.append("updated_at = ?")
            vals.append(_now_iso())
            vals.append(user_id)
            c.execute(f"UPDATE profiles SET {', '.join(sets)} WHERE id = ?", vals)
            c.commit()
        return await self.get_user_by_id(user_id)

    async def list_users(self) -> list[dict[str, Any]]:
        rows = self._c().execute("SELECT * FROM profiles ORDER BY created_at ASC").fetchall()
        return [u for r in rows if (u := self._row_to_user(r)) is not None]

    async def get_privacy(self, user_id: str) -> dict[str, Any]:
        row = (
            self._c()
            .execute("SELECT * FROM user_privacy_settings WHERE user_id = ?", (user_id,))
            .fetchone()
        )
        return self._row_to_privacy(row, user_id)

    async def update_privacy(self, user_id: str, updates: dict[str, Any]) -> dict[str, Any]:
        c = self._c()
        current = await self.get_privacy(user_id)
        merged = {**current, **{k: v for k, v in updates.items() if v is not None}, "updated_at": _now_iso()}
        c.execute(
            """
            INSERT INTO user_privacy_settings (
              user_id, save_listening_history, private_session, allow_tastematch,
              show_public_activity, show_public_social, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
              save_listening_history = excluded.save_listening_history,
              private_session = excluded.private_session,
              allow_tastematch = excluded.allow_tastematch,
              show_public_activity = excluded.show_public_activity,
              show_public_social = excluded.show_public_social,
              updated_at = excluded.updated_at
            """,
            (
                user_id,
                int(bool(merged["save_listening_history"])),
                int(bool(merged["private_session"])),
                int(bool(merged["allow_tastematch"])),
                int(bool(merged["show_public_activity"])),
                int(bool(merged["show_public_social"])),
                merged["updated_at"],
            ),
        )
        c.commit()
        return await self.get_privacy(user_id)

    async def clear_listening_history(self, user_id: str) -> int:
        c = self._c()
        cur = c.execute("DELETE FROM listening_interactions WHERE user_id = ?", (user_id,))
        c.commit()
        return cur.rowcount

    async def upsert_tracks(self, tracks: list[dict[str, Any]]) -> None:
        if not tracks:
            return
        c = self._c()
        now = _now_iso()
        for t in tracks:
            c.execute(
                """
                INSERT INTO tracks (
                  id, external_source, external_id, title, artist, album, genre, mood,
                  language, region, state, is_indian, chart_rank, chart_source, category_tags,
                  decade, release_year, duration_sec, highlight_start_sec, stream_url, full_song_url, youtube_video_id, is_preview,
                  artwork_url, license_note, attribution_url, tags, lyrics_moments,
                  lyrics_licensed, synced_lyrics, trending_score, is_classic, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                  stream_url = excluded.stream_url,
                  full_song_url = COALESCE(excluded.full_song_url, tracks.full_song_url),
                  youtube_video_id = COALESCE(excluded.youtube_video_id, tracks.youtube_video_id),
                  artwork_url = CASE WHEN excluded.artwork_url != '' THEN excluded.artwork_url ELSE tracks.artwork_url END,
                  state = CASE WHEN excluded.state != '' THEN excluded.state ELSE tracks.state END,
                  lyrics_licensed = MAX(tracks.lyrics_licensed, excluded.lyrics_licensed),
                  synced_lyrics = CASE WHEN excluded.synced_lyrics != '[]' THEN excluded.synced_lyrics ELSE tracks.synced_lyrics END,
                  trending_score = MAX(tracks.trending_score, excluded.trending_score),
                  chart_rank = COALESCE(excluded.chart_rank, tracks.chart_rank),
                  chart_source = CASE WHEN excluded.chart_source != '' THEN excluded.chart_source ELSE tracks.chart_source END,
                  category_tags = CASE WHEN excluded.category_tags != '[]' THEN excluded.category_tags ELSE tracks.category_tags END
                """,
                (
                    t["id"],
                    t["external_source"],
                    t["external_id"],
                    t["title"],
                    t["artist"],
                    t.get("album", ""),
                    t.get("genre", "Indie"),
                    t.get("mood", "Chill"),
                    t.get("language", "Hindi"),
                    t.get("region", "Pan-India"),
                    t.get("state", ""),
                    int(bool(t.get("is_indian", True))),
                    t.get("chart_rank"),
                    t.get("chart_source", ""),
                    json.dumps(t.get("category_tags", [])),
                    t.get("decade", "2020s"),
                    int(t.get("release_year", 2024)),
                    int(t.get("duration_sec", 30)),
                    int(t.get("highlight_start_sec", 0)),
                    t["stream_url"],
                    t.get("full_song_url"),
                    t.get("youtube_video_id"),
                    int(bool(t.get("is_preview", False))),
                    t.get("artwork_url", ""),
                    t.get("license_note", "Authorized stream"),
                    t.get("attribution_url", ""),
                    json.dumps(t.get("tags", [])),
                    json.dumps(t.get("lyrics_moments", [])),
                    int(bool(t.get("lyrics_licensed", False))),
                    json.dumps(t.get("synced_lyrics", [])),
                    float(t.get("trending_score", 0.0)),
                    int(bool(t.get("is_classic", False))),
                    t.get("created_at") or now,
                ),
            )
        c.commit()

    async def get_track(self, track_id: str) -> dict[str, Any] | None:
        row = self._c().execute("SELECT * FROM tracks WHERE id = ?", (track_id,)).fetchone()
        return self._row_to_track(row)

    async def list_tracks(
        self,
        *,
        genre: str | None = None,
        mood: str | None = None,
        decade: str | None = None,
        language: str | None = None,
        region: str | None = None,
        is_indian: bool | None = None,
        category_tag: str | None = None,
        is_classic: bool | None = None,
        search: str | None = None,
        limit: int = 40,
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if genre:
            clauses.append("lower(genre) = lower(?)")
            params.append(genre)
        if mood:
            clauses.append("lower(mood) = lower(?)")
            params.append(mood)
        if decade:
            clauses.append("lower(decade) = lower(?)")
            params.append(decade)
        if language:
            clauses.append("lower(language) = lower(?)")
            params.append(language)
        if region:
            clauses.append("lower(region) = lower(?)")
            params.append(region)
        if is_indian is not None:
            clauses.append("is_indian = ?")
            params.append(int(bool(is_indian)))
        if category_tag:
            clauses.append("lower(category_tags) LIKE ?")
            params.append(f'%"{category_tag.lower()}"%')
        if is_classic is not None:
            clauses.append("is_classic = ?")
            params.append(int(bool(is_classic)))
        if search:
            q = f"%{search.strip().lower()}%"
            clauses.append(
                "(lower(title) LIKE ? OR lower(artist) LIKE ? OR lower(genre) LIKE ? OR lower(mood) LIKE ? OR lower(language) LIKE ? OR lower(region) LIKE ?)"
            )
            params.extend([q, q, q, q, q, q])
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"SELECT * FROM tracks {where} ORDER BY is_indian DESC, CASE WHEN chart_rank IS NULL THEN 999 ELSE chart_rank END ASC, trending_score DESC, release_year DESC LIMIT ?"
        params.append(limit)
        rows = self._c().execute(sql, params).fetchall()
        return [t for r in rows if (t := self._row_to_track(r)) is not None]

    async def add_interaction(self, data: dict[str, Any]) -> dict[str, Any]:
        c = self._c()
        iid = data.get("id") or str(uuid.uuid4())
        now = data.get("created_at") or _now_iso()
        c.execute(
            """
            INSERT INTO listening_interactions (
              id, user_id, track_id, event_type, listen_seconds, completion_ratio,
              time_of_day, context_mode, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                iid,
                data["user_id"],
                data["track_id"],
                data["event_type"],
                int(data.get("listen_seconds", 0)),
                float(data.get("completion_ratio", 0.0)),
                data.get("time_of_day", "evening"),
                data.get("context_mode", "feed"),
                now,
            ),
        )
        c.commit()
        return {**data, "id": iid, "created_at": now}

    async def list_interactions(self, user_id: str, limit: int = 500) -> list[dict[str, Any]]:
        rows = (
            self._c()
            .execute(
                "SELECT * FROM listening_interactions WHERE user_id = ? ORDER BY created_at DESC LIMIT ?",
                (user_id, limit),
            )
            .fetchall()
        )
        return [dict(r) for r in rows]

    async def delete_interaction(self, user_id: str, interaction_id: str) -> bool:
        c = self._c()
        cur = c.execute(
            "DELETE FROM listening_interactions WHERE id = ? AND user_id = ?",
            (interaction_id, user_id),
        )
        c.commit()
        return cur.rowcount > 0

    async def like_track(self, user_id: str, track_id: str) -> None:
        c = self._c()
        c.execute(
            "INSERT OR IGNORE INTO liked_tracks (user_id, track_id, created_at) VALUES (?, ?, ?)",
            (user_id, track_id, _now_iso()),
        )
        c.commit()

    async def unlike_track(self, user_id: str, track_id: str) -> None:
        c = self._c()
        c.execute("DELETE FROM liked_tracks WHERE user_id = ? AND track_id = ?", (user_id, track_id))
        c.commit()

    async def get_liked_track_ids(self, user_id: str) -> list[str]:
        rows = (
            self._c()
            .execute("SELECT track_id FROM liked_tracks WHERE user_id = ? ORDER BY created_at DESC", (user_id,))
            .fetchall()
        )
        return [r["track_id"] for r in rows]

    async def get_track_like_counts(self, track_ids: list[str]) -> dict[str, int]:
        if not track_ids:
            return {}
        placeholders = ",".join("?" for _ in track_ids)
        rows = (
            self._c()
            .execute(
                f"SELECT track_id, COUNT(*) as cnt FROM liked_tracks WHERE track_id IN ({placeholders}) GROUP BY track_id",
                track_ids,
            )
            .fetchall()
        )
        return {r["track_id"]: int(r["cnt"]) for r in rows}

    async def dislike_track(self, user_id: str, track_id: str) -> None:
        c = self._c()
        c.execute(
            "INSERT OR IGNORE INTO disliked_tracks (user_id, track_id, created_at) VALUES (?, ?, ?)",
            (user_id, track_id, _now_iso()),
        )
        c.execute("DELETE FROM liked_tracks WHERE user_id = ? AND track_id = ?", (user_id, track_id))
        c.commit()

    async def undislike_track(self, user_id: str, track_id: str) -> None:
        c = self._c()
        c.execute("DELETE FROM disliked_tracks WHERE user_id = ? AND track_id = ?", (user_id, track_id))
        c.commit()

    async def get_disliked_track_ids(self, user_id: str) -> list[str]:
        rows = (
            self._c()
            .execute("SELECT track_id FROM disliked_tracks WHERE user_id = ? ORDER BY created_at DESC", (user_id,))
            .fetchall()
        )
        return [r["track_id"] for r in rows]

    async def get_active_cooldown_track_ids(self, user_id: str, now_iso: str) -> list[str]:
        rows = (
            self._c()
            .execute(
                "SELECT track_id FROM user_feed_history WHERE user_id = ? AND cooldown_until > ?",
                (user_id, now_iso),
            )
            .fetchall()
        )
        return [r["track_id"] for r in rows]

    async def record_feed_shown(
        self, user_id: str, track_ids: list[str], shown_at: str, cooldown_until: str, session_id: str = ""
    ) -> None:
        if not track_ids:
            return
        c = self._c()
        for tid in track_ids:
            c.execute(
                """
                INSERT INTO user_feed_history (user_id, track_id, shown_at, cooldown_until, session_id)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(user_id, track_id) DO UPDATE SET
                  shown_at = excluded.shown_at,
                  cooldown_until = excluded.cooldown_until,
                  session_id = excluded.session_id
                """,
                (user_id, tid, shown_at, cooldown_until, session_id),
            )
        c.commit()

    async def mark_feed_played(self, user_id: str, track_id: str, played_at: str) -> None:
        c = self._c()
        c.execute(
            """
            INSERT INTO user_feed_history (user_id, track_id, shown_at, played_at, cooldown_until, session_id)
            VALUES (?, ?, ?, ?, ?, 'play')
            ON CONFLICT(user_id, track_id) DO UPDATE SET
              played_at = excluded.played_at
            """,
            (user_id, track_id, played_at, played_at, played_at),
        )
        c.commit()

    async def clear_feed_cooldowns(self, user_id: str) -> int:
        c = self._c()
        cur = c.execute("DELETE FROM user_feed_history WHERE user_id = ?", (user_id,))
        c.commit()
        return cur.rowcount

    async def create_playlist(
        self, data: dict[str, Any], initial_track_ids: list[str] | None = None
    ) -> dict[str, Any]:
        c = self._c()
        pid = data.get("id") or str(uuid.uuid4())
        now = data.get("created_at") or _now_iso()
        c.execute(
            """
            INSERT INTO playlists (
              id, owner_id, title, description, mood, is_public, is_mood_curated,
              cover_gradient, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                pid,
                data.get("owner_id"),
                data["title"],
                data.get("description", ""),
                data.get("mood", "Chill"),
                int(bool(data.get("is_public", True))),
                int(bool(data.get("is_mood_curated", False))),
                data.get("cover_gradient", "from-rose-500 via-fuchsia-600 to-indigo-700"),
                now,
                now,
            ),
        )
        for idx, tid in enumerate(initial_track_ids or []):
            c.execute(
                """
                INSERT OR IGNORE INTO playlist_tracks (playlist_id, track_id, position, added_by, added_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (pid, tid, idx, data.get("owner_id"), now),
            )
        c.commit()
        pl = await self.get_playlist(pid)
        assert pl is not None
        return pl

    async def list_playlists(self, owner_id: str | None = None, include_public: bool = True) -> list[dict[str, Any]]:
        c = self._c()
        if owner_id and include_public:
            rows = c.execute(
                "SELECT * FROM playlists WHERE is_public = 1 OR owner_id = ? ORDER BY is_mood_curated DESC, updated_at DESC",
                (owner_id,),
            ).fetchall()
        elif owner_id:
            rows = c.execute(
                "SELECT * FROM playlists WHERE owner_id = ? ORDER BY updated_at DESC",
                (owner_id,),
            ).fetchall()
        else:
            rows = c.execute(
                "SELECT * FROM playlists WHERE is_public = 1 ORDER BY is_mood_curated DESC, updated_at DESC"
            ).fetchall()

        out: list[dict[str, Any]] = []
        for r in rows:
            pl = dict(r)
            pl["is_public"] = bool(pl["is_public"])
            pl["is_mood_curated"] = bool(pl["is_mood_curated"])
            trows = c.execute(
                """
                SELECT t.* FROM playlist_tracks pt
                JOIN tracks t ON t.id = pt.track_id
                WHERE pt.playlist_id = ?
                ORDER BY pt.position ASC, pt.added_at ASC
                """,
                (pl["id"],),
            ).fetchall()
            pl["tracks"] = [t for tr in trows if (t := self._row_to_track(tr)) is not None]
            pl["track_count"] = len(pl["tracks"])
            owner_name = "AFTERHOURS Curated"
            if pl.get("owner_id"):
                u = await self.get_user_by_id(pl["owner_id"])
                if u:
                    owner_name = u["display_name"]
            pl["owner_name"] = owner_name
            out.append(pl)
        return out

    async def get_playlist(self, playlist_id: str) -> dict[str, Any] | None:
        c = self._c()
        row = c.execute("SELECT * FROM playlists WHERE id = ?", (playlist_id,)).fetchone()
        if row is None:
            return None
        pl = dict(row)
        pl["is_public"] = bool(pl["is_public"])
        pl["is_mood_curated"] = bool(pl["is_mood_curated"])
        trows = c.execute(
            """
            SELECT t.* FROM playlist_tracks pt
            JOIN tracks t ON t.id = pt.track_id
            WHERE pt.playlist_id = ?
            ORDER BY pt.position ASC, pt.added_at ASC
            """,
            (playlist_id,),
        ).fetchall()
        pl["tracks"] = [t for tr in trows if (t := self._row_to_track(tr)) is not None]
        pl["track_count"] = len(pl["tracks"])
        owner_name = "AFTERHOURS Curated"
        if pl.get("owner_id"):
            u = await self.get_user_by_id(pl["owner_id"])
            if u:
                owner_name = u["display_name"]
        pl["owner_name"] = owner_name
        return pl

    async def add_track_to_playlist(self, playlist_id: str, track_id: str, added_by: str | None = None) -> None:
        c = self._c()
        row = c.execute(
            "SELECT COALESCE(MAX(position), -1) + 1 AS next_pos FROM playlist_tracks WHERE playlist_id = ?",
            (playlist_id,),
        ).fetchone()
        pos = int(row["next_pos"]) if row else 0
        c.execute(
            "INSERT OR IGNORE INTO playlist_tracks (playlist_id, track_id, position, added_by, added_at) VALUES (?, ?, ?, ?, ?)",
            (playlist_id, track_id, pos, added_by, _now_iso()),
        )
        c.execute("UPDATE playlists SET updated_at = ? WHERE id = ?", (_now_iso(), playlist_id))
        c.commit()

    async def remove_track_from_playlist(self, playlist_id: str, track_id: str) -> None:
        c = self._c()
        c.execute(
            "DELETE FROM playlist_tracks WHERE playlist_id = ? AND track_id = ?",
            (playlist_id, track_id),
        )
        c.commit()

    async def delete_playlist(self, playlist_id: str, owner_id: str) -> bool:
        c = self._c()
        cur = c.execute("DELETE FROM playlists WHERE id = ? AND owner_id = ?", (playlist_id, owner_id))
        c.commit()
        return cur.rowcount > 0

    async def add_comment(self, data: dict[str, Any]) -> dict[str, Any]:
        c = self._c()
        cid = data.get("id") or str(uuid.uuid4())
        now = data.get("created_at") or _now_iso()
        c.execute(
            """
            INSERT INTO track_comments (id, track_id, user_id, content, timestamp_sec, quote_line, likes_count, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                cid,
                data["track_id"],
                data["user_id"],
                data["content"],
                data.get("timestamp_sec"),
                data.get("quote_line"),
                int(data.get("likes_count", 0)),
                now,
            ),
        )
        c.commit()
        u = await self.get_user_by_id(data["user_id"])
        return {
            **data,
            "id": cid,
            "likes_count": int(data.get("likes_count", 0)),
            "created_at": now,
            "username": u["username"] if u else "listener",
            "display_name": u["display_name"] if u else "Listener",
            "avatar_color": u["avatar_color"] if u else "#ff3b6b",
        }

    async def list_comments(self, track_id: str) -> list[dict[str, Any]]:
        rows = (
            self._c()
            .execute(
                """
                SELECT tc.*, p.username, p.display_name, p.avatar_color
                FROM track_comments tc
                JOIN profiles p ON p.id = tc.user_id
                WHERE tc.track_id = ?
                ORDER BY tc.created_at DESC
                """,
                (track_id,),
            )
            .fetchall()
        )
        return [dict(r) for r in rows]

    async def like_comment(self, comment_id: str) -> dict[str, Any] | None:
        c = self._c()
        c.execute("UPDATE track_comments SET likes_count = likes_count + 1 WHERE id = ?", (comment_id,))
        c.commit()
        row = (
            c.execute(
                """
                SELECT tc.*, p.username, p.display_name, p.avatar_color
                FROM track_comments tc
                JOIN profiles p ON p.id = tc.user_id
                WHERE tc.id = ?
                """,
                (comment_id,),
            ).fetchone()
        )
        return dict(row) if row else None

    async def get_track_comment_counts(self, track_ids: list[str]) -> dict[str, int]:
        if not track_ids:
            return {}
        placeholders = ",".join("?" for _ in track_ids)
        rows = (
            self._c()
            .execute(
                f"SELECT track_id, COUNT(*) as cnt FROM track_comments WHERE track_id IN ({placeholders}) GROUP BY track_id",
                track_ids,
            )
            .fetchall()
        )
        return {r["track_id"]: int(r["cnt"]) for r in rows}

    async def add_vibe(self, data: dict[str, Any]) -> dict[str, Any]:
        c = self._c()
        vid = data.get("id") or str(uuid.uuid4())
        now = data.get("created_at") or _now_iso()
        c.execute(
            """
            INSERT INTO track_vibes (id, track_id, user_id, vibe_name, visual_preset, palette, caption, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                vid,
                data["track_id"],
                data["user_id"],
                data["vibe_name"],
                data["visual_preset"],
                json.dumps(data.get("palette", ["#ff3b6b", "#8b5cf6"])),
                data.get("caption", ""),
                now,
            ),
        )
        c.commit()
        u = await self.get_user_by_id(data["user_id"])
        return {
            **data,
            "id": vid,
            "created_at": now,
            "username": u["username"] if u else "listener",
            "display_name": u["display_name"] if u else "Listener",
        }

    async def list_vibes(self, track_id: str) -> list[dict[str, Any]]:
        rows = (
            self._c()
            .execute(
                """
                SELECT tv.*, p.username, p.display_name
                FROM track_vibes tv
                JOIN profiles p ON p.id = tv.user_id
                WHERE tv.track_id = ?
                ORDER BY tv.created_at DESC
                """,
                (track_id,),
            )
            .fetchall()
        )
        out = []
        for r in rows:
            d = dict(r)
            d["palette"] = _jloads(d.get("palette"), ["#ff3b6b", "#8b5cf6"])
            out.append(d)
        return out

    async def get_track_vibe_counts(self, track_ids: list[str]) -> dict[str, int]:
        if not track_ids:
            return {}
        placeholders = ",".join("?" for _ in track_ids)
        rows = (
            self._c()
            .execute(
                f"SELECT track_id, COUNT(*) as cnt FROM track_vibes WHERE track_id IN ({placeholders}) GROUP BY track_id",
                track_ids,
            )
            .fetchall()
        )
        return {r["track_id"]: int(r["cnt"]) for r in rows}

    async def add_share(self, data: dict[str, Any]) -> dict[str, Any]:
        c = self._c()
        sid = data.get("id") or str(uuid.uuid4())
        now = data.get("created_at") or _now_iso()
        slug = data.get("share_slug") or uuid.uuid4().hex[:10]
        c.execute(
            """
            INSERT INTO music_shares (
              id, sender_id, recipient_id, track_id, playlist_id, share_type,
              quote_text, card_theme, share_slug, message, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                sid,
                data["sender_id"],
                data.get("recipient_id"),
                data.get("track_id"),
                data.get("playlist_id"),
                data.get("share_type", "track"),
                data.get("quote_text"),
                data.get("card_theme", "neon-noir"),
                slug,
                data.get("message", ""),
                now,
            ),
        )
        c.commit()
        shares = await self.list_shares(limit=100)
        for s in shares:
            if s["id"] == sid:
                return s
        return {**data, "id": sid, "share_slug": slug, "created_at": now}

    async def list_shares(self, user_id: str | None = None, limit: int = 40) -> list[dict[str, Any]]:
        c = self._c()
        base_sql = """
            SELECT ms.*,
                   s.username AS sender_username, s.display_name AS sender_display_name,
                   r.username AS recipient_username,
                   t.title AS track_title, t.artist AS track_artist, t.artwork_url AS track_artwork,
                   pl.title AS playlist_title
            FROM music_shares ms
            JOIN profiles s ON s.id = ms.sender_id
            LEFT JOIN profiles r ON r.id = ms.recipient_id
            LEFT JOIN tracks t ON t.id = ms.track_id
            LEFT JOIN playlists pl ON pl.id = ms.playlist_id
        """
        if user_id:
            rows = c.execute(
                base_sql + " WHERE ms.sender_id = ? OR ms.recipient_id = ? ORDER BY ms.created_at DESC LIMIT ?",
                (user_id, user_id, limit),
            ).fetchall()
        else:
            rows = c.execute(base_sql + " ORDER BY ms.created_at DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]

    async def get_share_by_slug(self, slug: str) -> dict[str, Any] | None:
        rows = await self.list_shares(limit=200)
        for s in rows:
            if s.get("share_slug") == slug:
                return s
        return None

    async def list_snapshots(self, user_id: str) -> list[dict[str, Any]]:
        rows = (
            self._c()
            .execute("SELECT * FROM taste_snapshots WHERE user_id = ? ORDER BY recorded_at ASC", (user_id,))
            .fetchall()
        )
        out = []
        for r in rows:
            d = dict(r)
            for k in ("dominant_genres", "dominant_moods", "preferred_decades", "preferred_languages"):
                d[k] = _jloads(d.get(k), {})
            out.append(d)
        return out

    async def add_snapshot(self, data: dict[str, Any]) -> dict[str, Any]:
        c = self._c()
        sid = data.get("id") or str(uuid.uuid4())
        now = data.get("recorded_at") or _now_iso()
        c.execute(
            """
            INSERT INTO taste_snapshots (
              id, user_id, period_label, recorded_at, dominant_genres, dominant_moods,
              preferred_decades, preferred_languages, archetype, diversity_score
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                sid,
                data["user_id"],
                data["period_label"],
                now,
                json.dumps(data.get("dominant_genres", {})),
                json.dumps(data.get("dominant_moods", {})),
                json.dumps(data.get("preferred_decades", {})),
                json.dumps(data.get("preferred_languages", {})),
                data.get("archetype", "Sonic Explorer"),
                float(data.get("diversity_score", 0.5)),
            ),
        )
        c.commit()
        return {**data, "id": sid, "recorded_at": now}

    async def upsert_current_snapshot(self, user_id: str, period_label: str, data: dict[str, Any]) -> dict[str, Any]:
        c = self._c()
        existing = c.execute(
            "SELECT id FROM taste_snapshots WHERE user_id = ? AND period_label = ?",
            (user_id, period_label),
        ).fetchone()
        now = _now_iso()
        if existing:
            c.execute(
                """
                UPDATE taste_snapshots SET
                  recorded_at = ?, dominant_genres = ?, dominant_moods = ?,
                  preferred_decades = ?, preferred_languages = ?, archetype = ?, diversity_score = ?
                WHERE id = ?
                """,
                (
                    now,
                    json.dumps(data.get("dominant_genres", {})),
                    json.dumps(data.get("dominant_moods", {})),
                    json.dumps(data.get("preferred_decades", {})),
                    json.dumps(data.get("preferred_languages", {})),
                    data.get("archetype", "Sonic Explorer"),
                    float(data.get("diversity_score", 0.5)),
                    existing["id"],
                ),
            )
            c.commit()
            return {**data, "id": existing["id"], "user_id": user_id, "period_label": period_label, "recorded_at": now}
        return await self.add_snapshot({**data, "user_id": user_id, "period_label": period_label, "recorded_at": now})

    async def follow_user(self, follower_id: str, following_id: str) -> None:
        if follower_id == following_id:
            return
        c = self._c()
        c.execute(
            "INSERT OR IGNORE INTO user_follows (follower_id, following_id, created_at) VALUES (?, ?, ?)",
            (follower_id, following_id, _now_iso()),
        )
        c.commit()

    async def unfollow_user(self, follower_id: str, following_id: str) -> None:
        c = self._c()
        c.execute(
            "DELETE FROM user_follows WHERE follower_id = ? AND following_id = ?",
            (follower_id, following_id),
        )
        c.commit()

    async def get_following_ids(self, follower_id: str) -> list[str]:
        rows = (
            self._c()
            .execute("SELECT following_id FROM user_follows WHERE follower_id = ?", (follower_id,))
            .fetchall()
        )
        return [r["following_id"] for r in rows]

    async def get_cached_taste_profile(self, user_id: str) -> dict[str, Any] | None:
        row = self._c().execute("SELECT * FROM user_taste_profiles WHERE user_id = ?", (user_id,)).fetchone()
        if not row:
            return None
        d = dict(row)
        d["profile_payload"] = _jloads(d.get("profile_payload"), {})
        return d

    async def upsert_cached_taste_profile(
        self, user_id: str, signal_fingerprint: str, profile_payload: dict[str, Any], last_analyzed_at: str
    ) -> dict[str, Any]:
        c = self._c()
        now = _now_iso()
        c.execute(
            """
            INSERT INTO user_taste_profiles (user_id, signal_fingerprint, profile_payload, last_analyzed_at, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
              signal_fingerprint = excluded.signal_fingerprint,
              profile_payload = excluded.profile_payload,
              last_analyzed_at = excluded.last_analyzed_at,
              updated_at = excluded.updated_at
            """,
            (user_id, signal_fingerprint, json.dumps(profile_payload), last_analyzed_at, now),
        )
        c.commit()
        return {
            "user_id": user_id,
            "signal_fingerprint": signal_fingerprint,
            "profile_payload": profile_payload,
            "last_analyzed_at": last_analyzed_at,
            "updated_at": now,
        }
