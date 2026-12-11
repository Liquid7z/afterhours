import uuid
from datetime import datetime, timezone
from typing import Any
import httpx


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class SupabaseStore:
    """Real Supabase PostgREST adapter implementing DatabaseStore."""

    backend_name = "supabase_cloud"

    def __init__(self, supabase_url: str, service_role_key: str):
        self.base_url = supabase_url.rstrip("/")
        self.rest_url = f"{self.base_url}/rest/v1"
        self.headers = {
            "apikey": service_role_key,
            "Authorization": f"Bearer {service_role_key}",
            "Content-Type": "application/json",
            "Prefer": "return=representation",
        }
        self.client: httpx.AsyncClient | None = None

    async def init(self) -> None:
        self.client = httpx.AsyncClient(headers=self.headers, timeout=15.0)

    async def close(self) -> None:
        if self.client is not None:
            await self.client.aclose()
            self.client = None

    def _c(self) -> httpx.AsyncClient:
        assert self.client is not None, "SupabaseStore not initialized"
        return self.client

    async def _get(self, table: str, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        r = await self._c().get(f"{self.rest_url}/{table}", params=params or {})
        r.raise_for_status()
        return r.json()

    async def _post(self, table: str, payload: Any, prefer: str = "return=representation") -> Any:
        headers = {"Prefer": prefer}
        r = await self._c().post(f"{self.rest_url}/{table}", json=payload, headers=headers)
        r.raise_for_status()
        return r.json() if r.content else []

    async def _patch(self, table: str, params: dict[str, Any], payload: dict[str, Any]) -> list[dict[str, Any]]:
        r = await self._c().patch(f"{self.rest_url}/{table}", params=params, json=payload)
        r.raise_for_status()
        return r.json() if r.content else []

    async def _delete(self, table: str, params: dict[str, Any]) -> list[dict[str, Any]]:
        r = await self._c().delete(f"{self.rest_url}/{table}", params=params)
        r.raise_for_status()
        return r.json() if r.content else []

    async def get_user_by_id(self, user_id: str) -> dict[str, Any] | None:
        rows = await self._get("profiles", {"id": f"eq.{user_id}", "limit": 1})
        return rows[0] if rows else None

    async def get_user_by_login(self, email_or_username: str) -> dict[str, Any] | None:
        key = email_or_username.strip().lower()
        rows = await self._get("profiles", {"or": f"(email.ilike.{key},username.ilike.{key})", "limit": 1})
        return rows[0] if rows else None

    async def create_user(self, data: dict[str, Any]) -> dict[str, Any]:
        uid = data.get("id") or str(uuid.uuid4())
        now = data.get("created_at") or _now_iso()
        payload = {
            "id": uid,
            "email": data.get("email"),
            "username": data["username"],
            "display_name": data["display_name"],
            "password_hash": data.get("password_hash"),
            "bio": data.get("bio", ""),
            "avatar_color": data.get("avatar_color", "#ff3b6b"),
            "home_region": data.get("home_region", "Pan-India"),
            "city": data.get("city", ""),
            "preferred_regions": data.get("preferred_regions", []),
            "favorite_artists": data.get("favorite_artists", []),
            "favorite_genres": data.get("favorite_genres", []),
            "favorite_languages": data.get("favorite_languages", []),
            "preferred_decades": data.get("preferred_decades", []),
            "preferred_moods": data.get("preferred_moods", []),
            "favorite_songs": data.get("favorite_songs", []),
            "onboarding_completed": bool(data.get("onboarding_completed", False)),
            "is_demo": bool(data.get("is_demo", False)),
            "created_at": now,
            "updated_at": now,
        }
        rows = await self._post("profiles", payload)
        await self._post(
            "user_privacy_settings",
            {"user_id": uid, "updated_at": now},
            prefer="resolution=ignore-duplicates,return=representation",
        )
        return rows[0]

    async def update_user_preferences(self, user_id: str, updates: dict[str, Any]) -> dict[str, Any] | None:
        clean = {k: v for k, v in updates.items() if v is not None}
        if not clean:
            return await self.get_user_by_id(user_id)
        clean["updated_at"] = _now_iso()
        rows = await self._patch("profiles", {"id": f"eq.{user_id}"}, clean)
        return rows[0] if rows else None

    async def list_users(self) -> list[dict[str, Any]]:
        return await self._get("profiles", {"order": "created_at.asc"})

    async def get_privacy(self, user_id: str) -> dict[str, Any]:
        rows = await self._get("user_privacy_settings", {"user_id": f"eq.{user_id}", "limit": 1})
        if rows:
            return rows[0]
        return {
            "user_id": user_id,
            "save_listening_history": True,
            "private_session": False,
            "allow_tastematch": True,
            "show_public_activity": True,
            "show_public_social": True,
            "updated_at": _now_iso(),
        }

    async def update_privacy(self, user_id: str, updates: dict[str, Any]) -> dict[str, Any]:
        current = await self.get_privacy(user_id)
        merged = {**current, **{k: v for k, v in updates.items() if v is not None}, "user_id": user_id, "updated_at": _now_iso()}
        rows = await self._post("user_privacy_settings", merged, prefer="resolution=merge-duplicates,return=representation")
        return rows[0]

    async def clear_listening_history(self, user_id: str) -> int:
        rows = await self._delete("listening_interactions", {"user_id": f"eq.{user_id}"})
        return len(rows)

    async def upsert_tracks(self, tracks: list[dict[str, Any]]) -> None:
        if not tracks:
            return
        now = _now_iso()
        payload = [
            {
                "id": t["id"],
                "external_source": t["external_source"],
                "external_id": t["external_id"],
                "title": t["title"],
                "artist": t["artist"],
                "album": t.get("album", ""),
                "genre": t.get("genre", "Indie"),
                "mood": t.get("mood", "Chill"),
                "language": t.get("language", "Hindi"),
                "region": t.get("region", "Pan-India"),
                "state": t.get("state", ""),
                "is_indian": bool(t.get("is_indian", True)),
                "chart_rank": t.get("chart_rank"),
                "chart_source": t.get("chart_source", ""),
                "category_tags": t.get("category_tags", []),
                "decade": t.get("decade", "2020s"),
                "release_year": int(t.get("release_year", 2024)),
                "duration_sec": int(t.get("duration_sec", 30)),
                "highlight_start_sec": int(t.get("highlight_start_sec", 0)),
                "stream_url": t["stream_url"],
                "full_song_url": t.get("full_song_url"),
                "youtube_video_id": t.get("youtube_video_id"),
                "is_preview": bool(t.get("is_preview", False)),
                "artwork_url": t.get("artwork_url", ""),
                "license_note": t.get("license_note", "Authorized stream"),
                "attribution_url": t.get("attribution_url", ""),
                "tags": t.get("tags", []),
                "lyrics_moments": t.get("lyrics_moments", []),
                "lyrics_licensed": bool(t.get("lyrics_licensed", False)),
                "synced_lyrics": t.get("synced_lyrics", []),
                "trending_score": float(t.get("trending_score", 0.0)),
                "is_classic": bool(t.get("is_classic", False)),
                "created_at": t.get("created_at") or now,
            }
            for t in tracks
        ]
        for i in range(0, len(payload), 25):
            await self._post("tracks", payload[i : i + 25], prefer="resolution=merge-duplicates,return=minimal")

    async def get_track(self, track_id: str) -> dict[str, Any] | None:
        rows = await self._get("tracks", {"id": f"eq.{track_id}", "limit": 1})
        return rows[0] if rows else None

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
        params: dict[str, Any] = {"order": "is_indian.desc,chart_rank.asc.nullslast,trending_score.desc,release_year.desc", "limit": limit}
        if genre:
            params["genre"] = f"ilike.{genre}"
        if mood:
            params["mood"] = f"ilike.{mood}"
        if decade:
            params["decade"] = f"ilike.{decade}"
        if language:
            params["language"] = f"ilike.{language}"
        if region:
            params["region"] = f"ilike.{region}"
        if is_indian is not None:
            params["is_indian"] = f"eq.{str(is_indian).lower()}"
        if category_tag:
            params["category_tags"] = f"cs.[\"{category_tag}\"]"
        if is_classic is not None:
            params["is_classic"] = f"eq.{str(is_classic).lower()}"
        if search:
            q = search.strip()
            params["or"] = f"(title.ilike.*{q}*,artist.ilike.*{q}*,genre.ilike.*{q}*,mood.ilike.*{q}*,language.ilike.*{q}*)"
        return await self._get("tracks", params)

    async def add_interaction(self, data: dict[str, Any]) -> dict[str, Any]:
        payload = {**data, "id": data.get("id") or str(uuid.uuid4()), "created_at": data.get("created_at") or _now_iso()}
        rows = await self._post("listening_interactions", payload)
        return rows[0]

    async def list_interactions(self, user_id: str, limit: int = 500) -> list[dict[str, Any]]:
        return await self._get("listening_interactions", {"user_id": f"eq.{user_id}", "order": "created_at.desc", "limit": limit})

    async def delete_interaction(self, user_id: str, interaction_id: str) -> bool:
        rows = await self._delete("listening_interactions", {"id": f"eq.{interaction_id}", "user_id": f"eq.{user_id}"})
        return len(rows) > 0

    async def like_track(self, user_id: str, track_id: str) -> None:
        await self._post(
            "liked_tracks",
            {"user_id": user_id, "track_id": track_id, "created_at": _now_iso()},
            prefer="resolution=ignore-duplicates,return=minimal",
        )

    async def unlike_track(self, user_id: str, track_id: str) -> None:
        await self._delete("liked_tracks", {"user_id": f"eq.{user_id}", "track_id": f"eq.{track_id}"})

    async def get_liked_track_ids(self, user_id: str) -> list[str]:
        rows = await self._get("liked_tracks", {"user_id": f"eq.{user_id}", "select": "track_id", "order": "created_at.desc"})
        return [r["track_id"] for r in rows]

    async def get_track_like_counts(self, track_ids: list[str]) -> dict[str, int]:
        if not track_ids:
            return {}
        rows = await self._get("liked_tracks", {"track_id": f"in.({','.join(track_ids)})", "select": "track_id"})
        counts: dict[str, int] = {}
        for r in rows:
            counts[r["track_id"]] = counts.get(r["track_id"], 0) + 1
        return counts

    async def dislike_track(self, user_id: str, track_id: str) -> None:
        await self._post(
            "disliked_tracks",
            {"user_id": user_id, "track_id": track_id, "created_at": _now_iso()},
            prefer="resolution=ignore-duplicates,return=minimal",
        )
        await self._delete("liked_tracks", {"user_id": f"eq.{user_id}", "track_id": f"eq.{track_id}"})

    async def undislike_track(self, user_id: str, track_id: str) -> None:
        await self._delete("disliked_tracks", {"user_id": f"eq.{user_id}", "track_id": f"eq.{track_id}"})

    async def get_disliked_track_ids(self, user_id: str) -> list[str]:
        rows = await self._get("disliked_tracks", {"user_id": f"eq.{user_id}", "select": "track_id"})
        return [r["track_id"] for r in rows]

    async def get_active_cooldown_track_ids(self, user_id: str, now_iso: str) -> list[str]:
        rows = await self._get(
            "user_feed_history",
            {"user_id": f"eq.{user_id}", "cooldown_until": f"gt.{now_iso}", "select": "track_id"},
        )
        return [r["track_id"] for r in rows]

    async def record_feed_shown(
        self, user_id: str, track_ids: list[str], shown_at: str, cooldown_until: str, session_id: str = ""
    ) -> None:
        if not track_ids:
            return
        payload = [
            {
                "user_id": user_id,
                "track_id": tid,
                "shown_at": shown_at,
                "cooldown_until": cooldown_until,
                "session_id": session_id,
            }
            for tid in track_ids
        ]
        await self._post(
            "user_feed_history",
            payload,
            prefer="resolution=merge-duplicates,return=minimal",
        )

    async def mark_feed_played(self, user_id: str, track_id: str, played_at: str) -> None:
        await self._post(
            "user_feed_history",
            {
                "user_id": user_id,
                "track_id": track_id,
                "shown_at": played_at,
                "played_at": played_at,
                "cooldown_until": played_at,
                "session_id": "play",
            },
            prefer="resolution=merge-duplicates,return=minimal",
        )

    async def clear_feed_cooldowns(self, user_id: str) -> int:
        rows = await self._delete("user_feed_history", {"user_id": f"eq.{user_id}"})
        return len(rows)

    async def create_playlist(self, data: dict[str, Any], initial_track_ids: list[str] | None = None) -> dict[str, Any]:
        pid = data.get("id") or str(uuid.uuid4())
        now = data.get("created_at") or _now_iso()
        await self._post(
            "playlists",
            {
                "id": pid,
                "owner_id": data.get("owner_id"),
                "title": data["title"],
                "description": data.get("description", ""),
                "mood": data.get("mood", "Chill"),
                "is_public": bool(data.get("is_public", True)),
                "is_mood_curated": bool(data.get("is_mood_curated", False)),
                "cover_gradient": data.get("cover_gradient", "from-rose-500 via-fuchsia-600 to-indigo-700"),
                "created_at": now,
                "updated_at": now,
            },
        )
        for idx, tid in enumerate(initial_track_ids or []):
            await self._post(
                "playlist_tracks",
                {"playlist_id": pid, "track_id": tid, "position": idx, "added_by": data.get("owner_id"), "added_at": now},
                prefer="resolution=ignore-duplicates,return=minimal",
            )
        pl = await self.get_playlist(pid)
        assert pl is not None
        return pl

    async def _hydrate_playlist(self, pl: dict[str, Any]) -> dict[str, Any]:
        pt_rows = await self._get(
            "playlist_tracks",
            {"playlist_id": f"eq.{pl['id']}", "select": "track_id,position", "order": "position.asc"},
        )
        track_ids = [r["track_id"] for r in pt_rows]
        tracks: list[dict[str, Any]] = []
        if track_ids:
            raw_tracks = await self._get("tracks", {"id": f"in.({','.join(track_ids)})"})
            by_id = {t["id"]: t for t in raw_tracks}
            tracks = [by_id[tid] for tid in track_ids if tid in by_id]
        owner_name = "AFTERHOURS Curated"
        if pl.get("owner_id"):
            u = await self.get_user_by_id(pl["owner_id"])
            if u:
                owner_name = u["display_name"]
        return {**pl, "tracks": tracks, "track_count": len(tracks), "owner_name": owner_name}

    async def list_playlists(self, owner_id: str | None = None, include_public: bool = True) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"order": "is_mood_curated.desc,updated_at.desc"}
        if owner_id and include_public:
            params["or"] = f"(is_public.eq.true,owner_id.eq.{owner_id})"
        elif owner_id:
            params["owner_id"] = f"eq.{owner_id}"
        else:
            params["is_public"] = "eq.true"
        rows = await self._get("playlists", params)
        return [await self._hydrate_playlist(pl) for pl in rows]

    async def get_playlist(self, playlist_id: str) -> dict[str, Any] | None:
        rows = await self._get("playlists", {"id": f"eq.{playlist_id}", "limit": 1})
        if not rows:
            return None
        return await self._hydrate_playlist(rows[0])

    async def add_track_to_playlist(self, playlist_id: str, track_id: str, added_by: str | None = None) -> None:
        existing = await self._get("playlist_tracks", {"playlist_id": f"eq.{playlist_id}", "select": "position"})
        pos = max((r["position"] for r in existing), default=-1) + 1
        await self._post(
            "playlist_tracks",
            {"playlist_id": playlist_id, "track_id": track_id, "position": pos, "added_by": added_by, "added_at": _now_iso()},
            prefer="resolution=ignore-duplicates,return=minimal",
        )
        await self._patch("playlists", {"id": f"eq.{playlist_id}"}, {"updated_at": _now_iso()})

    async def remove_track_from_playlist(self, playlist_id: str, track_id: str) -> None:
        await self._delete("playlist_tracks", {"playlist_id": f"eq.{playlist_id}", "track_id": f"eq.{track_id}"})

    async def delete_playlist(self, playlist_id: str, owner_id: str) -> bool:
        rows = await self._delete("playlists", {"id": f"eq.{playlist_id}", "owner_id": f"eq.{owner_id}"})
        return len(rows) > 0

    async def add_comment(self, data: dict[str, Any]) -> dict[str, Any]:
        payload = {**data, "id": data.get("id") or str(uuid.uuid4()), "created_at": data.get("created_at") or _now_iso()}
        rows = await self._post("track_comments", payload)
        c = rows[0]
        u = await self.get_user_by_id(c["user_id"])
        return {
            **c,
            "username": u["username"] if u else "listener",
            "display_name": u["display_name"] if u else "Listener",
            "avatar_color": u["avatar_color"] if u else "#ff3b6b",
        }

    async def list_comments(self, track_id: str) -> list[dict[str, Any]]:
        rows = await self._get("track_comments", {"track_id": f"eq.{track_id}", "order": "created_at.desc"})
        users = {u["id"]: u for u in await self.list_users()}
        return [
            {
                **r,
                "username": users.get(r["user_id"], {}).get("username", "listener"),
                "display_name": users.get(r["user_id"], {}).get("display_name", "Listener"),
                "avatar_color": users.get(r["user_id"], {}).get("avatar_color", "#ff3b6b"),
            }
            for r in rows
        ]

    async def like_comment(self, comment_id: str) -> dict[str, Any] | None:
        rows = await self._get("track_comments", {"id": f"eq.{comment_id}", "limit": 1})
        if not rows:
            return None
        new_count = int(rows[0].get("likes_count", 0)) + 1
        updated = await self._patch("track_comments", {"id": f"eq.{comment_id}"}, {"likes_count": new_count})
        if not updated:
            return None
        u = await self.get_user_by_id(updated[0]["user_id"])
        return {
            **updated[0],
            "username": u["username"] if u else "listener",
            "display_name": u["display_name"] if u else "Listener",
            "avatar_color": u["avatar_color"] if u else "#ff3b6b",
        }

    async def get_track_comment_counts(self, track_ids: list[str]) -> dict[str, int]:
        if not track_ids:
            return {}
        rows = await self._get("track_comments", {"track_id": f"in.({','.join(track_ids)})", "select": "track_id"})
        counts: dict[str, int] = {}
        for r in rows:
            counts[r["track_id"]] = counts.get(r["track_id"], 0) + 1
        return counts

    async def add_vibe(self, data: dict[str, Any]) -> dict[str, Any]:
        payload = {**data, "id": data.get("id") or str(uuid.uuid4()), "created_at": data.get("created_at") or _now_iso()}
        rows = await self._post("track_vibes", payload)
        v = rows[0]
        u = await self.get_user_by_id(v["user_id"])
        return {**v, "username": u["username"] if u else "listener", "display_name": u["display_name"] if u else "Listener"}

    async def list_vibes(self, track_id: str) -> list[dict[str, Any]]:
        rows = await self._get("track_vibes", {"track_id": f"eq.{track_id}", "order": "created_at.desc"})
        users = {u["id"]: u for u in await self.list_users()}
        return [
            {
                **r,
                "username": users.get(r["user_id"], {}).get("username", "listener"),
                "display_name": users.get(r["user_id"], {}).get("display_name", "Listener"),
            }
            for r in rows
        ]

    async def get_track_vibe_counts(self, track_ids: list[str]) -> dict[str, int]:
        if not track_ids:
            return {}
        rows = await self._get("track_vibes", {"track_id": f"in.({','.join(track_ids)})", "select": "track_id"})
        counts: dict[str, int] = {}
        for r in rows:
            counts[r["track_id"]] = counts.get(r["track_id"], 0) + 1
        return counts

    async def add_share(self, data: dict[str, Any]) -> dict[str, Any]:
        payload = {
            **data,
            "id": data.get("id") or str(uuid.uuid4()),
            "share_slug": data.get("share_slug") or uuid.uuid4().hex[:10],
            "created_at": data.get("created_at") or _now_iso(),
        }
        rows = await self._post("music_shares", payload)
        hydrated = await self._hydrate_shares(rows)
        return hydrated[0]

    async def _hydrate_shares(self, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        users = {u["id"]: u for u in await self.list_users()}
        out = []
        for r in rows:
            sender = users.get(r["sender_id"], {})
            recip = users.get(r.get("recipient_id") or "", {})
            track = await self.get_track(r["track_id"]) if r.get("track_id") else None
            pl = await self.get_playlist(r["playlist_id"]) if r.get("playlist_id") else None
            out.append(
                {
                    **r,
                    "sender_username": sender.get("username", "listener"),
                    "sender_display_name": sender.get("display_name", "Listener"),
                    "recipient_username": recip.get("username") if recip else None,
                    "track_title": track["title"] if track else None,
                    "track_artist": track["artist"] if track else None,
                    "track_artwork": track["artwork_url"] if track else None,
                    "playlist_title": pl["title"] if pl else None,
                }
            )
        return out

    async def list_shares(self, user_id: str | None = None, limit: int = 40) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"order": "created_at.desc", "limit": limit}
        if user_id:
            params["or"] = f"(sender_id.eq.{user_id},recipient_id.eq.{user_id})"
        rows = await self._get("music_shares", params)
        return await self._hydrate_shares(rows)

    async def get_share_by_slug(self, slug: str) -> dict[str, Any] | None:
        rows = await self._get("music_shares", {"share_slug": f"eq.{slug}", "limit": 1})
        if not rows:
            return None
        return (await self._hydrate_shares(rows))[0]

    async def list_snapshots(self, user_id: str) -> list[dict[str, Any]]:
        return await self._get("taste_snapshots", {"user_id": f"eq.{user_id}", "order": "recorded_at.asc"})

    async def add_snapshot(self, data: dict[str, Any]) -> dict[str, Any]:
        payload = {**data, "id": data.get("id") or str(uuid.uuid4()), "recorded_at": data.get("recorded_at") or _now_iso()}
        rows = await self._post("taste_snapshots", payload)
        return rows[0]

    async def upsert_current_snapshot(self, user_id: str, period_label: str, data: dict[str, Any]) -> dict[str, Any]:
        existing = await self._get(
            "taste_snapshots", {"user_id": f"eq.{user_id}", "period_label": f"eq.{period_label}", "limit": 1}
        )
        now = _now_iso()
        if existing:
            rows = await self._patch(
                "taste_snapshots",
                {"id": f"eq.{existing[0]['id']}"},
                {**data, "recorded_at": now},
            )
            return rows[0]
        return await self.add_snapshot({**data, "user_id": user_id, "period_label": period_label, "recorded_at": now})

    async def follow_user(self, follower_id: str, following_id: str) -> None:
        if follower_id == following_id:
            return
        await self._post(
            "user_follows",
            {"follower_id": follower_id, "following_id": following_id, "created_at": _now_iso()},
            prefer="resolution=ignore-duplicates,return=minimal",
        )

    async def unfollow_user(self, follower_id: str, following_id: str) -> None:
        await self._delete("user_follows", {"follower_id": f"eq.{follower_id}", "following_id": f"eq.{following_id}"})

    async def get_following_ids(self, follower_id: str) -> list[str]:
        rows = await self._get("user_follows", {"follower_id": f"eq.{follower_id}", "select": "following_id"})
        return [r["following_id"] for r in rows]

    async def get_cached_taste_profile(self, user_id: str) -> dict[str, Any] | None:
        rows = await self._get("user_taste_profiles", {"user_id": f"eq.{user_id}", "limit": 1})
        return rows[0] if rows else None

    async def upsert_cached_taste_profile(
        self, user_id: str, signal_fingerprint: str, profile_payload: dict[str, Any], last_analyzed_at: str
    ) -> dict[str, Any]:
        now = _now_iso()
        rows = await self._post(
            "user_taste_profiles",
            {
                "user_id": user_id,
                "signal_fingerprint": signal_fingerprint,
                "profile_payload": profile_payload,
                "last_analyzed_at": last_analyzed_at,
                "updated_at": now,
            },
            prefer="resolution=merge-duplicates,return=representation",
        )
        return rows[0]
