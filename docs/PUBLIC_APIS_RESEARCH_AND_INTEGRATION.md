# AFTERHOURS — Public APIs Research, Testing & Provider Architecture

**Primary Directory Audited:** [`github.com/public-apis/public-apis`](https://github.com/public-apis/public-apis) (`Music` — 43 entries, `Events` — 9 entries, plus cross-category scan across 52 categories).  
**Audit Method:** Documentation inspection + live HTTP probing from India (`IP` / `country=IN`) verifying status codes, latency, CORS headers, JSON schema, playback rights, Indian/Bollywood coverage, and Terms of Service compliance.

---

## 1. Research Summary & Integration Decisions

AFTERHOURS follows a strict **compliance-first & adapter-based** integration policy:
- Only official, public-domain, Creative Commons, or explicitly permitted public endpoints are integrated.
- Unofficial/scraped wrappers listed in `public-apis` (**Gaana**, **JioSaavn**, **Verome**) are **explicitly rejected** to respect platform Terms of Service and copyright.
- Broken, deprecated, or geo-restricted endpoints verified during live testing (**LyricsFeast** `404/403`, **Songlink/Odesli** `401 PUBLIC_API_ACCESS_DEPRECATED`, **Bandsintown** `403`, **Deezer search/chart** `data: []` in India) are excluded or isolated behind fallbacks.

---

## 2. API Comparison Matrix

| Provider | Source Section | Pricing / Free Tier | Auth | HTTPS / CORS | Core Capabilities | Verified Limitations & Licensing | Decision |
|:---|:---|:---|:---|:---|:---|:---|:---|
| **Apple iTunes Search & Top Songs RSS** | Music | Free | None | Yes / `CORS=*` | India Top Charts (`country=in`), search, 600×600 art, 30s `.m4a` highlights, Bollywood & regional Hindi/Punjabi/Tamil/Telugu/Assamese/Bengali/Marathi | Official **30s previews only**; attribution link (`music.apple.com`) required; pace requests (~4 req/s) | **Integrated (Core Discovery + 30s Highlights)** |
| **Audius REST API** | Web3 / Open Audio | Free | None | Yes / Varies | **Full-length MP3/AAC streams**, trending tracks, search, playlists, independent Indian & global artists | Primarily independent/electronic/indie catalog; stream URLs can vary by discovery node | **Integrated (Full-Length Open Audio)** |
| **Internet Archive Open Audio** | Open Media | Free | None | Yes / `CORS=*` | **Full-length public-domain / CC** classical Indian, sitar, ghazal, heritage 78rpm recordings | Legacy metadata formatting; requires per-item `/metadata/{id}/files` lookup | **Integrated (Full-Length Heritage & Classics)** |
| **Radio Browser** | Music | Free (Community) | None | Yes / `CORS=*` | **24/7 live internet radio** streams searchable by tag (`bollywood`, `hindi`, `punjabi`, `tamil`, `indie`, `ghazal`) & `country=IN` | Stream quality & uptime vary; **must filter `https://` URLs** to prevent HTTPS mixed-content blocks | **Integrated (Live Radio Tab)** |
| **LRCLIB** *(supplementary open LRC API)* | Open Lyrics | Free | None | Yes / `CORS=*` | **Time-synced `[mm:ss.xx]` LRC** + plain lyrics (verified working for Bollywood e.g. *Tum Hi Ho*) | Community-contributed LRC data; not a commercial label license (`lyrics_licensed=false`) | **Integrated (Synced Lyrics Fallback #1)** |
| **Lyrics.ovh** | Music | Free | None | Yes / `CORS=*` | Plain text song lyrics by `(artist, title)` across English & Hindi | Unsynchronized plain text only; ~320–1000ms latency | **Integrated (Plain Lyrics Fallback #2)** |
| **MusicBrainz WS/2 + Cover Art Archive** | Music | Free (Open Data) | None (`User-Agent` required) | Yes / `CORS=*` | Canonical MBIDs, Indian artist metadata (`IN`), release groups, verified cover art | Strict **1 req/sec** limit (`503` burst throttling without rate limiter) | **Integrated (Rate-Limited Enrichment)** |
| **ListenBrainz** | Music | Free (Open Data) | None (public stats) | Yes / `CORS=*` | Sitewide trending recordings, listen counts, `caa_release_mbid` cover links | Global scrobble skew toward international pop/rock | **Integrated (Enrichment)** |
| **TheAudioDB** | Music | Free test key `123` (Patreon tier for prod) | `apiKey` | Yes / Varies | Artist bio, high-res thumb/fanart, mood, style (`Arijit Singh` & global artists) | Strict URL encoding (`?s=Arijit Singh` works; underscore fails); Bollywood depth is partial | **Integrated (Artist Spotlight + Configurable Key)** |
| **Last.fm** | Music | Free API key (non-commercial / rate-limited) | `apiKey` | Yes / `CORS=*` | `artist.getSimilar`, `track.getSimilar`, listener stats, community genre tags | Similarity/metadata only (no audio streaming); requires `LASTFM_API_KEY` | **Integrated (Optional Adapter)** |
| **Lineup Atlas** | Events | Free | None | Yes / `CORS=No` | Live concerts & music festivals worldwide including India (`country=IN` → Sunburn Mumbai) | `CORS=No` — **must proxy through FastAPI** rather than calling from browser | **Integrated (Events Backend Proxy)** |
| **Ticketmaster Discovery v2** | Events | Free tier (5,000 req/day) | `apiKey` | Yes / Unknown | Official ticketed concert schedules & venues | Requires `TICKETMASTER_API_KEY`; US/EU heavier than IN | **Integrated (Optional Events Adapter)** |
| **Musixmatch** | Music | Free tier (2,000 calls/day, 30% lyrics) / Paid | `apiKey` | Yes / Unknown | Licensed LRC time-synced lyrics & track matching | Requires commercial plan for full synced LRC; gated by `MUSIXMATCH_API_KEY` | **Integrated (Optional Primary Licensed Lyrics)** |
| **YouTube Data API v3** | Video | Free 10,000 quota units/day | `apiKey` | Yes / Yes | Official India Music Most Popular chart (`regionCode=IN`, `videoCategoryId=10`) + official IFrame playback | Embedded official player only; never extract raw audio streams | **Integrated (Optional Official India Chart)** |
| **Jamendo v3.0** | Music | Free non-commercial | `client_id` | Yes / Unknown | Full-length Creative Commons MP3 tracks | Indie/CC catalog (few mainstream Bollywood hits); requires `JAMENDO_CLIENT_ID` | **Integrated (Optional CC Full Audio)** |
| **Deezer Public API** | Music | Free metadata | None / OAuth | Yes / `CORS=None` | Genre/artist metadata (`200 OK`) | Live test from India returned `data: []` on `/search` & `/chart/0/tracks` due to territorial catalog gating | **Evaluated — Excluded from Primary India Feed** |
| **Hearthis.at** | Music | Free | None | Yes / `CORS=*` | Independent DJ sets/remixes | Bollywood queries surface third-party bootleg DJ remixes; skipped for catalog copyright safety | **Evaluated — Excluded for Copyright Hygiene** |
| **LyricsFeast / Songlink / Bandsintown** | Music | Broken / Deprecated / Denied | Varies | Mixed | Live probes returned `404/403` (LyricsFeast), `401 PUBLIC_API_ACCESS_DEPRECATED` (Songlink), `403` (Bandsintown) | Cannot be used reliably without special partner keys | **Rejected** |
| **Gaana / JioSaavn / Verome** | Music | Unofficial | None | Varies | Unofficial reverse-engineered scrapers | **Violates provider ToS & copyright rules** | **Rejected** |

---

## 3. Live API Testing Results (Verified `2026-12-11`)

| Test Probe | HTTP Status | Latency | CORS Header | Observed Payload Verification |
|:---|---:|---:|:---|:---|
| `iTunes Search IN` (`arijit+singh`) | `200` | 746ms | `*` | Returned valid Bollywood track JSON + `.m4a` highlight URL |
| `Apple RSS Top Songs IN` (`limit=5`) | `200` | 371ms | `*` | Live India chart entries + artwork + enclosure `.m4a` URL |
| `Audius Trending` & `Search` (`bollywood`) | `200` | 1096–1412ms | `None` | Valid track IDs, duration, `/stream` full-length MP3 paths |
| `Radio Browser` (`bytag=bollywood`, `country=IN`) | `200` | 969–3955ms | `*` | Returned playable HTTPS stations (`Hindi Gold Radio`, `Kumar Sanu Radio`, `Oye Radio`) |
| `LRCLIB Search / Get` (`Tum Hi Ho` / `Arijit Singh`) | `200` | 1108ms | `*` | Returned `plainLyrics` + `syncedLyrics` (`[00:11.20]` LRC lines, 1,450 chars) |
| `Lyrics.ovh` (`Coldplay/Yellow`, `Arijit Singh/Tum Hi Ho`) | `200` | 319–996ms | `*` | Full lyrics returned for both English and Hindi tracks |
| `MusicBrainz Artist` (1.2s rate-spaced) | `200` | ~700ms | `*` | Resolved `Arijit Singh` (`country=IN`, `mbid=ed3f4831-...`); burst without spacing triggers `503` |
| `ListenBrainz Sitewide Stats` + `Cover Art Archive` | `200` | 285ms / ~500ms | `*` | Returned track rankings, listen counts, and `approved: true` CAA release artwork |
| `TheAudioDB` (`?s=Arijit Singh`, key `123`) | `200` | ~900ms | `*` | Returned `idArtist=130463` (`?s=Arijit_Singh` returned `null` → space-preserved encoding enforced) |
| `Lineup Atlas Events` (`country=IN`) | `200` | ~1100ms | `None` | Returned `Sunburn Festival 2026`, `Mahalaxmi Racecourse, Mumbai` |
| `Deezer Search` / `Chart` (`limit=3`) | `200` | 313–663ms | `None` | `data: []` despite `total: 287` (India IP catalog restriction) |
| `Bandsintown` / `Songlink` / `LyricsFeast` | `403` / `401` / `404` | 672–1758ms | Mixed | Denied / deprecated / unreachable |

---

## 4. Provider Adapter Architecture (`backend/app/providers/`)

1. **`resilience.py`**
   - `TTLCache`: Bounded LRU cache (up to 1,024 entries; 10m radio, 30m events, 12–24h lyrics & artist bios).
   - `AsyncRateLimiter`: Per-provider concurrency semaphore + minimum spacing (e.g., `musicbrainz: 1.15s`, `itunes: 0.22s`).
   - `CircuitBreaker`: Opens for `60s` after 4 consecutive failures so degraded external APIs immediately fall back without stalling requests.
   - `ResilientHttpClient`: Retries transient `429/5xx` & network timeouts with exponential backoff + jitter and honors `Retry-After`.
2. **`base.py` — Canonical Identity & Cross-Provider Deduplication**
   - `compute_canonical_key(title, artist)` normalizes Unicode, strips `(feat. ...)`, `(From "...")`, `[Official Video]`, `- Single`, etc., and extracts primary artist.
   - `compute_canonical_id(title, artist)` produces deterministic `canon:<sha1>` IDs shared across providers.
   - `deduplicate_canonical_tracks(tracks)` merges duplicate tracks from `iTunes`, `YouTube`, `Audius`, `Internet Archive`, and `Jamendo`, retaining full-song playback authority over 30s previews, combining `category_tags` and `available_sources`, and guaranteeing the discovery & scroll feeds never repeat the same canonical track across providers or page refreshes.
3. **`lyrics_providers.py`**: `MusixmatchLyricsAdapter` → `LrclibLyricsAdapter` → `LyricsOvhAdapter` fallback cascade.
4. **`radio_events_providers.py`**: `RadioBrowserAdapter` (HTTPS-only filter, multi-mirror fallback) + `LineupAtlasEventsAdapter` + `TicketmasterEventsAdapter`.
5. **`enrichment_providers.py`**: `TheAudioDBAdapter` + `MusicBrainzAdapter` + `ListenBrainzAdapter` + `LastFmAdapter`.

---

## 5. Configuration & Environment Variables

Copy `backend/.env.example` to `backend/.env` and populate only the optional providers you want to enable (`Apple iTunes`, `Audius`, `Internet Archive`, `Radio Browser`, `LRCLIB`, `Lyrics.ovh`, `MusicBrainz`, `ListenBrainz`, and `Lineup Atlas` work immediately with zero keys):

- `YOUTUBE_API_KEY`: Google Cloud Console → Enable *YouTube Data API v3* → Create API key. Powers live YouTube India charts & embedded official playback.
- `JAMENDO_CLIENT_ID`: Register app at [devportal.jamendo.com](https://devportal.jamendo.com/) for Creative Commons full tracks.
- `MUSIXMATCH_API_KEY`: [developer.musixmatch.com](https://developer.musixmatch.com/) for commercially licensed LRC synced lyrics.
- `LASTFM_API_KEY`: [last.fm/api/account/create](https://www.last.fm/api/account/create) (free) for similar artists and community tag enrichment.
- `THEAUDIODB_API_KEY`: Optional key from [theaudiodb.com](https://www.theaudiodb.com/) (defaults to TheAudioDB's documented public evaluation key `123` if blank).
- `TICKETMASTER_API_KEY`: [developer.ticketmaster.com](https://developer.ticketmaster.com/) (free 5,000 req/day) for concert event schedules.
