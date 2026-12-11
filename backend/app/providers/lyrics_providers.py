import re
from typing import Any
from urllib.parse import quote

from app.providers.base import normalize_primary_artist, normalize_title_for_dedup
from app.providers.resilience import ResilientHttpClient


def parse_lrc_lines(text: str) -> list[dict[str, Any]]:
    """Parse genuine LRC ([mm:ss.xx]) or timestamped cue lines."""
    if not text:
        return []
    lrc_pattern = re.compile(r"\[(\d{1,2}):(\d{2})(?:\.\d{1,3})?\]\s*(.+)")
    ts_pattern = re.compile(r"(?:^|\n)\s*(\d{1,2}):(\d{2})\s*[-–—]?\s*(.+)")
    parsed: list[dict[str, Any]] = []
    for line in text.splitlines():
        m = lrc_pattern.search(line)
        if m:
            sec = int(m.group(1)) * 60 + int(m.group(2))
            body = m.group(3).strip()
            if body:
                parsed.append({"time_sec": sec, "line": body[:160], "mood_note": "Lyric"})
    if len(parsed) >= 3:
        return parsed[:60]
    for m in ts_pattern.finditer(text):
        sec = int(m.group(1)) * 60 + int(m.group(2))
        body = m.group(3).strip()
        if body and len(body) > 4:
            parsed.append({"time_sec": sec, "line": body[:160], "mood_note": "Cue"})
    return parsed[:60] if len(parsed) >= 3 else []


class MusixmatchLyricsAdapter:
    provider_id = "musixmatch"

    def __init__(self, http: ResilientHttpClient, api_key: str = ""):
        self.http = http
        self.api_key = api_key.strip()

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key)

    async def fetch_lyrics(self, title: str, artist: str) -> dict[str, Any] | None:
        if not self.is_configured:
            return None
        ck = f"lyrics:mx:{title.lower()}::{artist.lower()}"
        try:
            data = await self.http.get_json(
                self.provider_id,
                "https://api.musixmatch.com/ws/1.1/matcher.subtitle.get",
                params={
                    "q_track": title,
                    "q_artist": artist,
                    "f_subtitle_length": 0,
                    "f_subtitle_length_max_deviation": 0,
                    "subtitle_format": "lrc",
                    "apikey": self.api_key,
                },
                cache_key=ck,
                cache_ttl_sec=86400.0,
            )
            if not isinstance(data, dict):
                return None
            sub = ((data.get("message") or {}).get("body") or {}).get("subtitle", {}).get("subtitle_body", "")
            lines = parse_lrc_lines(sub)
            if not lines:
                return None
            return {
                "lyrics_licensed": True,
                "lyrics_source": "musixmatch",
                "attribution": "Licensed Time-Synced Lyrics • Musixmatch",
                "synced_lyrics": lines,
                "plain_lyrics": "\n".join(x["line"] for x in lines),
            }
        except Exception:
            return None


class LrclibLyricsAdapter:
    """Open keyless LRC & plain lyrics provider (lrclib.net)."""

    provider_id = "lrclib"

    def __init__(self, http: ResilientHttpClient):
        self.http = http

    async def fetch_lyrics(self, title: str, artist: str) -> dict[str, Any] | None:
        clean_title = normalize_title_for_dedup(title) or title
        clean_artist = normalize_primary_artist(artist) or artist
        ck = f"lyrics:lrclib:{clean_title}::{clean_artist}"
        try:
            # Try exact match first, then fuzzy search
            data = await self.http.get_json(
                self.provider_id,
                "https://lrclib.net/api/get",
                params={"track_name": title.strip(), "artist_name": artist.strip()},
                cache_key=f"{ck}:exact",
                cache_ttl_sec=43200.0,
            )
            candidate = data if isinstance(data, dict) else None
            if not candidate or (not candidate.get("syncedLyrics") and not candidate.get("plainLyrics")):
                search_res = await self.http.get_json(
                    self.provider_id,
                    "https://lrclib.net/api/search",
                    params={"track_name": clean_title, "artist_name": clean_artist},
                    cache_key=f"{ck}:search",
                    cache_ttl_sec=43200.0,
                )
                if isinstance(search_res, list) and search_res:
                    # Prefer item that includes syncedLyrics
                    candidate = next((x for x in search_res if x.get("syncedLyrics")), search_res[0])

            if not isinstance(candidate, dict):
                return None
            synced_raw = candidate.get("syncedLyrics") or ""
            plain_raw = candidate.get("plainLyrics") or ""
            lines = parse_lrc_lines(synced_raw)
            if not lines and not plain_raw:
                return None
            if not lines and plain_raw:
                # Build untimed reading lines only when synced LRC isn't present
                plain_lines = [ln.strip() for ln in plain_raw.splitlines() if ln.strip()][:32]
                lines = [{"time_sec": idx * 5, "line": ln[:160], "mood_note": "Plain"} for idx, ln in enumerate(plain_lines)]
            return {
                "lyrics_licensed": False,
                "lyrics_source": "lrclib",
                "attribution": "Community LRC Lyrics • LRCLIB",
                "synced_lyrics": lines,
                "plain_lyrics": plain_raw or "\n".join(x["line"] for x in lines),
                "has_timestamps": bool(parse_lrc_lines(synced_raw)),
            }
        except Exception:
            return None


class LyricsOvhAdapter:
    """Public-APIs listed simple plain-lyrics fallback (api.lyrics.ovh)."""

    provider_id = "lyrics_ovh"

    def __init__(self, http: ResilientHttpClient):
        self.http = http

    async def fetch_lyrics(self, title: str, artist: str) -> dict[str, Any] | None:
        clean_artist = artist.split(",")[0].split("&")[0].strip()
        clean_title = re.sub(r"\s*\(.*?\)|\[.*?\]", "", title).strip()
        if not clean_artist or not clean_title:
            return None
        ck = f"lyrics:ovh:{clean_artist.lower()}::{clean_title.lower()}"
        url = f"https://api.lyrics.ovh/v1/{quote(clean_artist)}/{quote(clean_title)}"
        try:
            data = await self.http.get_json(
                self.provider_id,
                url,
                cache_key=ck,
                cache_ttl_sec=43200.0,
                timeout=8.0,
            )
            if not isinstance(data, dict) or not data.get("lyrics"):
                return None
            raw = str(data["lyrics"]).strip()
            lines = [
                {"time_sec": idx * 5, "line": ln.strip()[:160], "mood_note": "Lyric"}
                for idx, ln in enumerate(raw.splitlines())
                if ln.strip()
            ][:35]
            return {
                "lyrics_licensed": False,
                "lyrics_source": "lyrics_ovh",
                "attribution": "Plain Lyrics • Lyrics.ovh",
                "synced_lyrics": lines,
                "plain_lyrics": raw,
                "has_timestamps": False,
            }
        except Exception:
            return None


class LyricsCoordinator:
    """Cascades lyrics resolution across official licensed (Musixmatch) -> open synced (LRCLIB) -> Lyrics.ovh."""

    def __init__(self, http: ResilientHttpClient, musixmatch_api_key: str = ""):
        self.musixmatch = MusixmatchLyricsAdapter(http, musixmatch_api_key)
        self.lrclib = LrclibLyricsAdapter(http)
        self.lyrics_ovh = LyricsOvhAdapter(http)

    async def fetch_best_lyrics(self, title: str, artist: str) -> dict[str, Any] | None:
        for adapter in (self.musixmatch, self.lrclib, self.lyrics_ovh):
            res = await adapter.fetch_lyrics(title, artist)
            if res:
                return res
        return None
