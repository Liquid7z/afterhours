import random
import uuid
import asyncio
from datetime import datetime, timezone
import random
import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from app.api.deps import get_catalog, get_current_user, get_optional_user, get_store
from app.core.config import Settings, get_settings
from app.core.security import create_access_token, hash_password, verify_password
from app.db.store import DatabaseStore
from app.providers.base import deduplicate_canonical_tracks, ensure_track_identity
from app.models.schemas import (
    AuthResponse,
    InteractionCreate,
    LoginRequest,
    PreferencesUpdate,
    PrivacySettingsUpdate,
    SignupRequest,
)
from app.services.feed_engine import generate_deduped_feed
from app.services.indian_states import INDIAN_STATES, STATE_BY_SLUG
from app.services.music_catalog import MusicCatalogService
from app.services.taste_intelligence import (
    build_taste_profile,
    refresh_taste_profile_if_needed,
)
from app.services.tastematch import compute_tastematches

router = APIRouter(prefix="/api")

TOP_INDIAN_SINGERS = [
    {"name": "Arijit Singh", "tag": "Bollywood & Soul", "language": "Hindi", "query": "Arijit Singh"},
    {"name": "Diljit Dosanjh", "tag": "Punjabi Global", "language": "Punjabi", "query": "Diljit Dosanjh"},
    {"name": "Shreya Ghoshal", "tag": "Pan-India Playback", "language": "Hindi", "query": "Shreya Ghoshal"},
    {"name": "A.R. Rahman", "tag": "Maestro & Fusion", "language": "Tamil", "query": "AR Rahman"},
    {"name": "Anirudh Ravichander", "tag": "Tamil & Mass", "language": "Tamil", "query": "Anirudh Ravichander"},
    {"name": "Zubeen Garg", "tag": "Assamese & Bihu", "language": "Assamese", "query": "Zubeen Garg"},
    {"name": "Kishore Kumar", "tag": "Old Is Gold", "language": "Hindi", "query": "Kishore Kumar"},
    {"name": "Anuv Jain", "tag": "Indian Indie", "language": "Hindi", "query": "Anuv Jain"},
]

RISING_INDIAN_ARTISTS = [
    {"name": "Shankuraj Konwar", "tag": "Assamese Indie", "language": "Assamese", "query": "Shankuraj Konwar"},
    {"name": "Sanju Rathod", "tag": "Marathi Viral", "language": "Marathi", "query": "Sanju Rathod"},
    {"name": "Hanumankind", "tag": "Indian Hip-Hop", "language": "English", "query": "Hanumankind"},
    {"name": "Sushin Shyam", "tag": "Malayalam Alt", "language": "Malayalam", "query": "Sushin Shyam"},
    {"name": "Aditya Gadhvi", "tag": "Gujarati Folk", "language": "Gujarati", "query": "Aditya Gadhvi"},
    {"name": "Taba Chake", "tag": "Arunachal Indie", "language": "Hindi", "query": "Taba Chake"},
]


def _safe_user(u: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in u.items() if k != "password_hash"}


def _infer_time_of_day() -> str:
    h = datetime.now().hour
    if 5 <= h < 12:
        return "morning"
    if 12 <= h < 17:
        return "afternoon"
    if 17 <= h < 22:
        return "evening"
    return "late_night"


async def _hydrate_tracks(
    store: DatabaseStore, tracks: list[dict[str, Any]], user_id: str | None = None
) -> list[dict[str, Any]]:
    if not tracks:
        return []
    tids = [t["id"] for t in tracks]
    like_counts = await store.get_track_like_counts(tids)
    liked_set = set(await store.get_liked_track_ids(user_id)) if user_id else set()
    disliked_set = set(await store.get_disliked_track_ids(user_id)) if user_id else set()
    return [
        {
            **ensure_track_identity(t),
            "liked_by_me": t["id"] in liked_set,
            "disliked_by_me": t["id"] in disliked_set,
            "likes_count": like_counts.get(t["id"], 0),
        }
        for t in tracks
    ]


@router.get("/health")
async def health(
    request: Request,
    store: DatabaseStore = Depends(get_store),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    tracks = await store.list_tracks(limit=500)
    full_count = len([t for t in tracks if not t.get("is_preview")])
    sources = [
        "Audius Open Audio (Full Songs)",
        "Internet Archive Open Music (Full Songs)",
        "Apple iTunes India Top Songs RSS",
        "Radio Browser (Live HTTPS Streams)",
        "LRCLIB + Lyrics.ovh (Lyrics)",
        "MusicBrainz + TheAudioDB (Metadata)",
        "Lineup Atlas (Live Events)",
    ]
    if settings.youtube_api_key:
        sources.append("YouTube Data API v3 (Official India Chart & Embed)")
    if settings.jamendo_client_id:
        sources.append("Jamendo Creative Commons (Full Songs)")
    if settings.lastfm_api_key:
        sources.append("Last.fm (Similar Artists & Tags)")
    if settings.musixmatch_api_key:
        sources.append("Musixmatch (Licensed Synced Lyrics)")
    if settings.ticketmaster_api_key:
        sources.append("Ticketmaster Discovery (Events)")
    return {
        "status": "ok",
        "brand": "AFTERHOURS",
        "primary_market": "India",
        "storage_backend": store.backend_name,
        "storage_warning": getattr(request.app.state, "storage_warning", None),
        "music_sources": sources,
        "youtube_live_enabled": bool(settings.youtube_api_key),
        "cached_tracks": len(tracks),
        "full_song_tracks": full_count,
        "last_catalog_sync_at": getattr(request.app.state, "last_catalog_sync_at", None),
    }


@router.get("/providers/status")
async def providers_status(
    catalog: MusicCatalogService = Depends(get_catalog),
) -> dict[str, Any]:
    return catalog.get_provider_status()


@router.get("/music/artist-info")
async def get_artist_info(
    artist: str = Query(min_length=1, max_length=120),
    catalog: MusicCatalogService = Depends(get_catalog),
) -> dict[str, Any]:
    return await catalog.fetch_artist_enrichment(artist)


@router.get("/radio/stations")
async def get_live_radio_stations(
    tag: str = Query(default="bollywood", max_length=40),
    country_code: str = Query(default="IN", max_length=4),
    limit: int = Query(default=12, ge=1, le=30),
    catalog: MusicCatalogService = Depends(get_catalog),
) -> dict[str, Any]:
    stations = await catalog.fetch_live_radio_stations(tag=tag, country_code=country_code, limit=limit)
    return {"tag": tag, "country_code": country_code, "stations": stations, "source": "Radio Browser"}


@router.get("/events/music")
async def get_music_events(
    country: str = Query(default="IN", max_length=4),
    limit: int = Query(default=10, ge=1, le=25),
    catalog: MusicCatalogService = Depends(get_catalog),
) -> dict[str, Any]:
    events = await catalog.fetch_upcoming_events(country=country, limit=limit)
    return {"country": country, "events": events}


# ---------------- AUTH & INTERESTS ----------------


@router.post("/auth/signup", response_model=AuthResponse)
async def signup(
    body: SignupRequest,
    store: DatabaseStore = Depends(get_store),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    if await store.get_user_by_login(body.email):
        raise HTTPException(status_code=400, detail="Email is already registered")
    if await store.get_user_by_login(body.username):
        raise HTTPException(status_code=400, detail="Username is already taken")

    palette = ["#ff6b35", "#ff3b6b", "#8b5cf6", "#06b6d4", "#f59e0b"]
    user = await store.create_user(
        {
            "id": str(uuid.uuid4()),
            "email": body.email.strip().lower(),
            "username": body.username.strip().lower(),
            "display_name": body.display_name.strip(),
            "password_hash": hash_password(body.password),
            "avatar_color": random.choice(palette),
            "home_region": "Pan-India",
            "onboarding_completed": False,
            "is_demo": False,
        }
    )
    privacy = await store.get_privacy(user["id"])
    token = create_access_token({"sub": user["id"], "username": user["username"]}, settings.afterhours_jwt_secret)
    return {"access_token": token, "token_type": "bearer", "user": _safe_user(user), "privacy": privacy}


@router.post("/auth/login", response_model=AuthResponse)
async def login(
    body: LoginRequest,
    store: DatabaseStore = Depends(get_store),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    user = await store.get_user_by_login(body.email_or_username)
    if not user or not user.get("password_hash") or not verify_password(body.password, user["password_hash"]):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    privacy = await store.get_privacy(user["id"])
    token = create_access_token({"sub": user["id"], "username": user["username"]}, settings.afterhours_jwt_secret)
    return {"access_token": token, "token_type": "bearer", "user": _safe_user(user), "privacy": privacy}


@router.post("/auth/demo", response_model=AuthResponse)
async def demo_login(
    store: DatabaseStore = Depends(get_store),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    user = await store.get_user_by_login("aarav_indie") or await store.get_user_by_login("maya_lin")
    if not user:
        users = await store.list_users()
        if not users:
            raise HTTPException(status_code=404, detail="No demo user seeded")
        user = users[0]
    privacy = await store.get_privacy(user["id"])
    token = create_access_token({"sub": user["id"], "username": user["username"]}, settings.afterhours_jwt_secret)
    return {"access_token": token, "token_type": "bearer", "user": _safe_user(user), "privacy": privacy}


@router.get("/auth/me")
async def get_me(
    user: dict[str, Any] = Depends(get_current_user),
    store: DatabaseStore = Depends(get_store),
) -> dict[str, Any]:
    return {"user": _safe_user(user), "privacy": await store.get_privacy(user["id"])}


@router.put("/me/preferences")
async def update_preferences(
    body: PreferencesUpdate,
    user: dict[str, Any] = Depends(get_current_user),
    store: DatabaseStore = Depends(get_store),
) -> dict[str, Any]:
    updated = await store.update_user_preferences(user["id"], body.model_dump(exclude_none=True))
    if not updated:
        raise HTTPException(status_code=404, detail="User not found")
    return {"user": _safe_user(updated)}


@router.get("/me/privacy")
async def get_privacy(
    user: dict[str, Any] = Depends(get_current_user),
    store: DatabaseStore = Depends(get_store),
) -> dict[str, Any]:
    return await store.get_privacy(user["id"])


@router.put("/me/privacy")
async def update_privacy(
    body: PrivacySettingsUpdate,
    user: dict[str, Any] = Depends(get_current_user),
    store: DatabaseStore = Depends(get_store),
) -> dict[str, Any]:
    return await store.update_privacy(user["id"], body.model_dump(exclude_none=True))


@router.delete("/me/history")
async def clear_history(
    user: dict[str, Any] = Depends(get_current_user),
    store: DatabaseStore = Depends(get_store),
) -> dict[str, Any]:
    return {"cleared": await store.clear_listening_history(user["id"])}


# ---------------- SCROLL DISCOVERY FEED ----------------


@router.get("/music/feed")
async def get_scroll_feed(
    mode: str = Query(default="for_you", pattern="^(for_you|trending|full_songs)$"),
    limit: int = Query(default=12, ge=1, le=40),
    exclude_ids: str = "",
    cooldown_hours: float | None = Query(default=None, ge=0.05, le=168.0),
    session_id: str = "",
    user: dict[str, Any] | None = Depends(get_optional_user),
    store: DatabaseStore = Depends(get_store),
    catalog: MusicCatalogService = Depends(get_catalog),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    excl = [x.strip() for x in exclude_ids.split(",") if x.strip()]
    eff_cooldown = cooldown_hours if cooldown_hours is not None else settings.afterhours_feed_cooldown_hours
    res = await generate_deduped_feed(
        store,
        catalog,
        mode=mode,
        limit=limit,
        exclude_ids=excl,
        user=user,
        cooldown_hours=eff_cooldown,
        session_id=session_id,
    )
    hydrated = await _hydrate_tracks(store, res["tracks"], user["id"] if user else None)
    return {
        "tracks": hydrated,
        "exhausted": res["exhausted"],
        "cooldown_count": res["cooldown_count"],
        "total_catalog": res["total_catalog"],
        "cooldown_hours": res["cooldown_hours"],
    }


@router.post("/music/feed/reset-cooldown")
async def reset_feed_cooldown(
    user: dict[str, Any] = Depends(get_current_user),
    store: DatabaseStore = Depends(get_store),
) -> dict[str, Any]:
    cleared = await store.clear_feed_cooldowns(user["id"])
    return {"cleared": cleared}


# ---------------- INDIA MUSIC HUB (12 DEDICATED CATEGORIES) ----------------


@router.get("/music/discover")
async def get_simple_discover(
    request: Request,
    section: str = Query(default="all", pattern="^(all|bollywood_top|trending|classics|indie|punjabi|regional)$"),
    refresh: bool = False,
    user: dict[str, Any] | None = Depends(get_optional_user),
    store: DatabaseStore = Depends(get_store),
    catalog: MusicCatalogService = Depends(get_catalog),
) -> dict[str, Any]:
    if refresh:
        fresh = await catalog.refresh_all_songs()
        if fresh:
            await store.upsert_tracks(fresh)
            request.app.state.last_catalog_sync_at = datetime.now(timezone.utc).isoformat()

    uid = user["id"] if user else None
    bollywood = deduplicate_canonical_tracks(await store.list_tracks(genre="Bollywood", limit=36))
    if len(bollywood) < 8:
        fetched_bw = await catalog.fetch_bollywood_top_played(limit=20)
        if fetched_bw:
            await store.upsert_tracks(fetched_bw)
            bollywood = deduplicate_canonical_tracks(await store.list_tracks(genre="Bollywood", limit=36))

    trending = deduplicate_canonical_tracks(await store.list_tracks(is_classic=False, limit=45))
    trending.sort(key=lambda t: (t.get("chart_rank") is None, t.get("chart_rank") or 999, -t.get("trending_score", 0)))

    classics = deduplicate_canonical_tracks(await store.list_tracks(is_classic=True, limit=30))
    indie = deduplicate_canonical_tracks(await store.list_tracks(genre="Indian Indie", limit=28))
    punjabi = deduplicate_canonical_tracks(await store.list_tracks(language="Punjabi", limit=28))
    regional = deduplicate_canonical_tracks(await store.list_tracks(category_tag="regional_india", limit=32))

    section_map = {
        "bollywood_top": bollywood,
        "trending": trending,
        "classics": classics,
        "indie": indie,
        "punjabi": punjabi,
        "regional": regional,
    }
    if section != "all":
        return {
            "section": section,
            "tracks": await _hydrate_tracks(store, section_map[section], uid),
            "last_catalog_sync_at": getattr(request.app.state, "last_catalog_sync_at", None),
        }

    return {
        "bollywood_top": await _hydrate_tracks(store, bollywood[:16], uid),
        "trending": await _hydrate_tracks(store, trending[:16], uid),
        "classics": await _hydrate_tracks(store, classics[:12], uid),
        "indie": await _hydrate_tracks(store, indie[:12], uid),
        "punjabi": await _hydrate_tracks(store, punjabi[:12], uid),
        "regional": await _hydrate_tracks(store, regional[:12], uid),
        "last_catalog_sync_at": getattr(request.app.state, "last_catalog_sync_at", None),
    }


@router.post("/music/refresh-catalog")
async def trigger_catalog_refresh(
    request: Request,
    store: DatabaseStore = Depends(get_store),
    catalog: MusicCatalogService = Depends(get_catalog),
) -> dict[str, Any]:
    fresh = await catalog.refresh_all_songs()
    if fresh:
        await store.upsert_tracks(fresh)
    now_iso = datetime.now(timezone.utc).isoformat()
    request.app.state.last_catalog_sync_at = now_iso
    return {"updated_count": len(fresh), "last_catalog_sync_at": now_iso}


@router.get("/music/hub")
async def get_india_hub(
    category: str = Query(default="trending"),
    singer: str | None = None,
    user: dict[str, Any] | None = Depends(get_optional_user),
    store: DatabaseStore = Depends(get_store),
    catalog: MusicCatalogService = Depends(get_catalog),
) -> dict[str, Any]:
    cat = category.lower()
    tracks: list[dict[str, Any]] = []
    meta: dict[str, Any] = {"category": cat, "singers": TOP_INDIAN_SINGERS, "rising_artists": RISING_INDIAN_ARTISTS}

    if singer:
        fresh_aud = await catalog.fetch_audius_search(singer, limit=8, force_indian=True)
        fresh_it = await catalog.fetch_itunes_search(singer, country="in", limit=10, is_indian_hint=True)
        combined = [*fresh_aud, *fresh_it]
        if combined:
            await store.upsert_tracks(combined)
        tracks = combined or await store.list_tracks(search=singer, limit=20)
        return {**meta, "tracks": await _hydrate_tracks(store, tracks, user["id"] if user else None)}

    if cat == "trending":
        tracks = await store.list_tracks(is_indian=True, limit=35)
    elif cat == "youtube":
        yt_tracks, status_flag = await catalog.fetch_youtube_india_trending(limit=15)
        if yt_tracks:
            await store.upsert_tracks(yt_tracks)
            tracks = yt_tracks
            meta["source_label"] = "YouTube Data API v3 — India Music Most Popular (Live)"
            meta["disclaimer"] = "Live official YouTube India Music chart with full embedded official playback + iTunes highlights."
        else:
            tracks = await store.list_tracks(is_indian=True, limit=24)
            meta["source_label"] = "Official Apple India Top Songs + Open Audio (Add YOUTUBE_API_KEY for live YouTube chart)"
            meta["disclaimer"] = "YOUTUBE_API_KEY is not configured, so live YouTube India rankings are not invented. Showing verified India Top Charts & full open-audio streams."
    elif cat == "bollywood":
        tracks = await store.list_tracks(genre="Bollywood", is_indian=True, limit=30)
        if len(tracks) < 10:
            fresh = [
                *(await catalog.fetch_audius_search("bollywood", limit=8, force_indian=True)),
                *(await catalog.fetch_itunes_search("Arijit Singh Bollywood", country="in", limit=10, language_hint="Hindi", is_indian_hint=True)),
            ]
            if fresh:
                await store.upsert_tracks(fresh)
                tracks = await store.list_tracks(genre="Bollywood", is_indian=True, limit=30)
    elif cat == "punjabi":
        tracks = await store.list_tracks(language="Punjabi", is_indian=True, limit=30)
        if len(tracks) < 10:
            fresh = [
                *(await catalog.fetch_audius_search("punjabi", limit=8, force_indian=True)),
                *(await catalog.fetch_itunes_search("Diljit Dosanjh", country="in", limit=10, language_hint="Punjabi", is_indian_hint=True)),
            ]
            if fresh:
                await store.upsert_tracks(fresh)
                tracks = await store.list_tracks(language="Punjabi", is_indian=True, limit=30)
    elif cat == "indie":
        tracks = await store.list_tracks(genre="Indian Indie", is_indian=True, limit=30)
        if len(tracks) < 10:
            fresh = [
                *(await catalog.fetch_audius_search("indian indie", limit=10, force_indian=True)),
                *(await catalog.fetch_itunes_search("Prateek Kuhad", country="in", limit=8, language_hint="Hindi", is_indian_hint=True)),
            ]
            if fresh:
                await store.upsert_tracks(fresh)
                tracks = await store.list_tracks(genre="Indian Indie", is_indian=True, limit=30)
    elif cat == "old_is_gold":
        all_cl = await store.list_tracks(is_indian=True, is_classic=True, limit=50)
        tracks = [t for t in all_cl if int(t.get("release_year", 2000)) < 1990]
        if len(tracks) < 8:
            fresh = [
                *(await catalog.fetch_archive_tracks("hindustani OR sitar OR ghazal OR kishore", is_classic=True, limit=6)),
                *(await catalog.fetch_itunes_search("Lata Mangeshkar Kishore Kumar", country="in", limit=8, language_hint="Hindi", is_indian_hint=True)),
            ]
            if fresh:
                await store.upsert_tracks(fresh)
                tracks = [t for t in await store.list_tracks(is_indian=True, is_classic=True, limit=50) if int(t.get("release_year", 2000)) < 1990] or fresh
    elif cat == "classics_90s_2000s":
        all_cl = await store.list_tracks(is_indian=True, is_classic=True, limit=50)
        tracks = [t for t in all_cl if 1990 <= int(t.get("release_year", 1995)) < 2010]
        if len(tracks) < 8:
            fresh = [
                *(await catalog.fetch_itunes_search("Kumar Sanu Alka Yagnik", country="in", limit=8, language_hint="Hindi", is_indian_hint=True)),
                *(await catalog.fetch_itunes_search("KK Mohit Chauhan", country="in", limit=8, language_hint="Hindi", is_indian_hint=True)),
            ]
            if fresh:
                await store.upsert_tracks(fresh)
                tracks = [t for t in await store.list_tracks(is_indian=True, is_classic=True, limit=50) if 1990 <= int(t.get("release_year", 1995)) < 2010] or fresh
    elif cat == "new_releases":
        tracks = await store.list_tracks(category_tag="new_release", is_indian=True, limit=30)
    elif cat == "rising_artists":
        tracks = await store.list_tracks(category_tag="emerging_indie", is_indian=True, limit=30)
    elif cat == "top_singers":
        tracks = await store.list_tracks(is_indian=True, limit=24)
    elif cat == "regional":
        tracks = await store.list_tracks(category_tag="regional_india", is_indian=True, limit=35)
    else:
        tracks = await store.list_tracks(is_indian=True, limit=30)

    # Sort full-song streams cleanly alongside top ranked Indian tracks
    tracks.sort(key=lambda t: (not t.get("is_preview", False), t.get("trending_score", 0)), reverse=True)
    return {**meta, "tracks": await _hydrate_tracks(store, tracks[:30], user["id"] if user else None)}


# ---------------- INSTAGRAM REELS TRENDS (HONEST PROVENANCE) ----------------


@router.get("/music/reels")
async def get_reels_trends(
    tier: str = Query(default="trending", pattern="^(trending|rising|recently_viral)$"),
    refresh: bool = False,
    user: dict[str, Any] | None = Depends(get_optional_user),
    store: DatabaseStore = Depends(get_store),
    catalog: MusicCatalogService = Depends(get_catalog),
) -> dict[str, Any]:
    if refresh:
        live_in = await catalog.fetch_india_live_top_chart(limit=35)
        if live_in:
            await store.upsert_tracks(live_in)

    tag_map = {
        "trending": "reels_trending",
        "rising": "reels_rising",
        "recently_viral": "reels_viral",
    }
    tracks = await store.list_tracks(category_tag=tag_map[tier], is_indian=True, limit=25)
    if len(tracks) < 6:
        if tier == "rising":
            fresh = await catalog.fetch_itunes_search("Sanju Rathod Anuv Jain Hanumankind", country="in", limit=10, is_indian_hint=True, category_tags=["reels_rising"])
        elif tier == "recently_viral":
            fresh = await catalog.fetch_itunes_search("Illuminati Katchi Sera Gulabi Sadi", country="in", limit=10, is_indian_hint=True, category_tags=["reels_viral"])
        else:
            fresh = await catalog.fetch_india_live_top_chart(limit=15)
        if fresh:
            await store.upsert_tracks(fresh)
            tracks = await store.list_tracks(category_tag=tag_map[tier], is_indian=True, limit=25)
        if not tracks:
            tracks = await store.list_tracks(is_indian=True, limit=15)

    hydrated = await _hydrate_tracks(store, tracks, user["id"] if user else None)
    for t in hydrated:
        t["popularity_score"] = round(min(99, max(65, t.get("trending_score", 75))), 1)

    return {
        "tier": tier,
        "source_label": "Apple India Top Songs RSS & Verified Indian Viral Crossover (iTunes India + Audius)",
        "disclaimer": "Instagram does not offer an open unauthenticated Reels music API, and AFTERHOURS never scrapes Instagram or invents rankings. Popularity reflects verified India Top Songs chart momentum and curated viral-crossover catalog data.",
        "tracks": hydrated,
    }


# ---------------- ALL 28 INDIAN STATES MUSIC ----------------


@router.get("/music/states")
async def list_indian_states() -> dict[str, Any]:
    return {"count": len(INDIAN_STATES), "states": INDIAN_STATES}


@router.get("/music/states/{slug}")
async def get_state_music(
    slug: str,
    refresh: bool = False,
    user: dict[str, Any] | None = Depends(get_optional_user),
    store: DatabaseStore = Depends(get_store),
    catalog: MusicCatalogService = Depends(get_catalog),
) -> dict[str, Any]:
    state = STATE_BY_SLUG.get(slug.lower())
    if not state:
        raise HTTPException(status_code=404, detail="Indian state not found")

    all_tracks = await store.list_tracks(is_indian=True, limit=300)
    state_tracks = [
        t
        for t in all_tracks
        if t.get("state", "").lower() == state["name"].lower()
        or t.get("language") in state["languages"]
    ]

    if refresh or len(state_tracks) < 5:
        aud = await catalog.fetch_audius_search(
            state["query"], limit=6, force_indian=True, state_hint=state["name"], category_tags=["regional_india", "full_song"]
        )
        it = await catalog.fetch_itunes_search(
            state["query"],
            country="in",
            limit=8,
            language_hint=state["languages"][0],
            state_hint=state["name"],
            is_indian_hint=True,
            category_tags=["regional_india"],
        )
        fetched = [*aud, *it]
        if fetched:
            await store.upsert_tracks(fetched)
            all_tracks = await store.list_tracks(is_indian=True, limit=300)
            state_tracks = [
                t
                for t in all_tracks
                if t.get("state", "").lower() == state["name"].lower()
                or t.get("language") in state["languages"]
            ]

    state_tracks.sort(key=lambda t: (t.get("state", "") == state["name"], not t.get("is_preview", False), t.get("trending_score", 0)), reverse=True)
    return {
        "state": state,
        "tracks": await _hydrate_tracks(store, state_tracks[:24], user["id"] if user else None),
    }


# ---------------- SEARCH, LIKE, SAVE ----------------


@router.get("/music/search")
async def search_music(
    q: str = Query(min_length=1, max_length=100),
    user: dict[str, Any] | None = Depends(get_optional_user),
    store: DatabaseStore = Depends(get_store),
    catalog: MusicCatalogService = Depends(get_catalog),
) -> dict[str, Any]:
    live_tracks = await catalog.search_all_sources(q)
    if live_tracks:
        await store.upsert_tracks(live_tracks)
    local_matches = await store.list_tracks(search=q, limit=30)
    by_id = {t["id"]: t for t in local_matches}
    for t in live_tracks:
        by_id.setdefault(t["id"], t)
    combined = deduplicate_canonical_tracks(list(by_id.values()))
    combined.sort(
        key=lambda x: (not x.get("is_preview", False), bool(x.get("is_indian", True)), x.get("trending_score", 0)),
        reverse=True,
    )
    return {"tracks": await _hydrate_tracks(store, combined[:30], user["id"] if user else None)}


@router.post("/interactions")
async def record_interaction(
    body: InteractionCreate,
    user: dict[str, Any] = Depends(get_current_user),
    store: DatabaseStore = Depends(get_store),
) -> dict[str, Any]:
    privacy = await store.get_privacy(user["id"])
    if not privacy.get("save_listening_history", True) or privacy.get("private_session", False):
        return {
            "recorded": False,
            "reason": "private_session" if privacy.get("private_session") else "history_paused",
        }
    track = await store.get_track(body.track_id)
    if not track:
        raise HTTPException(status_code=404, detail="Track not found")
    ev = await store.add_interaction(
        {
            "user_id": user["id"],
            "track_id": body.track_id,
            "event_type": body.event_type,
            "listen_seconds": body.listen_seconds,
            "completion_ratio": body.completion_ratio,
            "time_of_day": body.time_of_day or _infer_time_of_day(),
            "context_mode": body.context_mode,
        }
    )
    if body.event_type in ("play_start", "play_complete"):
        await store.mark_feed_played(user["id"], body.track_id, datetime.now(timezone.utc).isoformat())
    return {"recorded": True, "interaction": ev}


@router.post("/tracks/{track_id}/dislike")
async def dislike_track(
    track_id: str,
    user: dict[str, Any] = Depends(get_current_user),
    store: DatabaseStore = Depends(get_store),
) -> dict[str, Any]:
    if not await store.get_track(track_id):
        raise HTTPException(status_code=404, detail="Track not found")
    await store.dislike_track(user["id"], track_id)
    privacy = await store.get_privacy(user["id"])
    if privacy.get("save_listening_history", True) and not privacy.get("private_session", False):
        await store.add_interaction(
            {
                "user_id": user["id"],
                "track_id": track_id,
                "event_type": "dislike",
                "listen_seconds": 0,
                "completion_ratio": 0.0,
                "time_of_day": _infer_time_of_day(),
                "context_mode": "scroll",
            }
        )
    return {"disliked": True}


@router.delete("/tracks/{track_id}/dislike")
async def undislike_track(
    track_id: str,
    user: dict[str, Any] = Depends(get_current_user),
    store: DatabaseStore = Depends(get_store),
) -> dict[str, Any]:
    await store.undislike_track(user["id"], track_id)
    return {"disliked": False}


@router.get("/tracks/{track_id}/lyrics")
async def get_track_lyrics(
    track_id: str,
    store: DatabaseStore = Depends(get_store),
    catalog: MusicCatalogService = Depends(get_catalog),
) -> dict[str, Any]:
    track = await store.get_track(track_id)
    if not track:
        raise HTTPException(status_code=404, detail="Track not found")
    if track.get("synced_lyrics") and len(track["synced_lyrics"]) >= 3:
        return {
            "track_id": track_id,
            "lyrics_licensed": bool(track.get("lyrics_licensed", False)),
            "lyrics_source": "musixmatch" if track.get("lyrics_licensed") else "cached",
            "attribution": "Licensed Time-Synced Lyrics" if track.get("lyrics_licensed") else "Cached Lyrics",
            "synced_lyrics": track["synced_lyrics"],
            "lyrics_moments": track.get("lyrics_moments", []),
        }
    bundle = await catalog.fetch_lyrics_bundle(track["title"], track["artist"])
    if bundle and bundle.get("synced_lyrics"):
        # Persist licensed or cached LRC moments cleanly without changing existing columns
        await store.upsert_tracks(
            [
                {
                    **track,
                    "lyrics_licensed": bool(bundle.get("lyrics_licensed", False)),
                    "synced_lyrics": bundle["synced_lyrics"],
                }
            ]
        )
        return {
            "track_id": track_id,
            "lyrics_licensed": bool(bundle.get("lyrics_licensed", False)),
            "lyrics_source": bundle.get("lyrics_source", "lrclib"),
            "attribution": bundle.get("attribution", ""),
            "synced_lyrics": bundle["synced_lyrics"],
            "plain_lyrics": bundle.get("plain_lyrics", ""),
            "lyrics_moments": track.get("lyrics_moments", []),
        }
    return {
        "track_id": track_id,
        "lyrics_licensed": False,
        "lyrics_source": "none",
        "attribution": "Track Story & Listening Cues",
        "synced_lyrics": [],
        "lyrics_moments": track.get("lyrics_moments", []),
    }


@router.post("/tracks/{track_id}/like")
async def like_track(
    track_id: str,
    user: dict[str, Any] = Depends(get_current_user),
    store: DatabaseStore = Depends(get_store),
) -> dict[str, Any]:
    if not await store.get_track(track_id):
        raise HTTPException(status_code=404, detail="Track not found")
    await store.like_track(user["id"], track_id)
    privacy = await store.get_privacy(user["id"])
    if privacy.get("save_listening_history", True) and not privacy.get("private_session", False):
        await store.add_interaction(
            {
                "user_id": user["id"],
                "track_id": track_id,
                "event_type": "like",
                "listen_seconds": 0,
                "completion_ratio": 1.0,
                "time_of_day": _infer_time_of_day(),
                "context_mode": "scroll",
            }
        )
    counts = await store.get_track_like_counts([track_id])
    return {"liked": True, "likes_count": counts.get(track_id, 1)}


@router.delete("/tracks/{track_id}/like")
async def unlike_track(
    track_id: str,
    user: dict[str, Any] = Depends(get_current_user),
    store: DatabaseStore = Depends(get_store),
) -> dict[str, Any]:
    await store.unlike_track(user["id"], track_id)
    counts = await store.get_track_like_counts([track_id])
    return {"liked": False, "likes_count": counts.get(track_id, 0)}


@router.get("/me/saved")
async def get_saved_tracks(
    user: dict[str, Any] = Depends(get_current_user),
    store: DatabaseStore = Depends(get_store),
) -> dict[str, Any]:
    playlists = await store.list_playlists(owner_id=user["id"], include_public=False)
    saved_pl = next((p for p in playlists if p["title"] == "Saved Songs"), None)
    tracks = saved_pl["tracks"] if saved_pl else []
    return {"tracks": await _hydrate_tracks(store, tracks, user["id"])}


@router.post("/tracks/{track_id}/save")
async def save_track(
    track_id: str,
    user: dict[str, Any] = Depends(get_current_user),
    store: DatabaseStore = Depends(get_store),
) -> dict[str, Any]:
    if not await store.get_track(track_id):
        raise HTTPException(status_code=404, detail="Track not found")
    playlists = await store.list_playlists(owner_id=user["id"], include_public=False)
    saved_pl = next((p for p in playlists if p["title"] == "Saved Songs"), None)
    if not saved_pl:
        saved_pl = await store.create_playlist(
            {
                "owner_id": user["id"],
                "title": "Saved Songs",
                "description": "Your saved tracks on AFTERHOURS",
                "mood": "Chill",
                "is_public": False,
                "is_mood_curated": False,
            },
            initial_track_ids=[track_id],
        )
    else:
        await store.add_track_to_playlist(saved_pl["id"], track_id, added_by=user["id"])

    privacy = await store.get_privacy(user["id"])
    if privacy.get("save_listening_history", True) and not privacy.get("private_session", False):
        await store.add_interaction(
            {
                "user_id": user["id"],
                "track_id": track_id,
                "event_type": "save_playlist",
                "time_of_day": _infer_time_of_day(),
                "context_mode": "scroll",
            }
        )
    return {"saved": True}


# ---------------- MY MUSIC DNA & SIMILAR LISTENERS ----------------


@router.get("/taste/profile")
async def get_my_taste_profile(
    user: dict[str, Any] = Depends(get_current_user),
    store: DatabaseStore = Depends(get_store),
) -> dict[str, Any]:
    res = await refresh_taste_profile_if_needed(store, user["id"], force=False)
    return res["profile"]


@router.post("/taste/refresh")
async def refresh_my_taste_profile(
    force: bool = False,
    include_feed: bool = True,
    feed_mode: str = Query(default="for_you", pattern="^(for_you|trending|full_songs)$"),
    exclude_ids: str = "",
    user: dict[str, Any] = Depends(get_current_user),
    store: DatabaseStore = Depends(get_store),
    catalog: MusicCatalogService = Depends(get_catalog),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    res = await refresh_taste_profile_if_needed(store, user["id"], force=force)
    feed_res: dict[str, Any] | None = None
    if include_feed:
        excl = [x.strip() for x in exclude_ids.split(",") if x.strip()]
        raw_feed = await generate_deduped_feed(
            store,
            catalog,
            mode=feed_mode,
            limit=12,
            exclude_ids=excl,
            user=user,
            cooldown_hours=settings.afterhours_feed_cooldown_hours,
        )
        hydrated = await _hydrate_tracks(store, raw_feed["tracks"], user["id"])
        feed_res = {**raw_feed, "tracks": hydrated}
    return {
        "refreshed": res["refreshed"],
        "status": res["status"],
        "last_analyzed_at": res["last_analyzed_at"],
        "signal_fingerprint": res["signal_fingerprint"],
        "profile": res["profile"],
        "feed_tracks": feed_res["tracks"] if feed_res else None,
        "feed_exhausted": feed_res["exhausted"] if feed_res else False,
    }


@router.get("/taste/matches")
async def get_taste_matches(
    user: dict[str, Any] = Depends(get_current_user),
    store: DatabaseStore = Depends(get_store),
) -> dict[str, Any]:
    return {"matches": await compute_tastematches(store, user["id"])}


@router.post("/users/{target_user_id}/follow")
async def follow_user(
    target_user_id: str,
    user: dict[str, Any] = Depends(get_current_user),
    store: DatabaseStore = Depends(get_store),
) -> dict[str, Any]:
    await store.follow_user(user["id"], target_user_id)
    return {"following": True}


@router.delete("/users/{target_user_id}/follow")
async def unfollow_user(
    target_user_id: str,
    user: dict[str, Any] = Depends(get_current_user),
    store: DatabaseStore = Depends(get_store),
) -> dict[str, Any]:
    await store.unfollow_user(user["id"], target_user_id)
    return {"following": False}
