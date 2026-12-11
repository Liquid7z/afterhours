import math
from typing import Any

from app.db.store import DatabaseStore
from app.services.taste_intelligence import compute_taste_vectors


def _cosine_similarity(a: dict[str, float], b: dict[str, float]) -> float:
    if not a or not b:
        return 0.0
    keys = set(a) | set(b)
    dot = sum(max(0.0, a.get(k, 0.0)) * max(0.0, b.get(k, 0.0)) for k in keys)
    mag_a = math.sqrt(sum(max(0.0, v) ** 2 for v in a.values()))
    mag_b = math.sqrt(sum(max(0.0, v) ** 2 for v in b.values()))
    if mag_a == 0.0 or mag_b == 0.0:
        return 0.0
    return dot / (mag_a * mag_b)


def _match_label(score: float) -> str:
    if score >= 85:
        return "Sonic Soulmate"
    if score >= 70:
        return "Frequency Twin"
    if score >= 50:
        return "Vibe Companion"
    return "Regional Contrast"


async def compute_tastematches(store: DatabaseStore, current_user_id: str) -> list[dict[str, Any]]:
    me = await store.get_user_by_id(current_user_id)
    if not me:
        return []

    all_users = await store.list_users()
    all_tracks = await store.list_tracks(limit=400)
    track_map = {t["id"]: t for t in all_tracks}
    all_playlists = await store.list_playlists(include_public=True)
    following_ids = set(await store.get_following_ids(current_user_id))

    my_interactions = await store.list_interactions(current_user_id, limit=500)
    my_liked = await store.get_liked_track_ids(current_user_id)
    my_vec = compute_taste_vectors(me, my_interactions, my_liked, all_playlists, track_map)
    my_liked_set = set(my_liked)

    matches: list[dict[str, Any]] = []
    for other in all_users:
        if other["id"] == current_user_id:
            continue
        other_privacy = await store.get_privacy(other["id"])
        if not other_privacy.get("allow_tastematch", True):
            continue

        other_interactions = await store.list_interactions(other["id"], limit=500)
        other_liked = await store.get_liked_track_ids(other["id"])
        other_vec = compute_taste_vectors(other, other_interactions, other_liked, all_playlists, track_map)

        genre_sim = _cosine_similarity(my_vec["genre_scores"], other_vec["genre_scores"])
        mood_sim = _cosine_similarity(my_vec["mood_scores"], other_vec["mood_scores"])
        decade_sim = _cosine_similarity(my_vec["decade_scores"], other_vec["decade_scores"])
        lang_sim = _cosine_similarity(my_vec["language_scores"], other_vec["language_scores"])
        region_sim = _cosine_similarity(my_vec["region_scores"], other_vec["region_scores"])
        artist_sim = _cosine_similarity(my_vec["artist_scores"], other_vec["artist_scores"])

        other_liked_set = set(other_liked)
        shared_track_ids = list(my_liked_set & other_liked_set)
        union_tracks = my_liked_set | other_liked_set
        track_jaccard = (len(shared_track_ids) / len(union_tracks)) if union_tracks else 0.0

        raw = (
            genre_sim * 0.26
            + mood_sim * 0.22
            + lang_sim * 0.18
            + region_sim * 0.12
            + decade_sim * 0.10
            + max(artist_sim, track_jaccard) * 0.12
        )
        compatibility = round(min(98.0, max(22.0, raw * 100.0)), 1)

        shared_genres = sorted(
            set(my_vec["genre_scores"]) & set(other_vec["genre_scores"]),
            key=lambda g: my_vec["genre_scores"][g] + other_vec["genre_scores"][g],
            reverse=True,
        )[:4]
        shared_moods = sorted(
            set(my_vec["mood_scores"]) & set(other_vec["mood_scores"]),
            key=lambda m: my_vec["mood_scores"][m] + other_vec["mood_scores"][m],
            reverse=True,
        )[:3]
        shared_decades = sorted(set(my_vec["decade_scores"]) & set(other_vec["decade_scores"]))[:4]
        shared_languages = sorted(set(my_vec["language_scores"]) & set(other_vec["language_scores"]))[:4]
        shared_regions = sorted(set(my_vec["region_scores"]) & set(other_vec["region_scores"]))[:3]
        shared_artists = sorted(set(my_vec["artist_scores"]) & set(other_vec["artist_scores"]))[:4]

        shared_tracks = [track_map[tid] for tid in shared_track_ids if tid in track_map][:4]
        bridge_ids = [tid for tid in other_liked if tid not in my_liked_set and tid in track_map]
        bridge_tracks = [track_map[tid] for tid in bridge_ids[:4]]
        if not bridge_tracks:
            top_lang = other_vec["favorite_languages"][0]["name"] if other_vec["favorite_languages"] else None
            bridge_tracks = [t for t in all_tracks if t["language"] == top_lang and t["id"] not in my_liked_set][:4]

        safe_other = {k: v for k, v in other.items() if k != "password_hash"}
        matches.append(
            {
                "user": safe_other,
                "compatibility_score": compatibility,
                "match_label": _match_label(compatibility),
                "shared_genres": shared_genres,
                "shared_moods": shared_moods,
                "shared_decades": shared_decades,
                "shared_languages": shared_languages,
                "shared_regions": shared_regions,
                "shared_artists": shared_artists,
                "dimension_scores": {
                    "Genres": round(genre_sim * 100, 1),
                    "Moods": round(mood_sim * 100, 1),
                    "Languages": round(lang_sim * 100, 1),
                    "Regions": round(region_sim * 100, 1),
                    "Decades": round(decade_sim * 100, 1),
                },
                "shared_tracks": shared_tracks,
                "bridge_tracks": bridge_tracks,
                "is_following": other["id"] in following_ids,
            }
        )

    matches.sort(key=lambda m: m["compatibility_score"], reverse=True)
    return matches
