# AFTERHOURS — SCROLL → DISCOVER → LISTEN 🇮🇳

An original social music discovery and listening web app focused on **full-song playback**, **vertical scroll discovery**, **India Music Hub**, **all 28 Indian states**, **Instagram Reels trends**, **My Music DNA**, and **automatic music taste refresh**.

## Licensed & Authorized Playback Providers
- **Audius Open Audio API**: Full-length authorized open-audio MP3 streams (`duration >= 45s`) across Hindi, Punjabi, Bollywood, Tamil, Bhojpuri, Sufi, Indian Indie, and global genres.
- **Internet Archive Open Music**: Full-length public-domain and Creative Commons Indian classical, ghazal, bhajan, folk, and vintage MP3 recordings.
- **Official YouTube Data API v3 & YouTube IFrame Embed** (when `YOUTUBE_API_KEY` is set in `backend/.env`): Live India Music Most Popular chart with full official embedded playback.
- **Optional Jamendo API** (when `JAMENDO_CLIENT_ID` is set): Full-length Creative Commons streams.
- **Optional Musixmatch API** (when `MUSIXMATCH_API_KEY` is set): Licensed time-synced lyrics (`matcher.subtitle.get`).
- **Apple iTunes India Top Songs RSS & Search API**: Live India Top Charts and regional highlights with 30-second official previews and direct Apple Music full-track links where commercial licensing applies.

## Core Experience (4 Focused Tabs)
1. **Scroll**: Resso-inspired full-screen vertical swipe feed (`For You`, `Trending India`, `Full Songs`) with breathing atmospheric backgrounds, rolling synced lyrics / track story modal, next-track audio preloading, background OS MediaSession controls, Like/Dislike ("Not Interested"), Save, Share, Up Next Queue, and backend cooldown deduplication (`user_feed_history`) so songs never repeat across refreshes or pagination.
2. **India Hub**: All 12 dedicated categories (`Trending in India`, `Instagram Reels`, `YouTube Trending`, `Bollywood Hits`, `Punjabi Hits`, `Indian Indie`, `Old Is Gold`, `90s & 2000s`, `New Releases`, `Top Singers`, `Rising Artists`, `Regional Music`) plus tiered **Instagram Reels Music Trends** (`Trending`, `Rising`, `Recently Viral`).
3. **28 States**: All 28 Indian states with regional genres, popular singers, emerging talent, cultural notes, and live playable songs.
4. **My Music DNA**: Visual taste percentages (genres, languages, states/regions, moods, decades), favourite singers, personalised recommendations, similar listeners & compatibility, activity-saving toggle, and **automatic fingerprint-based taste refresh** on every reload persisted in `user_taste_profiles` (Supabase/SQLite).

## Run Locally
```powershell
# Backend
cd d:\REA\rea\afterhours\backend
python -m uvicorn app.main:app --reload --port 8000

# Frontend
cd d:\REA\rea\afterhours\frontend
npm run dev
```
Open `http://127.0.0.1:5173/`. Run [setup_all.sql](supabase/setup_all.sql) (or the individual migrations in `supabase/migrations/`) in your Supabase SQL Editor and set `SUPABASE_URL`, `SUPABASE_ANON_KEY`, and `SUPABASE_SERVICE_ROLE_KEY` in `backend/.env` for Supabase Cloud mode.

## Deploy on Render
AFTERHOURS includes [render.yaml](render.yaml) and a multi-stage [Dockerfile](Dockerfile) that builds the React frontend and serves both the SPA and FastAPI backend from a single Render Web Service:
1. Push to GitHub and open **Render Dashboard → New → Blueprint** (or **New → Web Service** with Docker runtime).
2. Connect `Liquid7z/afterhours` (`main` branch). Render automatically detects `render.yaml` (`healthCheckPath: /api/health`).
3. Run [setup_all.sql](supabase/setup_all.sql) in your Supabase SQL Editor, then add `SUPABASE_URL`, `SUPABASE_ANON_KEY`, and `SUPABASE_SERVICE_ROLE_KEY` in Render Environment Variables for persistent Postgres storage across deploys (if Supabase tables are not created yet, AFTERHOURS logs a warning and falls back to `/tmp/afterhours.db` so the deploy stays healthy). Optionally add `YOUTUBE_API_KEY` or `JAMENDO_CLIENT_ID`.
