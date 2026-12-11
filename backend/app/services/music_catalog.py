import asyncio
import logging
import re
from datetime import datetime
from typing import Any
from urllib.parse import quote
import httpx

from app.providers.base import deduplicate_canonical_tracks, ensure_track_identity
from app.providers.enrichment_providers import ArtistEnrichmentCoordinator
from app.providers.lyrics_providers import LyricsCoordinator
from app.providers.radio_events_providers import RadioEventsCoordinator
from app.providers.resilience import ResilientHttpClient

logger = logging.getLogger("afterhours.catalog")

MOOD_KEYWORDS: dict[str, tuple[str, ...]] = {
    "Chill": ("chill", "lofi", "lo-fi", "ambient", "downtempo", "relax", "dream", "easygoing", "peaceful", "acoustic", "monsoon", "chai"),
    "Euphoric": ("dance", "house", "edm", "euphoric", "party", "upbeat", "energizing", "excited", "bhangra", "garba", "celebration", "festival", "diwali", "holi"),
    "Melancholy": ("sad", "melancholy", "heartbreak", "blue", "lonely", "yearning", "ballad", "soul", "bewafa", "judai", "dard"),
    "Focus": ("focus", "study", "instrumental", "classical", "piano", "jazz", "sitar", "tabla", "raga", "meditation", "bhajan"),
    "Fiery": ("fiery", "dubstep", "trap", "rock", "metal", "hip-hop", "rap", "mass", "illuminati", "bass"),
    "Romantic": ("love", "romantic", "tender", "sentimental", "r&b", "ishq", "pyaar", "mohabbat", "tum", "dil", "sufi"),
    "Nostalgic": ("retro", "synthwave", "classic", "vintage", "90s", "80s", "70s", "60s", "evergreen", "oldies", "golden"),
}

LANGUAGE_REGION_MAP: dict[str, str] = {
    "Hindi": "Pan-India",
    "Punjabi": "North India",
    "Haryanvi": "North India",
    "Garhwali": "North India",
    "Urdu": "North India",
    "Tamil": "South India",
    "Telugu": "South India",
    "Malayalam": "South India",
    "Kannada": "South India",
    "Bengali": "East India",
    "Odia": "East India",
    "Bhojpuri": "East India",
    "Assamese": "Northeast India",
    "Manipuri": "Northeast India",
    "Khasi": "Northeast India",
    "Mizo": "Northeast India",
    "Nagamese": "Northeast India",
    "Nepali": "Northeast India",
    "Kokborok": "Northeast India",
    "Marathi": "West India",
    "Gujarati": "West India",
    "Rajasthani": "West India",
    "Konkani": "West India",
    "English": "International",
    "Japanese": "International",
    "Korean": "International",
    "Spanish": "International",
}

INDIAN_LANGUAGES = set(LANGUAGE_REGION_MAP.keys()) - {"English", "Japanese", "Korean", "Spanish"}

FESTIVAL_QUERIES: dict[str, dict[str, str]] = {
    "diwali": {"label": "Diwali Lights & Celebration", "term": "Diwali Bollywood", "lang": "Hindi", "mood": "Euphoric"},
    "holi": {"label": "Holi Rang & Bhangra Beats", "term": "Holi Bollywood", "lang": "Hindi", "mood": "Euphoric"},
    "monsoon": {"label": "Monsoon Chai & Rain Acoustic", "term": "Monsoon Hindi", "lang": "Hindi", "mood": "Chill"},
    "bihu": {"label": "Bihu & Northeast Indie Folk", "term": "Assamese Bihu", "lang": "Assamese", "mood": "Euphoric"},
    "pujo": {"label": "Durga Puja & Bengali Pujo", "term": "Bengali Puja", "lang": "Bengali", "mood": "Nostalgic"},
    "navratri": {"label": "Navratri Garba & Dandiya", "term": "Navratri Garba", "lang": "Gujarati", "mood": "Euphoric"},
    "onam_pongal": {"label": "Onam & Pongal South Harvest", "term": "Onam Malayalam", "lang": "Malayalam", "mood": "Euphoric"},
    "sangeet": {"label": "Indian Wedding & Sangeet", "term": "Bollywood Sangeet", "lang": "Punjabi", "mood": "Euphoric"},
}


def infer_decade(year: int) -> str:
    if year < 1950:
        return "1940s"
    return f"{(year // 10) * 10}s"


def infer_highlight_start(duration_sec: int, is_preview: bool) -> int:
    if is_preview or duration_sec <= 35:
        return 0
    return max(12, min(60, int(duration_sec * 0.25)))


def infer_mood(raw_mood: str | None, genre: str, tags: list[str], title: str, is_classic: bool) -> str:
    if raw_mood:
        for canonical, keys in MOOD_KEYWORDS.items():
            if raw_mood.strip().lower() == canonical.lower() or any(k in raw_mood.lower() for k in keys):
                return canonical
    haystack = " ".join([genre, title, *tags]).lower()
    for canonical, keys in MOOD_KEYWORDS.items():
        if any(k in haystack for k in keys):
            return canonical
    if is_classic:
        return "Nostalgic"
    if any(g in genre.lower() for g in ("electronic", "dance", "edm", "bhangra", "punjabi")):
        return "Euphoric"
    if any(g in genre.lower() for g in ("jazz", "classical", "ambient", "instrumental", "carnatic", "hindustani", "bhajan")):
        return "Focus"
    if any(g in genre.lower() for g in ("hip-hop", "rap", "rock", "dubstep")):
        return "Fiery"
    if "bollywood" in genre.lower() or "indian" in genre.lower():
        return "Romantic"
    return "Chill"


def infer_indian_language(text: str, genre: str = "", default_lang: str = "English") -> str:
    if re.search(r"[\u0980-\u09ff]", text):
        return "Bengali"
    if re.search(r"[\u0b80-\u0bff]", text):
        return "Tamil"
    if re.search(r"[\u0c00-\u0c7f]", text):
        return "Telugu"
    if re.search(r"[\u0d00-\u0d7f]", text):
        return "Malayalam"
    if re.search(r"[\u0c80-\u0cff]", text):
        return "Kannada"
    if re.search(r"[\u0a00-\u0a7f]", text):
        return "Punjabi"
    if re.search(r"[\u0900-\u097f]", text):
        return "Hindi"
    if re.search(r"[\u3040-\u30ff\u4e00-\u9faf]", text):
        return "Japanese"
    if re.search(r"[\uac00-\ud7af]", text):
        return "Korean"

    lowered = f"{text} {genre}".lower()
    if any(w in lowered for w in ("assamese", "zubeen", "bihu", "shankuraj", "papon assam")):
        return "Assamese"
    if any(w in lowered for w in ("bhojpuri", "pawan singh", "manoj tiwari", "khesari", "lollypop lagelu")):
        return "Bhojpuri"
    if any(w in lowered for w in ("rajasthani", "mame khan", "manganiyar", "ghoomar")):
        return "Rajasthani"
    if any(w in lowered for w in ("gujarati", "garba", "aditya gadhvi", "falguni pathak")):
        return "Gujarati"
    if any(w in lowered for w in ("haryanvi", "masoom sharma", "sapna choudhary")):
        return "Haryanvi"
    if any(w in lowered for w in ("odia", "sambalpuri", "humane sagar", "sona mohapatra")):
        return "Odia"
    if any(w in lowered for w in ("bengali", "bangla", "rabindra", "anupam roy", "fossils", "hemanta", "pujo")):
        return "Bengali"
    if any(w in lowered for w in ("marathi", "ajay-atul", "gulabi sadi", "sanju rathod", "zingaat", "sairat")):
        return "Marathi"
    if any(w in lowered for w in ("malayalam", "sushin shyam", "aavesham", "manjummel", "hesham", "thaikkudam")):
        return "Malayalam"
    if any(w in lowered for w in ("kannada", "kantara", "kgf", "sanjith hegde", "raghu dixit")):
        return "Kannada"
    if any(w in lowered for w in ("tamil", "anirudh", "ilaiyaraaja", "kollywood", "katchi sera", "jailer")):
        return "Tamil"
    if any(w in lowered for w in ("telugu", "tollywood", "thaman", "devi sri prasad", "rrr", "pushpa", "sid sriram")):
        return "Telugu"
    if any(w in lowered for w in ("punjabi", "diljit", "karan aujla", "ap dhillon", "arjan dhillon", "bhangra", "shubh")):
        return "Punjabi"
    if any(w in lowered for w in ("bollywood", "hindi", "arijit", "shreya ghoshal", "kishore kumar", "lata mangeshkar", "a.r. rahman", "anuv jain", "prateek kuhad", "seedhe maut", "indian pop", "indipop", "indian indie", "bhajan", "hindustani", "sufi")):
        return "Hindi"
    return default_lang


def infer_indian_genre(raw_genre: str, text: str, language: str) -> str:
    lowered = f"{raw_genre} {text}".lower()
    if any(w in lowered for w in ("indie", "anuv jain", "prateek kuhad", "when chai met toast", "local train", "lifafa", "shankuraj", "hanumankind", "seedhe maut", "taba chake")):
        if any(w in lowered for w in ("rap", "hip-hop", "hip hop", "hanumankind", "seedhe maut", "divine", "raftaar")):
            return "Indian Hip-Hop"
        return "Indian Indie"
    if any(w in lowered for w in ("sufi", "qawwali", "ghazal", "bhajan", "classical", "sitar", "carnatic", "hindustani")):
        return "Sufi & Classical"
    if language == "Punjabi" or "punjabi" in lowered or "bhangra" in lowered:
        return "Punjabi"
    if "bollywood" in lowered or (language == "Hindi" and raw_genre.lower() in ("indian", "soundtrack", "pop", "indian pop")):
        return "Bollywood"
    if language in ("Tamil", "Telugu", "Malayalam", "Kannada", "Bengali", "Marathi", "Assamese", "Bhojpuri", "Gujarati", "Rajasthani", "Haryanvi", "Odia"):
        return f"{language} Regional"
    if raw_genre.lower() in ("indian", "indian pop"):
        return "Bollywood"
    return raw_genre or "Indie"


def build_moments(title: str, artist: str, mood: str, decade: str, genre: str, region: str, duration_sec: int, description: str = "") -> list[dict[str, Any]]:
    step = max(5, min(25, duration_sec // 5))
    clean_desc = " ".join((description or "").split())
    note_snippet = clean_desc[:100] + ("..." if len(clean_desc) > 100 else "") if clean_desc else f"{decade} {genre} sound from {region} by {artist}"
    return [
        {"time_sec": 0, "line": f"{title} • {artist} ({mood} {genre})", "mood_note": "Intro"},
        {"time_sec": step, "line": note_snippet, "mood_note": "Highlight"},
        {"time_sec": step * 2, "line": f"{decade} • {region}", "mood_note": "Origin"},
    ]


def parse_timestamped_lyrics(text: str) -> list[dict[str, Any]]:
    """Parse genuine LRC ([mm:ss.xx]) or artist timestamped lines (0:15 ...) when legitimately present."""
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
                parsed.append({"time_sec": sec, "line": body[:140], "mood_note": "Lyric"})
    if len(parsed) >= 3:
        return parsed[:40]
    for m in ts_pattern.finditer(text):
        sec = int(m.group(1)) * 60 + int(m.group(2))
        body = m.group(3).strip()
        if body and len(body) > 4:
            parsed.append({"time_sec": sec, "line": body[:140], "mood_note": "Cue"})
    return parsed[:40] if len(parsed) >= 3 else []


class MusicCatalogService:
    def __init__(
        self,
        jamendo_client_id: str = "",
        youtube_api_key: str = "",
        musixmatch_api_key: str = "",
        lastfm_api_key: str = "",
        theaudiodb_api_key: str = "",
        ticketmaster_api_key: str = "",
        provider_timeout_sec: float = 12.0,
    ):
        self.jamendo_client_id = jamendo_client_id.strip()
        self.youtube_api_key = youtube_api_key.strip()
        self.musixmatch_api_key = musixmatch_api_key.strip()
        self.lastfm_api_key = lastfm_api_key.strip()
        self.theaudiodb_api_key = theaudiodb_api_key.strip()
        self.ticketmaster_api_key = ticketmaster_api_key.strip()

        self.http = ResilientHttpClient(timeout_sec=provider_timeout_sec)
        self._client = self.http._client
        self._itunes_sem = asyncio.Semaphore(3)
        self._archive_sem = asyncio.Semaphore(3)

        self.lyrics = LyricsCoordinator(self.http, musixmatch_api_key=self.musixmatch_api_key)
        self.enrichment = ArtistEnrichmentCoordinator(
            self.http,
            theaudiodb_key=self.theaudiodb_api_key,
            lastfm_key=self.lastfm_api_key,
        )
        self.radio_events = RadioEventsCoordinator(
            self.http,
            ticketmaster_api_key=self.ticketmaster_api_key,
        )

    async def close(self) -> None:
        await self.http.close()

    def get_provider_status(self) -> dict[str, Any]:
        breaker_snapshot = self.http.breaker.snapshot()
        return {
            "cache_entries": len(self.http.cache),
            "circuits": breaker_snapshot,
            "providers": [
                {"id": "itunes", "name": "Apple iTunes Search & Top Songs RSS", "category": "discovery", "auth": "none", "enabled": True, "playback": "30s_preview", "rate_limit": "4 req/s"},
                {"id": "audius", "name": "Audius Open Audio", "category": "streaming", "auth": "none", "enabled": True, "playback": "full_song", "rate_limit": "8 req/s"},
                {"id": "internet_archive", "name": "Internet Archive Open Audio", "category": "streaming", "auth": "none", "enabled": True, "playback": "full_song", "rate_limit": "4 req/s"},
                {"id": "radio_browser", "name": "Radio Browser Open Directory", "category": "live_radio", "auth": "none", "enabled": True, "playback": "live_https_stream", "rate_limit": "5 req/s"},
                {"id": "lrclib", "name": "LRCLIB Open Synced Lyrics", "category": "lyrics", "auth": "none", "enabled": True, "playback": "metadata_lrc", "rate_limit": "5 req/s"},
                {"id": "lyrics_ovh", "name": "Lyrics.ovh Plain Lyrics", "category": "lyrics", "auth": "none", "enabled": True, "playback": "metadata_plain", "rate_limit": "4 req/s"},
                {"id": "musicbrainz", "name": "MusicBrainz WS/2", "category": "metadata", "auth": "none (User-Agent)", "enabled": True, "playback": "metadata_only", "rate_limit": "1 req/1.15s"},
                {"id": "listenbrainz", "name": "ListenBrainz + Cover Art Archive", "category": "charts_artwork", "auth": "none", "enabled": True, "playback": "metadata_artwork", "rate_limit": "4 req/s"},
                {"id": "theaudiodb", "name": "TheAudioDB Artist Info", "category": "artist_enrichment", "auth": "test_key_123" if not self.theaudiodb_api_key else "apiKey", "enabled": True, "playback": "metadata_artwork", "rate_limit": "2 req/s"},
                {"id": "lineup_atlas", "name": "Lineup Atlas Concerts & Festivals", "category": "events", "auth": "none (proxied)", "enabled": True, "playback": "events_only", "rate_limit": "3 req/s"},
                {"id": "youtube", "name": "YouTube Data API v3", "category": "charts_embed", "auth": "apiKey", "enabled": bool(self.youtube_api_key), "playback": "official_embed", "rate_limit": "10k units/day"},
                {"id": "jamendo", "name": "Jamendo Creative Commons", "category": "streaming", "auth": "client_id", "enabled": bool(self.jamendo_client_id), "playback": "full_song_cc", "rate_limit": "5 req/s"},
                {"id": "musixmatch", "name": "Musixmatch Licensed Lyrics", "category": "lyrics", "auth": "apiKey", "enabled": bool(self.musixmatch_api_key), "playback": "licensed_lrc", "rate_limit": "2k req/day"},
                {"id": "lastfm", "name": "Last.fm Similar Artists & Tags", "category": "recommendations", "auth": "apiKey", "enabled": bool(self.lastfm_api_key), "playback": "metadata_similarity", "rate_limit": "4 req/s"},
                {"id": "ticketmaster", "name": "Ticketmaster Discovery Events", "category": "events", "auth": "apiKey", "enabled": bool(self.ticketmaster_api_key), "playback": "events_only", "rate_limit": "5k req/day"},
            ],
        }

    def _normalize_audius_track(
        self, raw: dict[str, Any], force_indian: bool = False, state_hint: str = "", category_tags: list[str] | None = None
    ) -> dict[str, Any] | None:
        tid = str(raw.get("id") or "")
        title = (raw.get("title") or "").strip()
        user = raw.get("user") or {}
        artist = (user.get("name") or user.get("handle") or "Independent Artist").strip()
        duration_sec = int(raw.get("duration") or 0)
        if not tid or not title or duration_sec < 45:
            return None

        raw_genre = (raw.get("genre") or "Electronic").strip()
        raw_tags = raw.get("tags") or ""
        tags = [t.strip() for t in raw_tags.split(",") if t.strip()][:6] if isinstance(raw_tags, str) else []
        release_str = raw.get("release_date") or raw.get("created_at") or "2024-01-01"
        year = 2024
        try:
            year = int(str(release_str)[:4])
            if year < 1920 or year > datetime.now().year + 1:
                year = 2024
        except Exception:
            year = 2024
        decade = infer_decade(year)
        is_classic = year < 2010

        haystack = f"{title} {artist} {' '.join(tags)} {raw.get('description') or ''} {user.get('location') or ''}"
        language = infer_indian_language(haystack, raw_genre, default_lang="Hindi" if force_indian else "English")
        is_indian = force_indian or language in INDIAN_LANGUAGES or any(
            k in haystack.lower() for k in ("india", "mumbai", "delhi", "bengaluru", "chennai", "guwahati", "kolkata", "punjab", "bollywood", "desi", "bhojpuri", "sufi")
        )
        if is_indian and language == "English" and any(k in haystack.lower() for k in ("bollywood", "desi", "hindi")):
            language = "Hindi"
        region = LANGUAGE_REGION_MAP.get(language, "Pan-India" if is_indian else "International")
        genre = infer_indian_genre(raw_genre, haystack, language) if is_indian else raw_genre
        mood = infer_mood(raw.get("mood"), genre, tags, title, is_classic)

        artwork_obj = raw.get("artwork") or {}
        artwork_url = ""
        if isinstance(artwork_obj, dict):
            artwork_url = artwork_obj.get("480x480") or artwork_obj.get("1000x1000") or artwork_obj.get("150x150") or ""

        permalink = raw.get("permalink") or ""
        attribution_url = f"https://audius.co{permalink}" if permalink else f"https://audius.co/tracks/{tid}"
        play_count = float(raw.get("play_count") or 0)
        fav_count = float(raw.get("favorite_count") or 0)
        trending_score = min(100.0, (play_count ** 0.35) + (fav_count ** 0.45) + (26.0 if is_indian else 16.0))
        cat_tags = list(category_tags or [])
        if is_indian:
            cat_tags.append("emerging_indie")
            if year >= 2024:
                cat_tags.append("new_release")
        else:
            cat_tags.append("international")

        stream = f"https://api.audius.co/v1/tracks/{tid}/stream"
        artist_synced = parse_timestamped_lyrics(raw.get("description") or "")
        return {
            "id": f"audius:{tid}",
            "external_source": "audius",
            "external_id": tid,
            "title": title,
            "artist": artist,
            "album": raw.get("album") or "Audius Open Audio",
            "genre": genre,
            "mood": mood,
            "language": language,
            "region": region,
            "state": state_hint,
            "is_indian": is_indian,
            "chart_rank": None,
            "chart_source": "Audius Open Audio (Full Song)",
            "category_tags": list(dict.fromkeys(cat_tags)),
            "decade": decade,
            "release_year": year,
            "duration_sec": duration_sec,
            "highlight_start_sec": infer_highlight_start(duration_sec, False),
            "stream_url": stream,
            "full_song_url": stream,
            "youtube_video_id": None,
            "is_preview": False,
            "artwork_url": artwork_url,
            "license_note": "Full Song • Audius Open Audio",
            "attribution_url": attribution_url,
            "tags": tags or [genre, mood, language],
            "lyrics_moments": build_moments(title, artist, mood, decade, genre, region, duration_sec, raw.get("description") or ""),
            "lyrics_licensed": bool(artist_synced),
            "synced_lyrics": artist_synced,
            "trending_score": round(trending_score, 2),
            "is_classic": is_classic,
        }

    async def fetch_archive_tracks(
        self,
        query: str,
        *,
        language_hint: str = "Hindi",
        state_hint: str = "",
        is_classic: bool = True,
        category_tags: list[str] | None = None,
        limit: int = 8,
    ) -> list[dict[str, Any]]:
        """Fetch authorized full-length public-domain / CC MP3s from Internet Archive."""
        try:
            async with self._archive_sem:
                r = await self._client.get(
                    "https://archive.org/advancedsearch.php",
                    params={
                        "q": f"(collection:audio_music OR collection:78rpm OR collection:opensource_audio) AND ({query})",
                        "fl[]": ["identifier", "title", "creator", "year", "downloads"],
                        "sort[]": "downloads desc",
                        "rows": min(limit, 8),
                        "output": "json",
                    },
                )
            r.raise_for_status()
            docs = r.json().get("response", {}).get("docs") or []
            out: list[dict[str, Any]] = []
            for doc in docs[:limit]:
                ident = doc.get("identifier")
                if not ident:
                    continue
                try:
                    meta_r = await self._client.get(f"https://archive.org/metadata/{ident}/files", timeout=8.0)
                    files = meta_r.json().get("result") or []
                except Exception:
                    continue
                mp3 = next((f for f in files if str(f.get("name", "")).lower().endswith(".mp3")), None)
                if not mp3:
                    continue
                fname = mp3["name"]
                dur = 180
                try:
                    if mp3.get("length"):
                        raw_len = str(mp3["length"])
                        if ":" in raw_len:
                            parts = [int(float(x)) for x in raw_len.split(":")]
                            dur = parts[0] * 60 + parts[1] if len(parts) == 2 else int(float(raw_len))
                        else:
                            dur = int(float(raw_len))
                except Exception:
                    dur = 180
                if dur < 45:
                    continue

                title = str(doc.get("title") or mp3.get("title") or fname.replace(".mp3", "")).strip()
                artist = str(doc.get("creator") or mp3.get("artist") or "Indian Heritage Archive").strip()
                year_raw = str(doc.get("year") or "1975")[:4]
                year = int(year_raw) if year_raw.isdigit() else 1975
                decade = infer_decade(year)
                lang = infer_indian_language(f"{title} {artist} {query}", "", default_lang=language_hint)
                region = LANGUAGE_REGION_MAP.get(lang, "Pan-India")
                genre = infer_indian_genre("Classical & Folk", f"{title} {artist}", lang)
                mood = infer_mood(None, genre, [query], title, is_classic)
                stream = f"https://archive.org/download/{ident}/{quote(fname)}"
                cats = list(category_tags or ["full_song", "indian_classic" if is_classic else "regional_india"])

                out.append(
                    {
                        "id": f"archive:{ident}:{fname[:24]}",
                        "external_source": "internet_archive",
                        "external_id": ident,
                        "title": title[:90],
                        "artist": artist[:60],
                        "album": "Internet Archive Open Music",
                        "genre": genre,
                        "mood": mood,
                        "language": lang,
                        "region": region,
                        "state": state_hint,
                        "is_indian": True,
                        "chart_rank": None,
                        "chart_source": "Internet Archive Open Audio (Full Song)",
                        "category_tags": list(dict.fromkeys(cats)),
                        "decade": decade,
                        "release_year": year,
                        "duration_sec": dur,
                        "highlight_start_sec": infer_highlight_start(dur, False),
                        "stream_url": stream,
                        "full_song_url": stream,
                        "youtube_video_id": None,
                        "is_preview": False,
                        "artwork_url": f"https://archive.org/services/img/{ident}",
                        "license_note": "Full Song • Internet Archive Open Audio",
                        "attribution_url": f"https://archive.org/details/{ident}",
                        "tags": [genre, lang, decade, "Full Song"],
                        "lyrics_moments": build_moments(title, artist, mood, decade, genre, region, dur),
                        "lyrics_licensed": False,
                        "synced_lyrics": [],
                        "trending_score": 76.0,
                        "is_classic": is_classic or year < 2010,
                    }
                )
            return out
        except Exception as exc:
            logger.warning("Internet Archive fetch failed for %s: %s", query, exc)
            return []

    def _normalize_itunes_track(
        self,
        raw: dict[str, Any],
        *,
        language_hint: str | None = None,
        state_hint: str = "",
        is_indian_hint: bool | None = None,
        category_tags: list[str] | None = None,
        chart_rank: int | None = None,
        chart_source: str = "",
        country: str = "in",
    ) -> dict[str, Any] | None:
        tid = raw.get("trackId")
        preview_url = (raw.get("previewUrl") or "").strip()
        title = (raw.get("trackName") or "").strip()
        artist = (raw.get("artistName") or "").strip()
        if not tid or not preview_url or not title or not artist:
            return None

        raw_genre = (raw.get("primaryGenreName") or "Pop").strip()
        release_str = raw.get("releaseDate") or "2020-01-01"
        year = 2020
        try:
            year = int(str(release_str)[:4])
        except Exception:
            year = 2020
        decade = infer_decade(year)
        is_classic = year < 2010

        haystack = f"{title} {artist} {raw.get('collectionName') or ''} {raw_genre}"
        language = infer_indian_language(haystack, raw_genre, default_lang=language_hint or ("Hindi" if country == "in" else "English"))
        is_indian = (
            is_indian_hint
            if is_indian_hint is not None
            else (language in INDIAN_LANGUAGES or country.lower() == "in")
        )
        if not is_indian and language in INDIAN_LANGUAGES:
            is_indian = True

        region = LANGUAGE_REGION_MAP.get(language, "Pan-India" if is_indian else "International")
        genre = infer_indian_genre(raw_genre, haystack, language) if is_indian else raw_genre
        mood = infer_mood(None, genre, [], title, is_classic)
        artwork = (raw.get("artworkUrl100") or "").replace("100x100bb", "600x600bb")
        duration_sec = 30

        cats = list(category_tags or [])
        if is_classic and "indian_classic" not in cats and is_indian:
            cats.append("indian_classic")
        if year >= 2024 and "new_release" not in cats:
            cats.append("new_release")
        if not is_indian and "international" not in cats:
            cats.append("international")

        base_score = 78.0 if is_indian else 62.0
        if chart_rank is not None:
            base_score = max(72.0, 100.0 - chart_rank * 0.7)
        elif is_classic:
            base_score = 72.0 if is_indian else 58.0

        return {
            "id": f"itunes:{tid}",
            "external_source": "itunes",
            "external_id": str(tid),
            "title": title,
            "artist": artist,
            "album": (raw.get("collectionName") or "Single").strip(),
            "genre": genre,
            "mood": mood,
            "language": language,
            "region": region,
            "state": state_hint,
            "is_indian": is_indian,
            "chart_rank": chart_rank,
            "chart_source": chart_source or ("Apple iTunes India" if is_indian else "Apple iTunes"),
            "category_tags": list(dict.fromkeys(cats)),
            "decade": decade,
            "release_year": year,
            "duration_sec": duration_sec,
            "highlight_start_sec": 0,
            "stream_url": preview_url,
            "full_song_url": None,
            "youtube_video_id": None,
            "is_preview": True,
            "artwork_url": artwork,
            "license_note": "30s Official Highlight • Apple iTunes India",
            "attribution_url": raw.get("trackViewUrl") or "https://music.apple.com/in",
            "tags": list(dict.fromkeys([genre, mood, language, region, decade])),
            "lyrics_moments": build_moments(title, artist, mood, decade, genre, region, duration_sec),
            "lyrics_licensed": False,
            "synced_lyrics": [],
            "trending_score": round(base_score, 2),
            "is_classic": is_classic,
        }

    async def fetch_india_live_top_chart(self, limit: int = 35) -> list[dict[str, Any]]:
        try:
            r = await self._client.get(f"https://itunes.apple.com/in/rss/topsongs/limit={limit}/json")
            r.raise_for_status()
            entries = r.json().get("feed", {}).get("entry") or []
            out: list[dict[str, Any]] = []
            for rank, entry in enumerate(entries, start=1):
                tid = ((entry.get("id") or {}).get("attributes") or {}).get("im:id")
                title = (entry.get("im:name") or {}).get("label") or ""
                artist = (entry.get("im:artist") or {}).get("label") or ""
                raw_genre = ((entry.get("category") or {}).get("attributes") or {}).get("label") or "Bollywood"
                release_str = (entry.get("im:releaseDate") or {}).get("label") or "2025-01-01"
                album = (((entry.get("im:collection") or {}).get("im:name")) or {}).get("label") or ""
                images = entry.get("im:image") or []
                artwork = images[-1].get("label", "") if images else ""
                if artwork:
                    artwork = re.sub(r"\d+x\d+bb", "600x600bb", artwork)
                links = entry.get("link") or []
                preview_url = ""
                track_url = "https://music.apple.com/in"
                for lk in links:
                    attrs = lk.get("attributes") or {}
                    if attrs.get("rel") == "enclosure" and attrs.get("href"):
                        preview_url = attrs["href"]
                    elif attrs.get("rel") == "alternate" and attrs.get("href"):
                        track_url = attrs["href"]
                if not tid or not preview_url or not title:
                    continue

                year = int(str(release_str)[:4]) if str(release_str)[:4].isdigit() else 2025
                decade = infer_decade(year)
                is_classic = year < 2010
                haystack = f"{title} {artist} {album} {raw_genre}"
                language = infer_indian_language(haystack, raw_genre, default_lang="Hindi")
                is_indian = True
                region = LANGUAGE_REGION_MAP.get(language, "Pan-India")
                genre = infer_indian_genre(raw_genre, haystack, language)
                mood = infer_mood(None, genre, [], title, is_classic)
                cats = ["trending_india"]
                if rank <= 12:
                    cats.append("reels_trending")
                elif rank <= 24:
                    cats.append("reels_rising")
                else:
                    cats.append("reels_viral")
                if year >= 2024:
                    cats.append("new_release")

                out.append(
                    {
                        "id": f"itunes:{tid}",
                        "external_source": "itunes_india_rss",
                        "external_id": str(tid),
                        "title": title,
                        "artist": artist,
                        "album": album,
                        "genre": genre,
                        "mood": mood,
                        "language": language,
                        "region": region,
                        "state": "",
                        "is_indian": is_indian,
                        "chart_rank": rank,
                        "chart_source": "Apple iTunes India Top Songs (Live RSS)",
                        "category_tags": cats,
                        "decade": decade,
                        "release_year": year,
                        "duration_sec": 30,
                        "highlight_start_sec": 0,
                        "stream_url": preview_url,
                        "full_song_url": None,
                        "youtube_video_id": None,
                        "is_preview": True,
                        "artwork_url": artwork,
                        "license_note": "30s Official Highlight • Apple iTunes India",
                        "attribution_url": track_url,
                        "tags": list(dict.fromkeys([f"India #{rank}", genre, language, mood])),
                        "lyrics_moments": build_moments(title, artist, mood, decade, genre, region, 30),
                        "lyrics_licensed": False,
                        "synced_lyrics": [],
                        "trending_score": round(max(70.0, 102.0 - rank * 0.75), 2),
                        "is_classic": is_classic,
                    }
                )
            return out
        except Exception as exc:
            logger.warning("Apple India Top Songs RSS fetch failed: %s", exc)
            return []

    async def fetch_youtube_india_trending(self, limit: int = 12) -> tuple[list[dict[str, Any]], str]:
        if not self.youtube_api_key:
            return [], "unconfigured"
        try:
            r = await self._client.get(
                "https://www.googleapis.com/youtube/v3/videos",
                params={
                    "part": "snippet,statistics",
                    "chart": "mostPopular",
                    "regionCode": "IN",
                    "videoCategoryId": "10",
                    "maxResults": limit,
                    "key": self.youtube_api_key,
                },
            )
            r.raise_for_status()
            items = r.json().get("items") or []
            resolved: list[dict[str, Any]] = []
            for rank, item in enumerate(items, start=1):
                vid = item.get("id")
                snippet = item.get("snippet") or {}
                raw_title = snippet.get("title") or ""
                clean_q = re.sub(r"\(.*?\)|\[.*?\]|official|video|song|lyrical|4k|hd", "", raw_title, flags=re.I).strip()
                if not clean_q:
                    continue
                matches = await self.fetch_itunes_search(
                    clean_q,
                    country="in",
                    limit=1,
                    category_tags=["youtube_india_live", "trending_india", "reels_trending"],
                    chart_rank=rank,
                    chart_source="YouTube Data API v3 India Music Most Popular",
                )
                if matches:
                    m = matches[0]
                    m["youtube_video_id"] = vid
                    m["is_preview"] = False
                    m["license_note"] = "Full Official Playback • YouTube Embed + iTunes Highlight"
                    resolved.append(m)
            return resolved, "youtube_api_live"
        except Exception as exc:
            logger.warning("YouTube India API fetch failed: %s", exc)
            return [], "error"

    async def fetch_audius_trending(self, genre: str | None = None, limit: int = 12) -> list[dict[str, Any]]:
        try:
            params: dict[str, Any] = {"limit": limit}
            if genre and genre.lower() not in ("all", "classics", "international"):
                params["genre"] = genre
            r = await self._client.get("https://api.audius.co/v1/tracks/trending", params=params)
            r.raise_for_status()
            items = r.json().get("data") or []
            return [t for item in items if (t := self._normalize_audius_track(item)) is not None]
        except Exception as exc:
            logger.warning("Audius trending fetch failed: %s", exc)
            return []

    async def fetch_audius_search(
        self, query: str, limit: int = 10, force_indian: bool = False, state_hint: str = "", category_tags: list[str] | None = None
    ) -> list[dict[str, Any]]:
        try:
            r = await self._client.get("https://api.audius.co/v1/tracks/search", params={"query": query, "limit": limit})
            r.raise_for_status()
            items = r.json().get("data") or []
            return [
                t
                for item in items
                if (t := self._normalize_audius_track(item, force_indian=force_indian, state_hint=state_hint, category_tags=category_tags))
                is not None
            ]
        except Exception as exc:
            logger.warning("Audius search failed for %s: %s", query, exc)
            return []

    async def fetch_itunes_search(
        self,
        term: str,
        country: str = "in",
        limit: int = 10,
        language_hint: str | None = None,
        state_hint: str = "",
        is_indian_hint: bool | None = None,
        category_tags: list[str] | None = None,
        chart_rank: int | None = None,
        chart_source: str = "",
    ) -> list[dict[str, Any]]:
        try:
            async with self._itunes_sem:
                r = await self._client.get(
                    "https://itunes.apple.com/search",
                    params={"term": term, "media": "music", "entity": "song", "country": country, "limit": limit},
                )
                await asyncio.sleep(0.22)
                if r.status_code == 200 and not r.text.strip():
                    await asyncio.sleep(0.45)
                    r = await self._client.get(
                        "https://itunes.apple.com/search",
                        params={"term": term, "media": "music", "entity": "song", "country": country, "limit": limit},
                    )
            r.raise_for_status()
            items = r.json().get("results") or []
            return [
                t
                for item in items
                if (
                    t := self._normalize_itunes_track(
                        item,
                        language_hint=language_hint,
                        state_hint=state_hint,
                        is_indian_hint=is_indian_hint,
                        category_tags=category_tags,
                        chart_rank=chart_rank,
                        chart_source=chart_source,
                        country=country,
                    )
                )
                is not None
            ]
        except Exception as exc:
            logger.warning("iTunes search failed for %s: %s", term, exc)
            return []

    async def fetch_jamendo_tracks(self, query: str = "", limit: int = 8) -> list[dict[str, Any]]:
        if not self.jamendo_client_id:
            return []
        try:
            params: dict[str, Any] = {
                "client_id": self.jamendo_client_id,
                "format": "json",
                "limit": limit,
                "audioformat": "mp32",
                "include": "musicinfo",
            }
            if query:
                params["search"] = query
            r = await self._client.get("https://api.jamendo.com/v3.0/tracks/", params=params)
            r.raise_for_status()
            out: list[dict[str, Any]] = []
            for item in r.json().get("results") or []:
                audio = item.get("audio") or ""
                if not audio:
                    continue
                year = int(str(item.get("releasedate") or "2020")[:4] or 2020)
                decade = infer_decade(year)
                tags = (item.get("musicinfo") or {}).get("tags", {}).get("genres") or ["Indie"]
                genre = tags[0].title() if tags else "Indie"
                mood = infer_mood(None, genre, tags, item.get("name", ""), year < 2010)
                dur = int(item.get("duration") or 180)
                out.append(
                    {
                        "id": f"jamendo:{item['id']}",
                        "external_source": "jamendo",
                        "external_id": str(item["id"]),
                        "title": item.get("name", "Untitled"),
                        "artist": item.get("artist_name", "Jamendo Artist"),
                        "album": item.get("album_name", "Creative Commons"),
                        "genre": genre,
                        "mood": mood,
                        "language": "English",
                        "region": "International",
                        "state": "",
                        "is_indian": False,
                        "chart_rank": None,
                        "chart_source": "Jamendo Creative Commons (Full Song)",
                        "category_tags": ["international"],
                        "decade": decade,
                        "release_year": year,
                        "duration_sec": dur,
                        "highlight_start_sec": infer_highlight_start(dur, False),
                        "stream_url": audio,
                        "full_song_url": audio,
                        "youtube_video_id": None,
                        "is_preview": False,
                        "artwork_url": item.get("album_image") or item.get("image") or "",
                        "license_note": "Full Song • Jamendo Creative Commons",
                        "attribution_url": item.get("shareurl") or "https://www.jamendo.com",
                        "tags": tags[:5],
                        "lyrics_moments": build_moments(item.get("name", ""), item.get("artist_name", ""), mood, decade, genre, "International", dur),
                        "trending_score": 60.0,
                        "is_classic": year < 2010,
                    }
                )
            return out
        except Exception as exc:
            logger.warning("Jamendo fetch failed: %s", exc)
            return []

    async def bootstrap_catalog(self) -> list[dict[str, Any]]:
        """Bootstrap full-song open audio (Audius + Internet Archive) alongside live Apple India charts & regional hits."""
        yt_tracks, _ = await self.fetch_youtube_india_trending(limit=8)
        results = await asyncio.gather(
            self.fetch_india_live_top_chart(limit=35),
            # Full-length authorized Indian & regional tracks (Audius Open Audio & Internet Archive)
            self.fetch_audius_search("hindi", limit=8, force_indian=True, category_tags=["full_song"]),
            self.fetch_audius_search("punjabi", limit=8, force_indian=True, category_tags=["full_song"]),
            self.fetch_audius_search("bollywood", limit=8, force_indian=True, category_tags=["full_song"]),
            self.fetch_audius_search("tamil", limit=6, force_indian=True, category_tags=["full_song", "regional_india"]),
            self.fetch_audius_search("bhojpuri", limit=6, force_indian=True, category_tags=["full_song", "regional_india"]),
            self.fetch_audius_search("sufi", limit=6, force_indian=True, category_tags=["full_song"]),
            self.fetch_audius_search("indian indie", limit=8, force_indian=True, category_tags=["full_song", "emerging_indie"]),
            self.fetch_archive_tracks("hindustani OR sitar OR ghazal OR bhajan", language_hint="Hindi", is_classic=True, limit=6),
            # Regional highlights via Apple iTunes India
            self.fetch_itunes_search("Diljit Dosanjh", country="in", limit=5, language_hint="Punjabi", state_hint="Punjab", is_indian_hint=True, category_tags=["trending_india"]),
            self.fetch_itunes_search("Zubeen Garg", country="in", limit=5, language_hint="Assamese", state_hint="Assam", is_indian_hint=True, category_tags=["regional_india"]),
            self.fetch_itunes_search("Anupam Roy", country="in", limit=5, language_hint="Bengali", state_hint="West Bengal", is_indian_hint=True, category_tags=["regional_india"]),
            self.fetch_itunes_search("Anirudh Ravichander", country="in", limit=5, language_hint="Tamil", state_hint="Tamil Nadu", is_indian_hint=True, category_tags=["regional_india"]),
            self.fetch_itunes_search("Sushin Shyam", country="in", limit=5, language_hint="Malayalam", state_hint="Kerala", is_indian_hint=True, category_tags=["regional_india"]),
            self.fetch_itunes_search("Ajay-Atul Marathi", country="in", limit=5, language_hint="Marathi", state_hint="Maharashtra", is_indian_hint=True, category_tags=["regional_india", "reels_trending"]),
            self.fetch_itunes_search("Kishore Kumar", country="in", limit=5, language_hint="Hindi", state_hint="Madhya Pradesh", is_indian_hint=True, category_tags=["indian_classic", "old_is_gold"]),
            self.fetch_itunes_search("AR Rahman 90s", country="in", limit=5, language_hint="Hindi", is_indian_hint=True, category_tags=["indian_classic", "classics_90s_2000s"]),
            self.fetch_itunes_search("Anuv Jain", country="in", limit=5, language_hint="Hindi", is_indian_hint=True, category_tags=["emerging_indie", "reels_rising"]),
            self.fetch_audius_trending(limit=8),
            return_exceptions=True,
        )
        combined: list[dict[str, Any]] = list(yt_tracks)
        for batch in results:
            if isinstance(batch, Exception):
                continue
            combined.extend(batch)
        return deduplicate_canonical_tracks(combined)

    async def fetch_lyrics_bundle(self, title: str, artist: str) -> dict[str, Any] | None:
        return await self.lyrics.fetch_best_lyrics(title, artist)

    async def fetch_licensed_synced_lyrics(self, title: str, artist: str) -> tuple[bool, list[dict[str, Any]]]:
        """Fetch authorized time-synced lyrics only when MUSIXMATCH_API_KEY is configured."""
        res = await self.lyrics.musixmatch.fetch_lyrics(title, artist)
        if res and res.get("lyrics_licensed"):
            return True, res["synced_lyrics"]
        return False, []

    async def fetch_artist_enrichment(self, artist_name: str) -> dict[str, Any]:
        return await self.enrichment.get_artist_profile(artist_name)

    async def fetch_live_radio_stations(self, *, tag: str = "bollywood", country_code: str = "IN", limit: int = 16) -> list[dict[str, Any]]:
        return await self.radio_events.radio.get_stations(tag=tag, country_code=country_code, limit=limit)

    async def fetch_upcoming_events(self, *, country: str = "IN", limit: int = 12) -> list[dict[str, Any]]:
        return await self.radio_events.get_upcoming_events(country=country, limit=limit)

    async def fetch_bollywood_top_played(self, limit: int = 24) -> list[dict[str, Any]]:
        """Fetch top played Bollywood songs across Arijit Singh, Pritam, Shreya Ghoshal, AR Rahman, and current chart hits."""
        queries = [
            ("Bollywood Top Hits", "bollywood_top"),
            ("Arijit Singh", "bollywood_top"),
            ("Pritam Bollywood", "bollywood_top"),
            ("Shreya Ghoshal Bollywood", "bollywood_top"),
        ]
        results = await asyncio.gather(
            *(
                self.fetch_itunes_search(
                    q,
                    country="in",
                    limit=8,
                    language_hint="Hindi",
                    is_indian_hint=True,
                    category_tags=[tag, "trending_india"],
                )
                for q, tag in queries
            ),
            self.fetch_audius_search("bollywood", limit=8, force_indian=True, category_tags=["bollywood_top", "full_song"]),
            return_exceptions=True,
        )
        combined: list[dict[str, Any]] = []
        for batch in results:
            if isinstance(batch, Exception):
                continue
            for idx, t in enumerate(batch):
                t["genre"] = "Bollywood" if "hindi" in t.get("language", "").lower() or "bollywood" in t.get("title", "").lower() else t["genre"]
                t["trending_score"] = max(float(t.get("trending_score", 70.0)), 96.0 - idx * 1.1)
                combined.append(t)
        ranked = sorted(deduplicate_canonical_tracks(combined), key=lambda x: x.get("trending_score", 0), reverse=True)
        return ranked[:limit]

    async def refresh_all_songs(self) -> list[dict[str, Any]]:
        """Periodic song updater fetching fresh Top Played Bollywood, live Trending charts, and Indie/Open-Audio tracks."""
        yt_tracks, _ = await self.fetch_youtube_india_trending(limit=10)
        batches = await asyncio.gather(
            self.fetch_india_live_top_chart(limit=35),
            self.fetch_bollywood_top_played(limit=24),
            self.fetch_audius_trending(limit=12),
            self.fetch_audius_search("indian indie", limit=8, force_indian=True, category_tags=["emerging_indie", "full_song"]),
            self.fetch_itunes_search("Diljit Dosanjh", country="in", limit=6, language_hint="Punjabi", is_indian_hint=True, category_tags=["trending_india"]),
            self.fetch_itunes_search("Anuv Jain", country="in", limit=6, language_hint="Hindi", is_indian_hint=True, category_tags=["emerging_indie"]),
            return_exceptions=True,
        )
        combined: list[dict[str, Any]] = list(yt_tracks)
        for batch in batches:
            if isinstance(batch, Exception):
                continue
            combined.extend(batch)
        return deduplicate_canonical_tracks(combined)

    async def fetch_fresh_discovery_batch(self, seed_idx: int = 0) -> list[dict[str, Any]]:
        """Expand catalog dynamically with diverse Indian regional, indie, classic, and international tracks."""
        waves = [
            [
                ("Sid Sriram Telugu", "in", "Telugu", "Telangana", ["regional_india"]),
                ("Aditya Gadhvi Gujarati", "in", "Gujarati", "Gujarat", ["regional_india"]),
                ("Mame Khan Rajasthani", "in", "Rajasthani", "Rajasthan", ["regional_india"]),
                ("Bhojpuri Pawan Singh", "in", "Bhojpuri", "Bihar", ["regional_india"]),
            ],
            [
                ("When Chai Met Toast", "in", "English", "Kerala", ["emerging_indie"]),
                ("Shankuraj Konwar", "in", "Assamese", "Assam", ["emerging_indie", "regional_india"]),
                ("Fossils Bengali", "in", "Bengali", "West Bengal", ["regional_india"]),
                ("Hanumankind", "in", "English", "Karnataka", ["emerging_indie"]),
            ],
            [
                ("Ilaiyaraaja Tamil", "in", "Tamil", "Tamil Nadu", ["indian_classic"]),
                ("RD Burman", "in", "Hindi", "West Bengal", ["indian_classic"]),
                ("Kumar Sanu 90s", "in", "Hindi", "West Bengal", ["indian_classic"]),
                ("Lucky Ali", "in", "Hindi", "Karnataka", ["indian_classic"]),
            ],
        ]
        chosen = waves[seed_idx % len(waves)]
        coros = [
            self.fetch_itunes_search(term, country=c, limit=6, language_hint=lang, state_hint=st, is_indian_hint=True, category_tags=cats)
            for term, c, lang, st, cats in chosen
        ]
        coros.append(self.fetch_audius_search(["indie lofi", "synthwave", "indian fusion"][seed_idx % 3], limit=6))
        batches = await asyncio.gather(*coros, return_exceptions=True)
        combined: list[dict[str, Any]] = []
        for batch in batches:
            if isinstance(batch, Exception):
                continue
            combined.extend(batch)
        return deduplicate_canonical_tracks(combined)

    async def search_all_sources(self, query: str) -> list[dict[str, Any]]:
        results = await asyncio.gather(
            self.fetch_audius_search(query, limit=10),
            self.fetch_itunes_search(query, country="in", limit=12),
            self.fetch_archive_tracks(query, is_classic=False, limit=4),
            self.fetch_jamendo_tracks(query, limit=4),
            return_exceptions=True,
        )
        combined: list[dict[str, Any]] = []
        for batch in results:
            if isinstance(batch, Exception):
                continue
            combined.extend(batch)
        return deduplicate_canonical_tracks(combined)
