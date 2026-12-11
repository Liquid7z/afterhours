from datetime import datetime, timedelta, timezone
import random
from typing import Any

from app.db.store import DatabaseStore
from app.providers.base import compute_canonical_id, ensure_track_identity
from app.services.music_catalog import MusicCatalogService
from app.services.taste_intelligence import compute_taste_vectors, score_track_for_user


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _norm(val: Any) -> str:
    return str(val or "").strip().lower()


def _sequence_with_diversity(candidates: list[dict[str, Any]], limit: int) -> list[dict[str, Any]]:
    """
    Greedy diversity sequencer:
    - Never outputs duplicate canonical track IDs.
    - Prevents consecutive tracks by the same artist or album when alternatives exist.
    - Penalizes consecutive same genre or language so the feed spans Indian regions, indie, classics, and global cuts.
    """
    pool = list(candidates)
    selected: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    while pool and len(selected) < limit:
        last = selected[-1] if selected else None
        prev2 = selected[-2] if len(selected) >= 2 else None

        best_idx = 0
        best_score = -1e9

        # Evaluate top window for fast O(N) performance with rich diversity
        window = min(len(pool), 28)
        for i in range(window):
            cand = pool[i]
            cid = cand["id"]
            if cid in seen_ids:
                continue

            # Base rank position score (preserve relevance while enforcing diversity)
            pos_score = float(window - i) * 1.4

            if last:
                if _norm(cand.get("artist")) == _norm(last.get("artist")):
                    pos_score -= 100.0
                if cand.get("album") and _norm(cand.get("album")) == _norm(last.get("album")):
                    pos_score -= 35.0
                if _norm(cand.get("genre")) == _norm(last.get("genre")):
                    pos_score -= 12.0
                if _norm(cand.get("language")) == _norm(last.get("language")):
                    pos_score -= 7.0
            if prev2:
                if _norm(cand.get("artist")) == _norm(prev2.get("artist")):
                    pos_score -= 25.0
                if _norm(cand.get("genre")) == _norm(prev2.get("genre")):
                    pos_score -= 6.0

            if pos_score > best_score:
                best_score = pos_score
                best_idx = i

        chosen = pool.pop(best_idx)
        if chosen["id"] not in seen_ids:
            seen_ids.add(chosen["id"])
            selected.append(chosen)

    return selected


def _mix_familiar_and_discovery(
    familiar_ranked: list[dict[str, Any]],
    exploration_pool: list[dict[str, Any]],
    limit: int,
) -> list[dict[str, Any]]:
    """Interleave ~70% personalized/popular picks with ~30% fresh exploration across unseen artists/eras."""
    merged: list[dict[str, Any]] = []
    seen: set[str] = set()
    f_idx = 0
    e_idx = 0
    step = 0
    while len(merged) < limit * 2 and (f_idx < len(familiar_ranked) or e_idx < len(exploration_pool)):
        take_explore = (step % 3 == 2)
        pick = None
        if take_explore and e_idx < len(exploration_pool):
            pick = exploration_pool[e_idx]
            e_idx += 1
        elif f_idx < len(familiar_ranked):
            pick = familiar_ranked[f_idx]
            f_idx += 1
        elif e_idx < len(exploration_pool):
            pick = exploration_pool[e_idx]
            e_idx += 1
        if pick and pick["id"] not in seen:
            seen.add(pick["id"])
            merged.append(pick)
        step += 1
    return merged


async def generate_deduped_feed(
    store: DatabaseStore,
    catalog: MusicCatalogService,
    *,
    mode: str = "for_you",
    limit: int = 12,
    exclude_ids: list[str] | None = None,
    user: dict[str, Any] | None = None,
    cooldown_hours: float = 12.0,
    session_id: str = "",
) -> dict[str, Any]:
    now = _now_utc()
    now_iso = now.isoformat()
    cooldown_until_iso = (now + timedelta(hours=max(0.1, cooldown_hours))).isoformat()

    excluded: set[str] = {eid.strip() for eid in (exclude_ids or []) if eid.strip()}
    cooldown_ids: list[str] = []
    disliked_ids: set[str] = set()
    liked_ids: list[str] = []

    if user:
        cooldown_ids = await store.get_active_cooldown_track_ids(user["id"], now_iso)
        disliked_ids = set(await store.get_disliked_track_ids(user["id"]))
        liked_ids = await store.get_liked_track_ids(user["id"])
        excluded.update(cooldown_ids)
        excluded.update(disliked_ids)

    all_tracks = [ensure_track_identity(t) for t in await store.list_tracks(limit=500)]
    excluded_canon_ids = {
        t["canonical_id"] for t in all_tracks if t["id"] in excluded
    }
    if mode == "full_songs":
        pool = [
            t
            for t in all_tracks
            if not t.get("is_preview") and t["id"] not in excluded and t["canonical_id"] not in excluded_canon_ids
        ]
    else:
        pool = [t for t in all_tracks if t["id"] not in excluded and t["canonical_id"] not in excluded_canon_ids]

    # Auto-replenish catalog dynamically if unseen pool is running low
    if len(pool) < limit and mode != "full_songs":
        seed_idx = len(excluded) // max(1, limit)
        fresh = await catalog.fetch_fresh_discovery_batch(seed_idx=seed_idx)
        if fresh:
            await store.upsert_tracks(fresh)
            all_tracks = [ensure_track_identity(t) for t in await store.list_tracks(limit=500)]
            excluded_canon_ids = {t["canonical_id"] for t in all_tracks if t["id"] in excluded}
            pool = [t for t in all_tracks if t["id"] not in excluded and t["canonical_id"] not in excluded_canon_ids]

    if not pool:
        return {
            "tracks": [],
            "exhausted": True,
            "cooldown_count": len(cooldown_ids),
            "total_catalog": len(all_tracks),
            "cooldown_hours": cooldown_hours,
        }

    # Cross-provider canonical deduplication of candidate pool (prefer full songs & richer sources)
    dedup_map: dict[str, dict[str, Any]] = {}
    for t in pool:
        cid = t["canonical_id"]
        prev = dedup_map.get(cid)
        if prev is None or (prev.get("is_preview", True) and not t.get("is_preview", True)):
            dedup_map[cid] = t
    candidates = list(dedup_map.values())

    if user and mode != "trending":
        interactions = await store.list_interactions(user["id"], limit=200)
        playlists = await store.list_playlists(owner_id=user["id"], include_public=True)
        track_map = {t["id"]: t for t in all_tracks}
        vectors = compute_taste_vectors(user, interactions, liked_ids, playlists, track_map)
        liked_set = set(liked_ids)
        known_artists = {a.lower() for a in vectors["artist_scores"].keys()}

        familiar: list[tuple[float, dict[str, Any]]] = []
        explore: list[tuple[float, dict[str, Any]]] = []

        for t in candidates:
            sc, reason = score_track_for_user(t, vectors, liked_set, prioritize_india=True)
            if not t.get("is_preview"):
                sc += 4.5
            enriched = {**t, "recommendation_reason": reason}
            is_unheard_artist = _norm(t.get("artist")) not in known_artists
            if is_unheard_artist and (t.get("is_classic") or not t.get("is_indian") or "emerging_indie" in (t.get("category_tags") or [])):
                enriched["recommendation_reason"] = enriched.get("recommendation_reason") or f"New artist discovery • {t['genre']}"
                explore.append((sc + random.uniform(0, 3.0), enriched))
            else:
                familiar.append((sc + random.uniform(0, 1.5), enriched))

        familiar.sort(key=lambda x: x[0], reverse=True)
        explore.sort(key=lambda x: x[0], reverse=True)
        mixed = _mix_familiar_and_discovery(
            [t for _, t in familiar],
            [t for _, t in explore],
            limit=limit,
        )
    else:
        # Trending / Guest diverse blend across full songs, trending India, regional, indie, classics, international
        random.shuffle(candidates)
        candidates.sort(key=lambda t: (bool(t.get("is_indian", True)), not t.get("is_preview", False), t.get("trending_score", 0)), reverse=True)
        mixed = candidates

    ordered = _sequence_with_diversity(mixed, limit=limit)

    if user and ordered:
        await store.record_feed_shown(
            user["id"],
            [t["id"] for t in ordered],
            shown_at=now_iso,
            cooldown_until=cooldown_until_iso,
            session_id=session_id,
        )

    return {
        "tracks": ordered,
        "exhausted": False,
        "cooldown_count": len(cooldown_ids) + len(ordered),
        "total_catalog": len(all_tracks),
        "cooldown_hours": cooldown_hours,
    }
