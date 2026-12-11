import hashlib
import re
import unicodedata
from typing import Any

_NOISE_PARENS_RE = re.compile(
    r"[\(\[][^\)\]]*(?:feat\.?|ft\.?|from\s+\"?|official|lyric(?:al)?|audio|video|remaster(?:ed)?|version|radio\s+edit|slowed|reverb|lofi|lo-fi|4k|hd|unplugged)[^\)\]]*[\)\]]",
    re.IGNORECASE,
)
_FEAT_TAIL_RE = re.compile(r"\b(?:feat\.?|ft\.?)\s+.+$", re.IGNORECASE)
_MULTI_SPACE_RE = re.compile(r"\s+")
_PUNCT_RE = re.compile(r"[^\w\s]")


def normalize_title_for_dedup(title: str) -> str:
    txt = unicodedata.normalize("NFKC", title or "").strip()
    txt = _NOISE_PARENS_RE.sub(" ", txt)
    txt = _FEAT_TAIL_RE.sub(" ", txt)
    # Strip trailing dash tags like "- Single" or "- From Movie"
    txt = re.sub(r"\s+[-–—]\s+(?:from\s+.+|single|remaster.*|acoustic.*|version)$", "", txt, flags=re.IGNORECASE)
    txt = _PUNCT_RE.sub(" ", txt.lower())
    return _MULTI_SPACE_RE.sub(" ", txt).strip()


def normalize_primary_artist(artist: str) -> str:
    txt = unicodedata.normalize("NFKC", artist or "").strip().lower()
    # Extract primary credited artist when multiple collaborators are formatted inconsistently across providers
    parts = re.split(r"\s*(?:,|&|\bfeat\.?\b|\bft\.?\b|\bx\b|\band\b)\s*", txt, maxsplit=1)
    primary = parts[0] if parts and parts[0].strip() else txt
    primary = _PUNCT_RE.sub(" ", primary)
    return _MULTI_SPACE_RE.sub(" ", primary).strip()


def compute_canonical_key(title: str, artist: str) -> str:
    nt = normalize_title_for_dedup(title)
    na = normalize_primary_artist(artist)
    return f"{nt}::{na}"


def compute_canonical_id(title: str, artist: str) -> str:
    key = compute_canonical_key(title, artist)
    digest = hashlib.sha1(key.encode("utf-8")).hexdigest()[:16]
    return f"canon:{digest}"


def ensure_track_identity(track: dict[str, Any]) -> dict[str, Any]:
    """Attach canonical_id + canonical_key + source_attribution metadata without altering primary id."""
    title = str(track.get("title") or "")
    artist = str(track.get("artist") or "")
    cid = track.get("canonical_id") or compute_canonical_id(title, artist)
    ckey = track.get("canonical_key") or compute_canonical_key(title, artist)
    src = str(track.get("external_source") or "unknown")
    playback = "full" if (not track.get("is_preview") or track.get("full_song_url") or track.get("youtube_video_id")) else "preview_30s"

    out = dict(track)
    out["canonical_id"] = cid
    out["canonical_key"] = ckey
    out.setdefault("available_sources", [src])
    out["playback_availability"] = playback
    if not out.get("source_attribution"):
        out["source_attribution"] = out.get("chart_source") or out.get("license_note") or src
    return out


def _track_quality_score(track: dict[str, Any]) -> tuple[int, int, float, int]:
    """Rank duplicate tracks across providers so the best authorized playback & metadata wins."""
    is_full = 1 if (not track.get("is_preview") or track.get("full_song_url") or track.get("youtube_video_id")) else 0
    has_youtube = 1 if track.get("youtube_video_id") else 0
    has_art = 1 if track.get("artwork_url") else 0
    has_rank = 1 if track.get("chart_rank") else 0
    trend = float(track.get("trending_score") or 0.0)
    return (is_full, has_youtube + has_art + has_rank, trend, int(track.get("duration_sec") or 0))


def deduplicate_canonical_tracks(tracks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    Deduplicate tracks both by exact provider `id` AND by `canonical_id` (title + primary artist),
    merging cross-provider playback sources, category tags, artwork, and chart ranks cleanly.
    """
    by_canonical: dict[str, dict[str, Any]] = {}
    order: list[str] = []

    for raw in tracks:
        t = ensure_track_identity(raw)
        cid = t["canonical_id"]
        existing = by_canonical.get(cid)
        if not existing:
            by_canonical[cid] = t
            order.append(cid)
            continue

        # Merge duplicate representing the same canonical song from another provider
        new_wins = _track_quality_score(t) > _track_quality_score(existing)
        winner = dict(t if new_wins else existing)
        loser = existing if new_wins else t

        winner["category_tags"] = list(
            dict.fromkeys([*(existing.get("category_tags") or []), *(t.get("category_tags") or [])])
        )
        winner["tags"] = list(dict.fromkeys([*(existing.get("tags") or []), *(t.get("tags") or [])]))[:8]
        winner["available_sources"] = list(
            dict.fromkeys([*(existing.get("available_sources") or []), *(t.get("available_sources") or [])])
        )
        winner["trending_score"] = max(float(existing.get("trending_score") or 0.0), float(t.get("trending_score") or 0.0))

        # Preserve full-song or YouTube playback from either source
        if not winner.get("full_song_url") and loser.get("full_song_url"):
            winner["full_song_url"] = loser["full_song_url"]
            winner["is_preview"] = False
        if not winner.get("youtube_video_id") and loser.get("youtube_video_id"):
            winner["youtube_video_id"] = loser["youtube_video_id"]
            winner["is_preview"] = False
        if not winner.get("artwork_url") and loser.get("artwork_url"):
            winner["artwork_url"] = loser["artwork_url"]
        if not winner.get("chart_rank") and loser.get("chart_rank"):
            winner["chart_rank"] = loser["chart_rank"]
            winner["chart_source"] = loser.get("chart_source") or winner.get("chart_source", "")
        if not winner.get("synced_lyrics") and loser.get("synced_lyrics"):
            winner["synced_lyrics"] = loser["synced_lyrics"]
            winner["lyrics_licensed"] = bool(loser.get("lyrics_licensed"))

        winner["playback_availability"] = (
            "full" if (not winner.get("is_preview") or winner.get("full_song_url") or winner.get("youtube_video_id")) else "preview_30s"
        )
        by_canonical[cid] = winner

    return [by_canonical[cid] for cid in order]
