from typing import Any
from urllib.parse import quote

from app.providers.resilience import ResilientHttpClient

RADIO_MIRRORS = (
    "https://de1.api.radio-browser.info",
    "https://nl1.api.radio-browser.info",
    "https://at1.api.radio-browser.info",
)


class RadioBrowserAdapter:
    """
    Public-APIs listed open radio directory (api.radio-browser.info).
    Keyless, CORS=*, HTTPS mirrors. Filters strictly for HTTPS stream URLs
    so audio plays cleanly in HTTPS deployments without mixed-content blocking.
    """

    provider_id = "radio_browser"

    def __init__(self, http: ResilientHttpClient):
        self.http = http

    async def get_stations(self, *, tag: str = "bollywood", country_code: str = "IN", limit: int = 16) -> list[dict[str, Any]]:
        clean_tag = (tag or "").strip().lower()
        cc = (country_code or "IN").strip().upper()
        cache_key = f"radio:{clean_tag}:{cc}:{limit}"

        raw_list: Any = None
        for mirror in RADIO_MIRRORS:
            if clean_tag and clean_tag != "all":
                url = f"{mirror}/json/stations/bytag/{quote(clean_tag)}"
                params = {"limit": limit * 2, "order": "clickcount", "reverse": "true", "hidebroken": "true"}
            else:
                url = f"{mirror}/json/stations/bycountrycodeexact/{quote(cc)}"
                params = {"limit": limit * 2, "order": "clickcount", "reverse": "true", "hidebroken": "true"}
            try:
                raw_list = await self.http.get_json(
                    self.provider_id,
                    url,
                    params=params,
                    cache_key=cache_key,
                    cache_ttl_sec=600.0,
                    timeout=9.0,
                )
                if isinstance(raw_list, list):
                    break
            except Exception:
                continue

        if not isinstance(raw_list, list):
            return []

        stations: list[dict[str, Any]] = []
        seen_urls: set[str] = set()
        for st in raw_list:
            stream_url = (st.get("url_resolved") or st.get("url") or "").strip()
            # Keep HTTPS streams only so Render/Vercel HTTPS browsers can play natively
            if not stream_url.startswith("https://") or stream_url in seen_urls:
                continue
            seen_urls.add(stream_url)
            uuid = str(st.get("stationuuid") or "")
            name = (st.get("name") or "Live Radio").strip()
            tags_raw = str(st.get("tags") or "")
            tags = [t.strip() for t in tags_raw.split(",") if t.strip()][:5]
            stations.append(
                {
                    "id": f"radio:{uuid}" if uuid else f"radio:{len(stations)}",
                    "external_source": "radio_browser",
                    "external_id": uuid,
                    "name": name[:80],
                    "stream_url": stream_url,
                    "homepage": (st.get("homepage") or "").strip(),
                    "favicon": (st.get("favicon") or "").strip(),
                    "country": (st.get("country") or "India").strip(),
                    "language": (st.get("language") or "Hindi").strip().title(),
                    "codec": (st.get("codec") or "MP3").strip(),
                    "bitrate": int(st.get("bitrate") or 128),
                    "votes": int(st.get("votes") or 0),
                    "clickcount": int(st.get("clickcount") or 0),
                    "tags": tags,
                    "source_attribution": "Radio Browser Open Directory",
                }
            )
            if len(stations) >= limit:
                break
        return stations


class LineupAtlasEventsAdapter:
    """
    Public-APIs Events directory (lineupatlas.com).
    Keyless, CORS=No (must proxy via FastAPI backend).
    """

    provider_id = "lineup_atlas"

    def __init__(self, http: ResilientHttpClient):
        self.http = http

    async def get_events(self, *, country: str = "IN", limit: int = 12) -> list[dict[str, Any]]:
        cc = (country or "IN").strip().upper()
        ck = f"events:lineup_atlas:{cc}:{limit}"
        try:
            data = await self.http.get_json(
                self.provider_id,
                "https://lineupatlas.com/api/v1/events",
                params={"country": cc, "limit": limit},
                cache_key=ck,
                cache_ttl_sec=1800.0,
                timeout=10.0,
            )
            items = (data or {}).get("items") or [] if isinstance(data, dict) else []
            out: list[dict[str, Any]] = []
            for ev in items[:limit]:
                out.append(
                    {
                        "id": f"lineup_atlas:{ev.get('id')}",
                        "title": ev.get("title") or "Live Music Event",
                        "kind": ev.get("kind") or "CONCERT",
                        "city": ev.get("city") or "",
                        "country": ev.get("countryCode") or cc,
                        "venue": ev.get("venue") or "",
                        "starts_at": ev.get("startsAt") or "",
                        "ends_at": ev.get("endsAt") or "",
                        "url": f"https://lineupatlas.com/events/{ev.get('slug')}" if ev.get("slug") else "https://lineupatlas.com",
                        "source": "Lineup Atlas",
                    }
                )
            return out
        except Exception:
            return []


class TicketmasterEventsAdapter:
    """Optional Ticketmaster Discovery API v2 adapter (TICKETMASTER_API_KEY)."""

    provider_id = "ticketmaster"

    def __init__(self, http: ResilientHttpClient, api_key: str = ""):
        self.http = http
        self.api_key = api_key.strip()

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key)

    async def get_events(self, *, country: str = "IN", limit: int = 10) -> list[dict[str, Any]]:
        if not self.is_configured:
            return []
        cc = (country or "IN").strip().upper()
        ck = f"events:tm:{cc}:{limit}"
        try:
            data = await self.http.get_json(
                self.provider_id,
                "https://app.ticketmaster.com/discovery/v2/events.json",
                params={
                    "apikey": self.api_key,
                    "classificationName": "music",
                    "countryCode": cc,
                    "size": limit,
                    "sort": "date,asc",
                },
                cache_key=ck,
                cache_ttl_sec=1800.0,
            )
            events = ((data or {}).get("_embedded") or {}).get("events") or []
            out: list[dict[str, Any]] = []
            for ev in events[:limit]:
                venues = ((ev.get("_embedded") or {}).get("venues") or [{}])
                v0 = venues[0] if venues else {}
                out.append(
                    {
                        "id": f"ticketmaster:{ev.get('id')}",
                        "title": ev.get("name") or "Live Concert",
                        "kind": "CONCERT",
                        "city": ((v0.get("city") or {}).get("name")) or "",
                        "country": ((v0.get("country") or {}).get("countryCode")) or cc,
                        "venue": v0.get("name") or "",
                        "starts_at": ((ev.get("dates") or {}).get("start") or {}).get("dateTime") or "",
                        "ends_at": "",
                        "url": ev.get("url") or "https://www.ticketmaster.com",
                        "source": "Ticketmaster Discovery",
                    }
                )
            return out
        except Exception:
            return []


class RadioEventsCoordinator:
    def __init__(self, http: ResilientHttpClient, ticketmaster_api_key: str = ""):
        self.radio = RadioBrowserAdapter(http)
        self.lineup_atlas = LineupAtlasEventsAdapter(http)
        self.ticketmaster = TicketmasterEventsAdapter(http, ticketmaster_api_key)

    async def get_upcoming_events(self, *, country: str = "IN", limit: int = 12) -> list[dict[str, Any]]:
        events: list[dict[str, Any]] = []
        if self.ticketmaster.is_configured:
            events.extend(await self.ticketmaster.get_events(country=country, limit=limit))
        la_events = await self.lineup_atlas.get_events(country=country, limit=limit)
        seen_titles = {e["title"].strip().lower() for e in events}
        for ev in la_events:
            if ev["title"].strip().lower() not in seen_titles:
                events.append(ev)
                seen_titles.add(ev["title"].strip().lower())
        return events[:limit]
