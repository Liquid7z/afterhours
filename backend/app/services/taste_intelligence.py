from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
from typing import Any

from app.db.store import DatabaseStore

GENRE_COLORS = [
    "#ff6b35", "#ff3b6b", "#8b5cf6", "#06b6d4", "#10b981", "#f59e0b", "#ec4899", "#3b82f6"
]

MOOD_COLORS = {
    "Chill": "#06b6d4",
    "Euphoric": "#ff3b6b",
    "Melancholy": "#6366f1",
    "Focus": "#10b981",
    "Fiery": "#f97316",
    "Romantic": "#ec4899",
    "Nostalgic": "#f59e0b",
}

EVENT_WEIGHTS = {
    "play_start": 1.0,
    "play_complete": 3.5,
    "like": 5.0,
    "save_playlist": 4.2,
    "share": 4.0,
    "vibe_post": 3.0,
    "comment": 2.5,
    "random_keep": 3.5,
    "skip": -1.2,
    "unlike": -3.0,
    "dislike": -6.0,
}


def _to_distribution(
    scores: dict[str, float],
    counts: dict[str, int] | None = None,
    palette: list[str] | dict[str, str] | None = None,
    limit: int = 8,
) -> list[dict[str, Any]]:
    positive = {k: max(0.05, v) for k, v in scores.items() if v > 0}
    if not positive:
        return []
    total = sum(positive.values())
    ranked = sorted(positive.items(), key=lambda x: x[1], reverse=True)[:limit]
    out: list[dict[str, Any]] = []
    for idx, (name, sc) in enumerate(ranked):
        if isinstance(palette, dict):
            color = palette.get(name, GENRE_COLORS[idx % len(GENRE_COLORS)])
        elif isinstance(palette, list):
            color = palette[idx % len(palette)]
        else:
            color = GENRE_COLORS[idx % len(GENRE_COLORS)]
        out.append(
            {
                "name": name,
                "percentage": round((sc / total) * 100.0, 1),
                "score": round(sc, 2),
                "count": int((counts or {}).get(name, 0)),
                "color": color,
            }
        )
    return out


def _derive_archetype(
    genres: list[dict[str, Any]],
    moods: list[dict[str, Any]],
    decades: list[dict[str, Any]],
    languages: list[dict[str, Any]],
    regions: list[dict[str, Any]],
    indian_pct: float,
    exploration_score: float,
) -> tuple[str, str, str]:
    top_genre = genres[0]["name"] if genres else "Bollywood"
    top_mood = moods[0]["name"] if moods else "Romantic"
    top_decade = decades[0]["name"] if decades else "2020s"
    top_region = regions[0]["name"] if regions else "Pan-India"
    indian_langs = [l for l in languages if l["name"] != "English" and l["percentage"] >= 10.0]

    if top_decade in ("1960s", "1970s", "1980s", "1990s", "2000s") and indian_pct >= 55:
        return (
            "Evergreen Desi Nostalgist",
            f"Anchored in {top_decade} {top_genre} melodies and timeless {top_mood.lower()} memories.",
            "Golden Era Soul",
        )
    if len(indian_langs) >= 2:
        return (
            "Pan-India Polyglot",
            f"Weaving across {', '.join(l['name'] for l in indian_langs[:3])} with {top_mood.lower()} {top_genre} picks.",
            "Regional Explorer",
        )
    if "Indie" in top_genre or "Hip-Hop" in top_genre:
        return (
            "New-Wave Indian Indie Head",
            f"Championing emerging {top_genre} voices across {top_region} alongside global cuts.",
            "Indie Scout",
        )
    if top_mood in ("Euphoric", "Fiery") and indian_pct >= 50:
        return (
            "Desi Rhythm Catalyst",
            f"High-energy {top_genre} & festival beats powering {top_region} sessions.",
            "Beat Igniter",
        )
    if exploration_score >= 0.65:
        return (
            "Desi-Global Sound Wanderer",
            f"Rooted in {top_region} {top_genre} while exploring global sounds across eras.",
            "Sonic Nomad",
        )
    return (
        "Soulful Melodic Listener",
        f"Emotion-driven listener drawn to {top_mood.lower()} {top_genre} in {top_region}.",
        "Melody Keeper",
    )


def compute_taste_vectors(
    user: dict[str, Any],
    interactions: list[dict[str, Any]],
    liked_ids: list[str],
    playlists: list[dict[str, Any]],
    track_map: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    genre_scores: dict[str, float] = defaultdict(float)
    mood_scores: dict[str, float] = defaultdict(float)
    artist_scores: dict[str, float] = defaultdict(float)
    language_scores: dict[str, float] = defaultdict(float)
    region_scores: dict[str, float] = defaultdict(float)
    decade_scores: dict[str, float] = defaultdict(float)

    genre_counts: Counter[str] = Counter()
    mood_counts: Counter[str] = Counter()
    artist_counts: Counter[str] = Counter()
    language_counts: Counter[str] = Counter()
    region_counts: Counter[str] = Counter()
    decade_counts: Counter[str] = Counter()
    time_counts: Counter[str] = Counter()

    indian_weight = 0.0
    intl_weight = 0.0

    # 1. Explicit seed preferences from DB profile
    for g in user.get("favorite_genres", []):
        genre_scores[g] += 4.5
    for m in user.get("preferred_moods", []):
        mood_scores[m] += 4.5
    for a in user.get("favorite_artists", []):
        artist_scores[a] += 5.0
    for l in user.get("favorite_languages", []):
        language_scores[l] += 4.5
        if l in ("Hindi", "Punjabi", "Tamil", "Telugu", "Malayalam", "Kannada", "Bengali", "Assamese", "Marathi", "Gujarati"):
            indian_weight += 4.5
        else:
            intl_weight += 4.5
    for reg in user.get("preferred_regions", []):
        region_scores[reg] += 4.5
    if user.get("home_region"):
        region_scores[user["home_region"]] += 3.0
    for d in user.get("preferred_decades", []):
        decade_scores[d] += 4.5

    def _accumulate_track(t: dict[str, Any], weight: float, count_hit: bool = True) -> None:
        nonlocal indian_weight, intl_weight
        genre_scores[t["genre"]] += weight
        mood_scores[t["mood"]] += weight
        artist_scores[t["artist"]] += weight
        language_scores[t["language"]] += weight * 0.9
        region_scores[t.get("region", "Pan-India")] += weight * 0.9
        if t.get("state"):
            region_scores[t["state"]] += weight * 0.65
        decade_scores[t["decade"]] += weight * 0.85
        if weight > 0:
            if t.get("is_indian", True):
                indian_weight += weight
            else:
                intl_weight += weight
        if count_hit and weight > 0:
            genre_counts[t["genre"]] += 1
            mood_counts[t["mood"]] += 1
            artist_counts[t["artist"]] += 1
            language_counts[t["language"]] += 1
            region_counts[t.get("region", "Pan-India")] += 1
            decade_counts[t["decade"]] += 1

    # 2. Liked tracks
    for tid in liked_ids:
        t = track_map.get(tid)
        if t:
            _accumulate_track(t, 4.2, count_hit=True)

    # 3. User-created playlists
    user_playlists = [pl for pl in playlists if pl.get("owner_id") == user["id"]]
    for pl in user_playlists:
        if pl.get("mood"):
            mood_scores[pl["mood"]] += 2.5
        for t in pl.get("tracks", []):
            _accumulate_track(t, 2.2, count_hit=False)

    # 4. Continuous listening & social interactions
    total_listens = 0
    completed_listens = 0
    total_seconds = 0
    social_actions = 0
    seen_tracks: set[str] = set()

    for ev in interactions:
        etype = ev.get("event_type", "play_start")
        weight = EVENT_WEIGHTS.get(etype, 1.0)
        secs = int(ev.get("listen_seconds") or 0)
        comp = float(ev.get("completion_ratio") or 0.0)
        if etype in ("play_start", "play_complete", "skip", "random_keep"):
            total_listens += 1
            total_seconds += max(0, secs)
            if etype == "play_complete" or comp >= 0.7:
                completed_listens += 1
        if etype in ("comment", "vibe_post", "share", "like", "save_playlist"):
            social_actions += 1
        if ev.get("time_of_day"):
            time_counts[ev["time_of_day"]] += 1

        t = track_map.get(ev.get("track_id", ""))
        if not t:
            continue
        seen_tracks.add(t["id"])
        dur_bonus = min(1.5, secs / 45.0) if secs > 0 else 0.0
        eff = weight + (dur_bonus if weight > 0 else 0.0)
        _accumulate_track(t, eff, count_hit=(eff > 0))

    if not genre_scores:
        genre_scores["Bollywood"] = 1.0
    if not mood_scores:
        mood_scores["Romantic"] = 1.0
    if not language_scores:
        language_scores["Hindi"] = 1.0
    if not region_scores:
        region_scores["Pan-India"] = 1.0
    if not decade_scores:
        decade_scores["2020s"] = 1.0

    total_market = indian_weight + intl_weight
    indian_pct = round((indian_weight / total_market) * 100.0, 1) if total_market > 0 else 80.0
    intl_pct = round(100.0 - indian_pct, 1)

    unique_genres = len([k for k, v in genre_scores.items() if v > 0])
    unique_langs = len([k for k, v in language_scores.items() if v > 0])
    exploration_score = round(min(1.0, (unique_genres * 0.1 + unique_langs * 0.09 + len(seen_tracks) * 0.025)), 2)
    completion_rate = round((completed_listens / total_listens) * 100.0, 1) if total_listens > 0 else 80.0
    social_expressiveness = round(min(100.0, social_actions * 8.5 + len(liked_ids) * 4.0), 1)

    dom_genres = _to_distribution(genre_scores, genre_counts, GENRE_COLORS, limit=7)
    dom_moods = _to_distribution(mood_scores, mood_counts, MOOD_COLORS, limit=7)
    fav_artists = _to_distribution(artist_scores, artist_counts, GENRE_COLORS, limit=8)
    fav_languages = _to_distribution(language_scores, language_counts, GENRE_COLORS, limit=8)
    reg_prefs = _to_distribution(region_scores, region_counts, GENRE_COLORS, limit=7)
    pref_decades = sorted(_to_distribution(decade_scores, decade_counts, GENRE_COLORS, limit=8), key=lambda d: d["name"])

    if not time_counts:
        time_counts["evening"] = 3
        time_counts["late_night"] = 2
        time_counts["morning"] = 1
    time_scores = {k.replace("_", " ").title(): float(v) for k, v in time_counts.items()}
    time_dist = _to_distribution(time_scores, {k.replace("_", " ").title(): v for k, v in time_counts.items()}, GENRE_COLORS, limit=4)
    peak_time = time_dist[0]["name"] if time_dist else "Evening"

    archetype, tagline, badge = _derive_archetype(
        dom_genres, dom_moods, pref_decades, fav_languages, reg_prefs, indian_pct, exploration_score
    )

    tags: list[str] = []
    if indian_pct >= 55:
        tags.append("#IndiaFirst")
    if dom_genres:
        tags.append(f"#{dom_genres[0]['name'].replace(' ', '')}")
    if fav_languages:
        tags.append(f"#{fav_languages[0]['name']}Vibes")
    if reg_prefs:
        tags.append(f"#{reg_prefs[0]['name'].replace(' ', '')}")
    if pref_decades:
        tags.append(f"#{pref_decades[0]['name']}Classics" if pref_decades[0]["name"] < "2010s" else f"#{pref_decades[0]['name']}Pulse")
    if len([l for l in fav_languages if l["percentage"] >= 10]) >= 2:
        tags.append("#MultilingualIndia")
    if peak_time == "Late Night":
        tags.append("#LateNightChai")

    return {
        "genre_scores": dict(genre_scores),
        "mood_scores": dict(mood_scores),
        "artist_scores": dict(artist_scores),
        "language_scores": dict(language_scores),
        "region_scores": dict(region_scores),
        "decade_scores": dict(decade_scores),
        "indian_affinity_pct": indian_pct,
        "international_affinity_pct": intl_pct,
        "dominant_genres": dom_genres,
        "dominant_moods": dom_moods,
        "favorite_artists": fav_artists,
        "favorite_languages": fav_languages,
        "regional_preferences": reg_prefs,
        "preferred_decades": pref_decades,
        "archetype": archetype,
        "archetype_tagline": tagline,
        "archetype_badge": badge,
        "taste_tags": list(dict.fromkeys(tags))[:8],
        "listening_patterns": {
            "total_listens": total_listens,
            "total_minutes": max(1, round(total_seconds / 60.0)) if total_seconds else len(liked_ids) * 3,
            "liked_count": len(liked_ids),
            "playlist_count": len(user_playlists),
            "completion_rate": completion_rate,
            "exploration_score": round(exploration_score * 100.0, 1),
            "social_expressiveness": social_expressiveness,
            "peak_time_of_day": peak_time,
            "time_of_day_distribution": time_dist,
            "recent_interactions": [
                {
                    "id": ev["id"],
                    "track_id": ev["track_id"],
                    "track_title": track_map.get(ev["track_id"], {}).get("title", "Unknown Track"),
                    "track_artist": track_map.get(ev["track_id"], {}).get("artist", ""),
                    "event_type": ev["event_type"],
                    "listen_seconds": ev.get("listen_seconds", 0),
                    "context_mode": ev.get("context_mode", "feed"),
                    "created_at": ev["created_at"],
                }
                for ev in interactions[:15]
            ],
        },
        "diversity_score": exploration_score,
        "data_points_count": len(interactions) + len(liked_ids) + len(user.get("favorite_genres", [])) + len(user.get("favorite_artists", [])),
    }


def score_track_for_user(
    track: dict[str, Any],
    vectors: dict[str, Any],
    liked_set: set[str],
    prioritize_india: bool = True,
) -> tuple[float, str | None]:
    g_map = vectors["genre_scores"]
    m_map = vectors["mood_scores"]
    a_map = vectors["artist_scores"]
    d_map = vectors["decade_scores"]
    l_map = vectors["language_scores"]
    r_map = vectors.get("region_scores", {})

    score = float(track.get("trending_score", 0.0)) * 0.14
    reasons: list[tuple[float, str]] = []

    # India-First prioritization boost
    if prioritize_india and track.get("is_indian", True):
        score += 5.0
        if track.get("chart_rank") and track["chart_rank"] <= 15:
            pts = 6.5
            score += pts
            reasons.append((pts, f"India #{track['chart_rank']} on {track.get('chart_source', 'Apple India Top Songs')}"))

    if track["artist"] in a_map:
        pts = a_map[track["artist"]] * 2.2
        score += pts
        reasons.append((pts, f"Because you listen to {track['artist']}"))
    if track["language"] in l_map:
        pts = l_map[track["language"]] * 1.9
        score += pts
        reasons.append((pts, f"Matches your {track['language']} Music DNA"))
    if track.get("region") in r_map:
        pts = r_map[track["region"]] * 1.5
        score += pts
        reasons.append((pts, f"Trending in {track['region']}"))
    if track["genre"] in g_map:
        pts = g_map[track["genre"]] * 1.8
        score += pts
        reasons.append((pts, f"Fits your {track['genre']} affinity"))
    if track["mood"] in m_map:
        pts = m_map[track["mood"]] * 1.5
        score += pts
        reasons.append((pts, f"Matches your {track['mood']} mood"))
    if track["decade"] in d_map:
        pts = d_map[track["decade"]] * 1.2
        score += pts
        reasons.append((pts, f"{track['decade']} era pick"))

    if track["id"] in liked_set:
        score -= 2.0

    reason = max(reasons, key=lambda x: x[0])[1] if reasons else (
        f"India-First pick • {track.get('language')} {track.get('genre')}" if track.get("is_indian", True) else "International exploration pick"
    )
    return score, reason


def compute_signal_fingerprint(
    user: dict[str, Any],
    privacy: dict[str, Any],
    interactions: list[dict[str, Any]],
    liked_ids: list[str],
    playlists: list[dict[str, Any]],
) -> str:
    """Deterministic hash of all user signals affecting Music DNA & recommendations."""
    user_pl_tracks = sorted(
        {
            t["id"]
            for pl in playlists
            if pl.get("owner_id") == user["id"]
            for t in pl.get("tracks", [])
        }
    )
    event_counts = Counter(ev.get("event_type", "") for ev in interactions)
    payload = {
        "prefs": {
            "artists": sorted(user.get("favorite_artists", [])),
            "genres": sorted(user.get("favorite_genres", [])),
            "languages": sorted(user.get("favorite_languages", [])),
            "decades": sorted(user.get("preferred_decades", [])),
            "moods": sorted(user.get("preferred_moods", [])),
            "regions": sorted(user.get("preferred_regions", [])),
            "songs": sorted(user.get("favorite_songs", [])),
            "home_region": user.get("home_region", ""),
        },
        "privacy": {
            "save_history": bool(privacy.get("save_listening_history", True)),
            "private_session": bool(privacy.get("private_session", False)),
        },
        "liked": sorted(liked_ids),
        "saved": user_pl_tracks,
        "interactions": {
            "count": len(interactions),
            "latest_id": interactions[0]["id"] if interactions else "",
            "latest_at": interactions[0]["created_at"] if interactions else "",
            "events": dict(sorted(event_counts.items())),
        },
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


async def build_taste_profile(
    store: DatabaseStore,
    user_id: str,
    *,
    user: dict[str, Any] | None = None,
    privacy: dict[str, Any] | None = None,
    interactions: list[dict[str, Any]] | None = None,
    liked_ids: list[str] | None = None,
    playlists: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    user = user or await store.get_user_by_id(user_id)
    if not user:
        raise ValueError("User not found")
    privacy = privacy or await store.get_privacy(user_id)
    interactions = interactions if interactions is not None else await store.list_interactions(user_id, limit=500)
    liked_ids = liked_ids if liked_ids is not None else await store.get_liked_track_ids(user_id)
    playlists = playlists if playlists is not None else await store.list_playlists(owner_id=user_id, include_public=True)
    all_tracks = await store.list_tracks(limit=400)
    track_map = {t["id"]: t for t in all_tracks}

    vectors = compute_taste_vectors(user, interactions, liked_ids, playlists, track_map)

    now_label = datetime.now(timezone.utc).strftime("%b %Y")
    if privacy.get("save_listening_history", True) and not privacy.get("private_session", False):
        await store.upsert_current_snapshot(
            user_id,
            f"{now_label} (Live)",
            {
                "dominant_genres": {d["name"]: d["percentage"] for d in vectors["dominant_genres"][:5]},
                "dominant_moods": {d["name"]: d["percentage"] for d in vectors["dominant_moods"][:5]},
                "preferred_decades": {d["name"]: d["percentage"] for d in vectors["preferred_decades"][:5]},
                "preferred_languages": {d["name"]: d["percentage"] for d in vectors["favorite_languages"][:5]},
                "archetype": vectors["archetype"],
                "diversity_score": vectors["diversity_score"],
            },
        )

    snapshots = await store.list_snapshots(user_id)
    if not snapshots:
        snapshots = [
            {
                "period_label": f"{now_label} (Live)",
                "recorded_at": datetime.now(timezone.utc).isoformat(),
                "archetype": vectors["archetype"],
                "diversity_score": vectors["diversity_score"],
                "dominant_genres": {d["name"]: d["percentage"] for d in vectors["dominant_genres"][:5]},
                "dominant_moods": {d["name"]: d["percentage"] for d in vectors["dominant_moods"][:5]},
                "preferred_decades": {d["name"]: d["percentage"] for d in vectors["preferred_decades"][:5]},
                "preferred_languages": {d["name"]: d["percentage"] for d in vectors["favorite_languages"][:5]},
            }
        ]

    liked_set = set(liked_ids)
    scored_tracks = []
    for t in all_tracks:
        sc, reason = score_track_for_user(t, vectors, liked_set, prioritize_india=True)
        scored_tracks.append((sc, reason, t))
    scored_tracks.sort(key=lambda x: x[0], reverse=True)

    top_ids = [t["id"] for _, _, t in scored_tracks[:12]]
    like_counts = await store.get_track_like_counts(top_ids)
    comment_counts = await store.get_track_comment_counts(top_ids)
    vibe_counts = await store.get_track_vibe_counts(top_ids)

    rec_tracks = [
        {
            **t,
            "liked_by_me": t["id"] in liked_set,
            "likes_count": like_counts.get(t["id"], 0),
            "comments_count": comment_counts.get(t["id"], 0),
            "vibes_count": vibe_counts.get(t["id"], 0),
            "recommendation_reason": reason,
        }
        for _, reason, t in scored_tracks[:10]
    ]

    mood_rank = {m["name"]: m["percentage"] for m in vectors["dominant_moods"]}
    rec_playlists = sorted(
        playlists,
        key=lambda pl: (mood_rank.get(pl.get("mood", ""), 0.0) + (5.0 if pl.get("is_mood_curated") else 0.0)),
        reverse=True,
    )[:4]

    last_analyzed_at = datetime.now(timezone.utc).isoformat()
    fingerprint = compute_signal_fingerprint(user, privacy, interactions, liked_ids, playlists)
    safe_user = {k: v for k, v in user.items() if k != "password_hash"}
    return {
        "user": safe_user,
        "privacy": privacy,
        "archetype": vectors["archetype"],
        "archetype_tagline": vectors["archetype_tagline"],
        "archetype_badge": vectors["archetype_badge"],
        "indian_affinity_pct": vectors["indian_affinity_pct"],
        "international_affinity_pct": vectors["international_affinity_pct"],
        "taste_tags": vectors["taste_tags"],
        "dominant_genres": vectors["dominant_genres"],
        "dominant_moods": vectors["dominant_moods"],
        "favorite_artists": vectors["favorite_artists"],
        "favorite_languages": vectors["favorite_languages"],
        "regional_preferences": vectors["regional_preferences"],
        "preferred_decades": vectors["preferred_decades"],
        "listening_patterns": vectors["listening_patterns"],
        "evolution": snapshots,
        "recommended_tracks": rec_tracks,
        "recommended_playlists": rec_playlists,
        "data_points_count": vectors["data_points_count"],
        "last_analyzed_at": last_analyzed_at,
        "signal_fingerprint": fingerprint,
    }


async def refresh_taste_profile_if_needed(
    store: DatabaseStore, user_id: str, force: bool = False
) -> dict[str, Any]:
    """
    Re-evaluate user Music DNA only if listening signals, likes, saves, or interests changed.
    Persists updated profile and timestamp in user_taste_profiles (Supabase/SQLite).
    """
    user = await store.get_user_by_id(user_id)
    if not user:
        raise ValueError("User not found")
    privacy = await store.get_privacy(user_id)
    interactions = await store.list_interactions(user_id, limit=500)
    liked_ids = await store.get_liked_track_ids(user_id)
    playlists = await store.list_playlists(owner_id=user_id, include_public=True)

    fingerprint = compute_signal_fingerprint(user, privacy, interactions, liked_ids, playlists)
    cached = await store.get_cached_taste_profile(user_id)
    if (
        not force
        and cached
        and cached.get("signal_fingerprint") == fingerprint
        and isinstance(cached.get("profile_payload"), dict)
        and cached["profile_payload"].get("archetype")
    ):
        return {
            "refreshed": False,
            "status": "unchanged",
            "last_analyzed_at": cached["last_analyzed_at"],
            "signal_fingerprint": fingerprint,
            "profile": cached["profile_payload"],
        }

    profile = await build_taste_profile(
        store,
        user_id,
        user=user,
        privacy=privacy,
        interactions=interactions,
        liked_ids=liked_ids,
        playlists=playlists,
    )
    await store.upsert_cached_taste_profile(user_id, fingerprint, profile, profile["last_analyzed_at"])
    return {
        "refreshed": True,
        "status": "recomputed",
        "last_analyzed_at": profile["last_analyzed_at"],
        "signal_fingerprint": fingerprint,
        "profile": profile,
    }
