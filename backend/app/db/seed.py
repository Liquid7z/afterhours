from datetime import datetime, timedelta, timezone

from app.core.security import hash_password
from app.db.store import DatabaseStore
from app.services.music_catalog import MusicCatalogService

DEMO_USERS = [
    {
        "id": "11111111-1111-4111-8111-111111111101",
        "email": "aarav@afterhours.app",
        "username": "aarav_indie",
        "display_name": "Aarav Sharma",
        "bio": "Mumbai late-night Bollywood, 90s Rahman classics, Indian Indie & global synth explorations.",
        "avatar_color": "#ff6b35",
        "home_region": "Pan-India",
        "city": "Mumbai, IN",
        "preferred_regions": ["Pan-India", "West India", "North India", "International"],
        "favorite_artists": ["A.R. Rahman", "Prateek Kuhad", "Anuv Jain", "Sanju Rathod"],
        "favorite_genres": ["Bollywood", "Indian Indie", "Punjabi", "Marathi Regional"],
        "favorite_languages": ["Hindi", "Marathi", "Punjabi", "English"],
        "preferred_decades": ["2020s", "1990s", "2000s"],
        "preferred_moods": ["Romantic", "Chill", "Nostalgic"],
        "favorite_songs": ["Kun Faya Kun", "Gulabi Sadi", "Husn"],
        "onboarding_completed": True,
        "is_demo": True,
    },
    {
        "id": "11111111-1111-4111-8111-111111111102",
        "email": "simran@afterhours.app",
        "username": "simran_beats",
        "display_name": "Simran Gill",
        "bio": "Chandigarh highway drives — Punjabi basslines, Indian Hip-Hop, and Bollywood party drops.",
        "avatar_color": "#ff3b6b",
        "home_region": "North India",
        "city": "Chandigarh, IN",
        "preferred_regions": ["North India", "Pan-India"],
        "favorite_artists": ["Diljit Dosanjh", "Karan Aujla", "Seedhe Maut"],
        "favorite_genres": ["Punjabi", "Indian Hip-Hop", "Bollywood"],
        "favorite_languages": ["Punjabi", "Hindi", "English"],
        "preferred_decades": ["2020s", "2010s", "2000s"],
        "preferred_moods": ["Euphoric", "Fiery", "Romantic"],
        "favorite_songs": ["Lover", "Tauba Tauba"],
        "onboarding_completed": True,
        "is_demo": True,
    },
    {
        "id": "11111111-1111-4111-8111-111111111103",
        "email": "ananya@afterhours.app",
        "username": "ananya_brahmaputra",
        "display_name": "Ananya Das",
        "bio": "Guwahati & Kolkata vibes — Assamese indie, Bengali Pujo classics, and monsoon acoustic Hindi.",
        "avatar_color": "#8b5cf6",
        "home_region": "Northeast India",
        "city": "Guwahati, IN",
        "preferred_regions": ["Northeast India", "East India", "Pan-India"],
        "favorite_artists": ["Zubeen Garg", "Shankuraj Konwar", "Anupam Roy", "Arijit Singh"],
        "favorite_genres": ["Assamese Regional", "Bengali Regional", "Indian Indie", "Bollywood"],
        "favorite_languages": ["Assamese", "Bengali", "Hindi"],
        "preferred_decades": ["2020s", "1990s", "2000s"],
        "preferred_moods": ["Chill", "Nostalgic", "Romantic"],
        "favorite_songs": ["Bhobai Nasilu", "Indradhanu"],
        "onboarding_completed": True,
        "is_demo": True,
    },
    {
        "id": "11111111-1111-4111-8111-111111111104",
        "email": "karthik@afterhours.app",
        "username": "karthik_south",
        "display_name": "Karthik Iyer",
        "bio": "Chennai & Kochi sonic bridge — Tamil mass hooks, Malayalam indie, Telugu & 90s Ilaiyaraaja.",
        "avatar_color": "#06b6d4",
        "home_region": "South India",
        "city": "Chennai, IN",
        "preferred_regions": ["South India", "Pan-India"],
        "favorite_artists": ["Anirudh Ravichander", "Sushin Shyam", "A.R. Rahman", "Ilaiyaraaja"],
        "favorite_genres": ["Tamil Regional", "Malayalam Regional", "Telugu Regional", "Kannada Regional"],
        "favorite_languages": ["Tamil", "Malayalam", "Telugu", "Kannada", "Hindi"],
        "preferred_decades": ["2020s", "1990s", "2000s"],
        "preferred_moods": ["Fiery", "Euphoric", "Nostalgic"],
        "favorite_songs": ["Illuminati", "Katchi Sera"],
        "onboarding_completed": True,
        "is_demo": True,
    },
    {
        "id": "11111111-1111-4111-8111-111111111105",
        "email": "rohan@afterhours.app",
        "username": "rohan_retro",
        "display_name": "Rohan Kulkarni",
        "bio": "Pune vinyl archivist — Marathi hits, Kishore Kumar & R.D. Burman evergreens, and global synth.",
        "avatar_color": "#f59e0b",
        "home_region": "West India",
        "city": "Pune, IN",
        "preferred_regions": ["West India", "Pan-India", "International"],
        "favorite_artists": ["Kishore Kumar", "Ajay-Atul", "Sanju Rathod", "KK"],
        "favorite_genres": ["Bollywood", "Marathi Regional", "Indian Indie", "Electronic"],
        "favorite_languages": ["Hindi", "Marathi", "English"],
        "preferred_decades": ["1970s", "1990s", "2000s", "2020s"],
        "preferred_moods": ["Nostalgic", "Romantic", "Focus"],
        "favorite_songs": ["Gulabi Sadi", "Sukh Kalale"],
        "onboarding_completed": True,
        "is_demo": True,
    },
]

CURATED_PLAYLISTS = [
    {
        "id": "22222222-2222-4222-8222-222222222201",
        "title": "Monsoon Chai & Indian Indie",
        "description": "Rainy evenings with Anuv Jain, Prateek Kuhad, Shankuraj Konwar & warm acoustic Hindi.",
        "mood": "Chill",
        "is_mood_curated": True,
        "cover_gradient": "from-cyan-500 via-teal-600 to-slate-900",
    },
    {
        "id": "22222222-2222-4222-8222-222222222202",
        "title": "Punjabi & Bollywood Euphoria",
        "description": "High-energy Diljit, Karan Aujla, Sangeet & festival floor shakers across India.",
        "mood": "Euphoric",
        "is_mood_curated": True,
        "cover_gradient": "from-orange-500 via-rose-600 to-purple-800",
    },
    {
        "id": "22222222-2222-4222-8222-222222222203",
        "title": "90s, 2000s & Evergreen Indian Classics",
        "description": "Timeless Kishore Kumar, Lata Mangeshkar, 90s A.R. Rahman, Lucky Ali, KK & regional gems.",
        "mood": "Nostalgic",
        "is_mood_curated": True,
        "cover_gradient": "from-amber-500 via-orange-600 to-rose-800",
    },
    {
        "id": "22222222-2222-4222-8222-222222222204",
        "title": "South, East & Northeast Regional Pulse",
        "description": "Curated highlights in Tamil, Telugu, Malayalam, Kannada, Assamese, Bengali & Marathi.",
        "mood": "Fiery",
        "is_mood_curated": True,
        "cover_gradient": "from-fuchsia-500 via-violet-600 to-indigo-900",
    },
    {
        "id": "22222222-2222-4222-8222-222222222205",
        "title": "Ishq, Sufi & Late-Night Bollywood",
        "description": "Soulful romantic melodies for late-night drives across Indian cities.",
        "mood": "Romantic",
        "is_mood_curated": True,
        "cover_gradient": "from-rose-500 via-pink-600 to-indigo-900",
    },
]


async def ensure_seeded(store: DatabaseStore, catalog: MusicCatalogService) -> None:
    existing_indian = await store.list_tracks(is_indian=True, limit=10)
    if len(existing_indian) < 15:
        fetched = await catalog.bootstrap_catalog()
        if fetched:
            await store.upsert_tracks(fetched)

    tracks = await store.list_tracks(limit=250)
    existing_users = await store.list_users()
    # Check if India-first demo user is already present; if old non-India demo user exists on fresh dev DB, still keep compatible
    if not existing_users:
        demo_pw = hash_password("afterhours-demo")
        for u in DEMO_USERS:
            await store.create_user({**u, "password_hash": demo_pw})

        now = datetime.now(timezone.utc)
        primary_id = DEMO_USERS[0]["id"]
        history = [
            (
                "Sep 2026",
                (now - timedelta(days=90)).isoformat(),
                {"Bollywood": 46.0, "Indian Indie": 24.0, "Electronic": 30.0},
                {"Nostalgic": 42.0, "Chill": 33.0, "Romantic": 25.0},
                {"1990s": 40.0, "2000s": 35.0, "2020s": 25.0},
                {"Hindi": 68.0, "English": 22.0, "Punjabi": 10.0},
                "Evergreen Desi Nostalgist",
                0.48,
            ),
            (
                "Oct 2026",
                (now - timedelta(days=60)).isoformat(),
                {"Bollywood": 36.0, "Indian Indie": 28.0, "Punjabi": 20.0, "Marathi Regional": 16.0},
                {"Romantic": 36.0, "Chill": 34.0, "Euphoric": 30.0},
                {"2020s": 42.0, "1990s": 32.0, "2000s": 26.0},
                {"Hindi": 54.0, "Marathi": 18.0, "Punjabi": 16.0, "English": 12.0},
                "Pan-India Polyglot",
                0.64,
            ),
            (
                "Nov 2026",
                (now - timedelta(days=30)).isoformat(),
                {"Indian Indie": 34.0, "Bollywood": 30.0, "Punjabi": 20.0, "Marathi Regional": 16.0},
                {"Chill": 40.0, "Romantic": 34.0, "Euphoric": 26.0},
                {"2020s": 48.0, "1990s": 28.0, "2000s": 24.0},
                {"Hindi": 48.0, "Punjabi": 20.0, "Marathi": 18.0, "English": 14.0},
                "Pan-India Polyglot",
                0.72,
            ),
        ]
        for label, rec_at, dg, dm, pd, pl, arch, div in history:
            await store.add_snapshot(
                {
                    "user_id": primary_id,
                    "period_label": label,
                    "recorded_at": rec_at,
                    "dominant_genres": dg,
                    "dominant_moods": dm,
                    "preferred_decades": pd,
                    "preferred_languages": pl,
                    "archetype": arch,
                    "diversity_score": div,
                }
            )

        if tracks:
            indian_tracks = [t for t in tracks if t.get("is_indian", True)]
            for cp in CURATED_PLAYLISTS:
                mood = cp["mood"]
                if cp["id"].endswith("203"):
                    matched = [t["id"] for t in indian_tracks if t.get("is_classic")][:10]
                elif cp["id"].endswith("204"):
                    matched = [
                        t["id"]
                        for t in indian_tracks
                        if t.get("language") in ("Tamil", "Telugu", "Malayalam", "Kannada", "Assamese", "Bengali", "Marathi")
                    ][:12]
                else:
                    matched = [t["id"] for t in indian_tracks if t.get("mood") == mood][:10]
                if not matched:
                    matched = [t["id"] for t in indian_tracks[:8]]
                await store.create_playlist({**cp, "owner_id": None, "is_public": True}, initial_track_ids=matched)

            user_ids = [u["id"] for u in DEMO_USERS]
            for idx, t in enumerate(indian_tracks[:30]):
                uid = user_ids[idx % len(user_ids)]
                await store.like_track(uid, t["id"])
                await store.add_interaction(
                    {
                        "user_id": uid,
                        "track_id": t["id"],
                        "event_type": "play_complete",
                        "listen_seconds": min(180, t.get("duration_sec", 30)),
                        "completion_ratio": 0.92,
                        "time_of_day": ["evening", "late_night", "afternoon", "morning"][idx % 4],
                        "context_mode": "classics" if t.get("is_classic") else "trending_india",
                    }
                )
            for t in indian_tracks[:6]:
                await store.like_track(primary_id, t["id"])
                await store.like_track(DEMO_USERS[1]["id"], t["id"])
                await store.add_interaction(
                    {
                        "user_id": primary_id,
                        "track_id": t["id"],
                        "event_type": "play_complete",
                        "listen_seconds": min(120, t.get("duration_sec", 30)),
                        "completion_ratio": 0.9,
                        "time_of_day": "late_night",
                        "context_mode": "feed",
                    }
                )

            top_track = indian_tracks[0] if indian_tracks else tracks[0]
            await store.add_comment(
                {
                    "track_id": top_track["id"],
                    "user_id": DEMO_USERS[1]["id"],
                    "content": "On loop in Chandigarh tonight — pure monsoon + highway energy!",
                    "timestamp_sec": 14,
                    "likes_count": 11,
                }
            )
            await store.add_vibe(
                {
                    "track_id": top_track["id"],
                    "user_id": DEMO_USERS[2]["id"],
                    "vibe_name": "Marine Drive Monsoon",
                    "visual_preset": "midnight_rain",
                    "palette": ["#ff6b35", "#ff3b6b", "#06b6d4"],
                    "caption": "Chai by the sea while the chorus drops.",
                }
            )
            await store.add_share(
                {
                    "sender_id": DEMO_USERS[2]["id"],
                    "recipient_id": primary_id,
                    "track_id": top_track["id"],
                    "share_type": "quote_card",
                    "quote_text": f"India's pulse right now: {top_track['title']} by {top_track['artist']}.",
                    "card_theme": "retro-vinyl",
                    "message": "Matches your Pan-India Music DNA!",
                }
            )
