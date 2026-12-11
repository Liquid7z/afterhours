# AFTERHOURS — SCROLL → DISCOVER → LISTEN

An original social music discovery and listening web app styled in a classic obsidian & champagne-gold editorial aesthetic, focused on **full-song playback**, **vertical scroll discovery**, **Bollywood Top Played & Trending Songs**, **live HTTPS radio**, **time-synced lyrics**, **My Taste**, and **cross-provider deduplication**.

## Audited Public API & Provider Architecture

See [docs/PUBLIC_APIS_RESEARCH_AND_INTEGRATION.md](docs/PUBLIC_APIS_RESEARCH_AND_INTEGRATION.md) for the complete investigation of [`public-apis/public-apis`](https://github.com/public-apis/public-apis), live endpoint testing results, licensing/CORS checks, and configuration details.

### Zero-Key Built-In Providers
- **Apple iTunes Search & Top Songs RSS**: Live Top Charts, search, 600×600 artwork, Bollywood & regional highlights, and official 30s previews with Apple Music attribution.
- **Audius Open Audio API**: Full-length artist-authorized open-audio streams (`duration >= 45s`).
- **Internet Archive Open Music**: Full-length public-domain and Creative Commons heritage & classical recordings.
- **Radio Browser Open Directory**: Live 24/7 HTTPS streaming radio stations filtered by genre/language (`bollywood`, `hindi`, `punjabi`, `tamil`, `indie`, `ghazal`).
- **LRCLIB & Lyrics.ovh**: Automatic time-synced `[mm:ss.xx]` LRC and plain lyrics fallback with honest attribution.
- **MusicBrainz WS/2, ListenBrainz, Cover Art Archive & TheAudioDB**: Rate-limited canonical artist metadata, images, bios, and tags.
- **Lineup Atlas**: Upcoming concerts and music festivals proxied cleanly via FastAPI.

### Optional Keyed Providers (`backend/.env`)
- **`YOUTUBE_API_KEY`**: Live YouTube Music chart & official embedded playback.
- **`JAMENDO_CLIENT_ID`**: Additional Creative Commons full-length indie tracks.
- **`MUSIXMATCH_API_KEY`**: Priority commercially licensed LRC synced lyrics.
- **`LASTFM_API_KEY`**: Similar artists and listener statistics.
- **`TICKETMASTER_API_KEY`**: Additional ticketed live events (`5,000` req/day free tier).

## Core Experience (3 Focused Tabs)
1. **For You (`ScrollDiscoveryView`)**: Vertical swipe feed (`For You`, `Trending`, `Full Songs`) with auto-playing highlights, full-song player, rolling synced lyrics, Like/Save/Share, Queue, and cross-provider canonical + cooldown deduplication.
2. **Discover (`DiscoverView`)**: **Bollywood Top Played**, **Trending Songs**, search, category filters (`90s & 2000s`, `Indie`, `Punjabi`, `Regional`), **24/7 Live Radio**, **Artist Spotlight**, **Upcoming Music Events**, and periodic + manual catalog updates.
3. **My Taste (`MyMusicDnaView`)**: Visual taste percentages, similar-listener compatibility, activity-saving toggle, and automatic fingerprint-based taste refresh persisted in `user_taste_profiles` (Supabase/SQLite).

## Run Locally
```powershell
# Backend
cd backend
python -m uvicorn app.main:app --reload --port 8000

# Frontend
cd frontend
npm run dev
```
Copy `backend/.env.example` to `backend/.env`. Run [setup_all.sql](supabase/setup_all.sql) in your Supabase SQL Editor and set `SUPABASE_URL`, `SUPABASE_ANON_KEY`, and `SUPABASE_SERVICE_ROLE_KEY` for Supabase Cloud mode.

## Deploy on Render
AFTERHOURS includes [render.yaml](render.yaml) and a multi-stage [Dockerfile](Dockerfile) serving both the React SPA and FastAPI backend:
1. Push to GitHub and connect `Liquid7z/afterhours` (`main` branch) in **Render Dashboard**.
2. Render automatically uses `render.yaml` (`healthCheckPath: /api/health`).
3. Set `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, and any optional API keys in Render Environment Variables.
