import asyncio
from typing import Any

from app.providers.base import normalize_primary_artist
from app.providers.resilience import ResilientHttpClient


class TheAudioDBAdapter:
    """
    Artist biography, photo, banner, mood & style via TheAudioDB.
    Uses user-configured THEAUDIODB_API_KEY or TheAudioDB's documented public test key ('123').
    """

    provider_id = "theaudiodb"

    def __init__(self, http: ResilientHttpClient, api_key: str = ""):
        self.http = http
        self.api_key = api_key.strip() or "123"
        self.using_demo_key = not bool(api_key.strip())

    async def get_artist(self, artist_name: str) -> dict[str, Any] | None:
        clean = artist_name.split(",")[0].split("&")[0].strip()
        if not clean:
            return None
        ck = f"tadb:artist:{clean.lower()}"
        try:
            data = await self.http.get_json(
                self.provider_id,
                f"https://www.theaudiodb.com/api/v1/json/{self.api_key}/search.php",
                params={"s": clean},
                cache_key=ck,
                cache_ttl_sec=43200.0,
            )
            artists = (data or {}).get("artists") if isinstance(data, dict) else None
            if not artists:
                return None
            a = artists[0]
            return {
                "name": a.get("strArtist") or clean,
                "country": a.get("strCountry") or "",
                "genre": a.get("strGenre") or "",
                "style": a.get("strStyle") or "",
                "mood": a.get("strMood") or "",
                "formed_year": a.get("intFormedYear") or a.get("intBornYear") or "",
                "bio": (a.get("strBiographyEN") or "")[:650],
                "image_url": a.get("strArtistThumb") or a.get("strArtistFanart") or "",
                "banner_url": a.get("strArtistWideThumb") or a.get("strArtistBanner") or "",
                "mbid": a.get("strMusicBrainzID") or "",
                "source": "TheAudioDB",
            }
        except Exception:
            return None


class MusicBrainzAdapter:
    """
    Canonical MBID, artist area/country, disambiguation & genres via MusicBrainz WS/2.
    Enforces strict 1.15s request spacing + descriptive User-Agent via ResilientHttpClient.
    """

    provider_id = "musicbrainz"

    def __init__(self, http: ResilientHttpClient):
        self.http = http

    async def find_artist(self, artist_name: str) -> dict[str, Any] | None:
        clean = normalize_primary_artist(artist_name) or artist_name.strip()
        if not clean:
            return None
        ck = f"mb:artist:{clean.lower()}"
        try:
            data = await self.http.get_json(
                self.provider_id,
                "https://musicbrainz.org/ws/2/artist",
                params={"query": artist_name.split(",")[0].strip(), "fmt": "json", "limit": 1},
                cache_key=ck,
                cache_ttl_sec=86400.0,
                timeout=10.0,
                max_retries=1,
            )
            artists = (data or {}).get("artists") or [] if isinstance(data, dict) else []
            if not artists:
                return None
            a = artists[0]
            return {
                "mbid": a.get("id") or "",
                "name": a.get("name") or clean,
                "country": a.get("country") or "",
                "area": (a.get("area") or {}).get("name") or "",
                "type": a.get("type") or "",
                "tags": [t.get("name") for t in (a.get("tags") or [])[:6] if t.get("name")],
                "source": "MusicBrainz",
            }
        except Exception:
            return None


class ListenBrainzAdapter:
    """Open music charts & Cover Art Archive links via ListenBrainz (no key, CORS=*)."""

    provider_id = "listenbrainz"

    def __init__(self, http: ResilientHttpClient):
        self.http = http

    async def get_sitewide_trending(self, count: int = 12) -> list[dict[str, Any]]:
        ck = f"lb:sitewide:{count}"
        try:
            data = await self.http.get_json(
                self.provider_id,
                "https://api.listenbrainz.org/1/stats/sitewide/recordings",
                params={"count": count, "range": "week"},
                cache_key=ck,
                cache_ttl_sec=3600.0,
            )
            recs = ((data or {}).get("payload") or {}).get("recordings") or []
            out: list[dict[str, Any]] = []
            for rank, r in enumerate(recs, start=1):
                release_mbid = r.get("caa_release_mbid") or r.get("release_mbid") or ""
                caa_id = r.get("caa_id")
                art = f"https://coverartarchive.org/release/{release_mbid}/front-500" if (release_mbid and caa_id) else ""
                out.append(
                    {
                        "rank": rank,
                        "title": r.get("track_name") or "",
                        "artist": r.get("artist_name") or "",
                        "release": r.get("release_name") or "",
                        "recording_mbid": r.get("recording_mbid") or "",
                        "listen_count": int(r.get("listen_count") or 0),
                        "artwork_url": art,
                    }
                )
            return out
        except Exception:
            return []


class LastFmAdapter:
    """Optional Last.fm adapter (LASTFM_API_KEY) for similar artists, similar tracks, and artist tags."""

    provider_id = "lastfm"

    def __init__(self, http: ResilientHttpClient, api_key: str = ""):
        self.http = http
        self.api_key = api_key.strip()

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key)

    async def get_similar_artists(self, artist_name: str, limit: int = 6) -> list[dict[str, Any]]:
        if not self.is_configured:
            return []
        clean = artist_name.split(",")[0].split("&")[0].strip()
        ck = f"lastfm:sim_artist:{clean.lower()}:{limit}"
        try:
            data = await self.http.get_json(
                self.provider_id,
                "https://ws.audioscrobbler.com/2.0/",
                params={
                    "method": "artist.getsimilar",
                    "artist": clean,
                    "limit": limit,
                    "autocorrect": 1,
                    "api_key": self.api_key,
                    "format": "json",
                },
                cache_key=ck,
                cache_ttl_sec=21600.0,
            )
            sim = ((data or {}).get("similarartists") or {}).get("artist") or []
            return [
                {"name": item.get("name"), "match": float(item.get("match") or 0.0), "url": item.get("url") or ""}
                for item in sim
                if item.get("name")
            ]
        except Exception:
            return []

    async def get_artist_info(self, artist_name: str) -> dict[str, Any] | None:
        if not self.is_configured:
            return None
        clean = artist_name.split(",")[0].split("&")[0].strip()
        ck = f"lastfm:artist_info:{clean.lower()}"
        try:
            data = await self.http.get_json(
                self.provider_id,
                "https://ws.audioscrobbler.com/2.0/",
                params={
                    "method": "artist.getinfo",
                    "artist": clean,
                    "autocorrect": 1,
                    "api_key": self.api_key,
                    "format": "json",
                },
                cache_key=ck,
                cache_ttl_sec=43200.0,
            )
            a = (data or {}).get("artist")
            if not isinstance(a, dict):
                return None
            return {
                "bio": ((a.get("bio") or {}).get("summary") or "")[:500],
                "tags": [t.get("name") for t in ((a.get("tags") or {}).get("tag") or []) if t.get("name")],
                "listeners": int(((a.get("stats") or {}).get("listeners")) or 0),
                "source": "Last.fm",
            }
        except Exception:
            return None


class ArtistEnrichmentCoordinator:
    """Combines TheAudioDB, MusicBrainz, and optional Last.fm cleanly with fallback & caching."""

    def __init__(self, http: ResilientHttpClient, *, theaudiodb_key: str = "", lastfm_key: str = ""):
        self.theaudiodb = TheAudioDBAdapter(http, theaudiodb_key)
        self.musicbrainz = MusicBrainzAdapter(http)
        self.listenbrainz = ListenBrainzAdapter(http)
        self.lastfm = LastFmAdapter(http, lastfm_key)

    async def get_artist_profile(self, artist_name: str) -> dict[str, Any]:
        tadb_res, mb_res, sim_res, lfm_info = await asyncio.gather(
            self.theaudiodb.get_artist(artist_name),
            self.musicbrainz.find_artist(artist_name),
            self.lastfm.get_similar_artists(artist_name),
            self.lastfm.get_artist_info(artist_name),
            return_exceptions=True,
        )
        tadb = tadb_res if isinstance(tadb_res, dict) else None
        mb = mb_res if isinstance(mb_res, dict) else None
        sim = sim_res if isinstance(sim_res, list) else []
        lfm = lfm_info if isinstance(lfm_info, dict) else None

        sources = [s for s, obj in (("TheAudioDB", tadb), ("MusicBrainz", mb), ("Last.fm", lfm or sim)) if obj]
        tags = list(
            dict.fromkeys(
                [
                    *(mb.get("tags", []) if mb else []),
                    *(lfm.get("tags", []) if lfm else []),
                    *([tadb["genre"]] if tadb and tadb.get("genre") else []),
                    *([tadb["mood"]] if tadb and tadb.get("mood") else []),
                ]
            )
        )
        return {
            "artist": (tadb or {}).get("name") or (mb or {}).get("name") or artist_name,
            "country": (tadb or {}).get("country") or (mb or {}).get("country") or "",
            "area": (mb or {}).get("area") or "",
            "mbid": (tadb or {}).get("mbid") or (mb or {}).get("mbid") or "",
            "genre": (tadb or {}).get("genre") or "",
            "mood": (tadb or {}).get("mood") or "",
            "bio": (tadb or {}).get("bio") or (lfm or {}).get("bio") or "",
            "image_url": (tadb or {}).get("image_url") or "",
            "banner_url": (tadb or {}).get("banner_url") or "",
            "tags": tags[:8],
            "similar_artists": sim,
            "sources": sources,
        }
