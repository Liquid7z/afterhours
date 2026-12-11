import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def client(tmp_path, monkeypatch):
    db_file = tmp_path / "test_afterhours.db"
    monkeypatch.setenv("AFTERHOURS_DB_PATH", str(db_file))
    monkeypatch.setenv("SUPABASE_URL", "")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "")
    monkeypatch.setenv("YOUTUBE_API_KEY", "")
    from app.core.config import get_settings

    get_settings.cache_clear()
    app = create_app()
    with TestClient(app) as tc:
        yield tc
    get_settings.cache_clear()


def test_health_and_full_song_support(client: TestClient):
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["brand"] == "AFTERHOURS"
    assert body["primary_market"] == "India"
    assert body["cached_tracks"] > 0
    assert body["full_song_tracks"] > 0

    spa = client.get("/")
    assert spa.status_code == 200
    assert "AFTERHOURS" in spa.text

    missing_api = client.get("/api/does-not-exist")
    assert missing_api.status_code == 404

    full_feed = client.get("/api/music/feed?mode=full_songs")
    assert full_feed.status_code == 200
    tracks = full_feed.json()["tracks"]
    assert len(tracks) > 0
    assert all(not t["is_preview"] and t["duration_sec"] >= 45 for t in tracks)


def test_india_hub_12_categories_and_reels_trends(client: TestClient):
    for cat in (
        "trending",
        "youtube",
        "bollywood",
        "punjabi",
        "indie",
        "old_is_gold",
        "classics_90s_2000s",
        "new_releases",
        "top_singers",
        "rising_artists",
        "regional",
    ):
        res = client.get(f"/api/music/hub?category={cat}")
        assert res.status_code == 200
        assert len(res.json()["tracks"]) > 0, f"Expected tracks for hub category {cat}"

    for tier in ("trending", "rising", "recently_viral"):
        r = client.get(f"/api/music/reels?tier={tier}")
        assert r.status_code == 200
        body = r.json()
        assert len(body["tracks"]) > 0
        assert body["disclaimer"]


def test_all_28_indian_states_and_state_music(client: TestClient):
    states_res = client.get("/api/music/states")
    assert states_res.status_code == 200
    states = states_res.json()["states"]
    assert states_res.json()["count"] == 28
    assert len(states) == 28

    for slug in ("assam", "punjab", "bihar", "rajasthan", "maharashtra", "tamil-nadu", "west-bengal"):
        st = client.get(f"/api/music/states/{slug}")
        assert st.status_code == 200
        assert len(st.json()["tracks"]) > 0, f"Expected tracks for state {slug}"


def test_automatic_music_taste_refresh_and_dedup(client: TestClient):
    demo = client.post("/api/auth/demo")
    assert demo.status_code == 200
    headers = {"Authorization": f"Bearer {demo.json()['access_token']}"}

    # 1. Initial refresh recomputes and persists taste profile + timestamp
    r1 = client.post("/api/taste/refresh?include_feed=true", headers=headers)
    assert r1.status_code == 200
    b1 = r1.json()
    assert b1["refreshed"] is True
    assert b1["status"] == "recomputed"
    assert b1["last_analyzed_at"]
    assert b1["signal_fingerprint"]
    assert len(b1["feed_tracks"]) > 0

    # 2. Immediate reload with unchanged data avoids duplicate re-analysis
    r2 = client.post("/api/taste/refresh?include_feed=true", headers=headers)
    assert r2.status_code == 200
    b2 = r2.json()
    assert b2["refreshed"] is False
    assert b2["status"] == "unchanged"
    assert b2["signal_fingerprint"] == b1["signal_fingerprint"]
    assert b2["last_analyzed_at"] == b1["last_analyzed_at"]

    # 3. Record new listening interaction -> next refresh detects change and recomputes
    tracks = b1["feed_tracks"]
    new_tid = next((t["id"] for t in tracks if not t["liked_by_me"]), tracks[0]["id"])
    assert client.post(f"/api/tracks/{new_tid}/like", headers=headers).status_code == 200

    r3 = client.post("/api/taste/refresh?include_feed=true", headers=headers)
    assert r3.status_code == 200
    b3 = r3.json()
    assert b3["refreshed"] is True
    assert b3["status"] == "recomputed"
    assert b3["signal_fingerprint"] != b1["signal_fingerprint"]
    assert b3["profile"]["indian_affinity_pct"] > 50


def test_feed_deduplication_across_refreshes_pagination_and_cooldowns(client: TestClient):
    demo = client.post("/api/auth/demo")
    headers = {"Authorization": f"Bearer {demo.json()['access_token']}"}

    # Page 1
    p1 = client.get("/api/music/feed?mode=for_you&limit=10", headers=headers)
    assert p1.status_code == 200
    d1 = p1.json()
    ids1 = [t["id"] for t in d1["tracks"]]
    assert len(ids1) == 10
    assert len(set(ids1)) == 10  # No duplicates inside batch

    # Check diversity: no consecutive identical artists
    artists1 = [t["artist"].strip().lower() for t in d1["tracks"]]
    for i in range(len(artists1) - 1):
        assert artists1[i] != artists1[i + 1], f"Consecutive artist repeat at {i}: {artists1[i]}"

    # Page 2 / Simulated Refresh (must NOT repeat any track from Page 1!)
    p2 = client.get("/api/music/feed?mode=for_you&limit=10", headers=headers)
    assert p2.status_code == 200
    d2 = p2.json()
    ids2 = [t["id"] for t in d2["tracks"]]
    assert len(ids2) > 0
    assert len(set(ids2)) == len(ids2)
    assert set(ids1).isdisjoint(set(ids2)), f"Repeated tracks across refresh: {set(ids1) & set(ids2)}"

    # Dislike a track and verify it does not return even after reset-cooldown
    disliked_tid = ids1[0]
    dis = client.post(f"/api/tracks/{disliked_tid}/dislike", headers=headers)
    assert dis.status_code == 200

    # Lyrics endpoint returns clean metadata
    lyr = client.get(f"/api/tracks/{ids1[1]}/lyrics")
    assert lyr.status_code == 200
    assert "lyrics_licensed" in lyr.json()

    # Reset cooldown restores fresh batch (still excluding disliked track)
    rst = client.post("/api/music/feed/reset-cooldown", headers=headers)
    assert rst.status_code == 200
    assert rst.json()["cleared"] >= 10
    p3 = client.get("/api/music/feed?mode=for_you&limit=15", headers=headers)
    assert p3.status_code == 200
    ids3 = [t["id"] for t in p3.json()["tracks"]]
    assert len(ids3) > 0
    assert disliked_tid not in ids3


def test_feed_exhausted_state_when_all_tracks_excluded(client: TestClient):
    seen: list[str] = []
    exhausted = False
    for _ in range(10):
        excl = ",".join(seen)
        res = client.get(f"/api/music/feed?mode=full_songs&limit=40&exclude_ids={excl}")
        assert res.status_code == 200
        body = res.json()
        new_ids = [t["id"] for t in body["tracks"]]
        assert set(seen).isdisjoint(set(new_ids))
        seen.extend(new_ids)
        if body["exhausted"]:
            exhausted = True
            assert body["tracks"] == []
            break
    assert exhausted is True


def test_save_like_and_activity_control(client: TestClient):
    demo = client.post("/api/auth/demo")
    headers = {"Authorization": f"Bearer {demo.json()['access_token']}"}
    tracks = client.get("/api/music/feed?mode=for_you", headers=headers).json()["tracks"]
    tid = tracks[0]["id"]

    assert client.post(f"/api/tracks/{tid}/save", headers=headers).status_code == 200
    saved = client.get("/api/me/saved", headers=headers)
    assert saved.status_code == 200
    assert any(t["id"] == tid for t in saved.json()["tracks"])

    upd = client.put("/api/me/privacy", headers=headers, json={"save_listening_history": False})
    assert upd.status_code == 200
    rec = client.post(
        "/api/interactions",
        headers=headers,
        json={"track_id": tid, "event_type": "play_complete", "listen_seconds": 35, "completion_ratio": 1.0},
    )
    assert rec.status_code == 200
    assert rec.json()["recorded"] is False


def test_supabase_missing_tables_graceful_fallback(tmp_path, monkeypatch):
    import httpx

    db_file = tmp_path / "fallback.db"
    monkeypatch.setenv("AFTERHOURS_DB_PATH", str(db_file))
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "fake-service-role-key")
    from app.core.config import get_settings
    from app.db.supabase_store import SupabaseStore

    async def mock_404(self, *args, **kwargs):
        req = httpx.Request("GET", "https://example.supabase.co/rest/v1/tracks")
        resp = httpx.Response(404, request=req)
        raise httpx.HTTPStatusError("404 Not Found", request=req, response=resp)

    monkeypatch.setattr(SupabaseStore, "list_tracks", mock_404)
    get_settings.cache_clear()
    app = create_app()
    with TestClient(app) as tc:
        h = tc.get("/api/health")
        assert h.status_code == 200
        body = h.json()
        assert body["storage_backend"] == "sqlite_local"
        assert body["storage_warning"]
    get_settings.cache_clear()


def test_discover_bollywood_top_trending_and_catalog_refresh(client: TestClient, monkeypatch):
    # Health endpoint reports last_catalog_sync_at field
    health = client.get("/api/health")
    assert health.status_code == 200
    assert "last_catalog_sync_at" in health.json()

    # Discover All returns bollywood_top and trending sections
    disc = client.get("/api/music/discover")
    assert disc.status_code == 200
    data = disc.json()
    assert len(data["bollywood_top"]) > 0
    assert len(data["trending"]) > 0
    assert "classics" in data
    assert "indie" in data
    assert "punjabi" in data
    assert "regional" in data

    # Discover single section works
    bolly = client.get("/api/music/discover?section=bollywood_top")
    assert bolly.status_code == 200
    bolly_data = bolly.json()
    assert bolly_data["section"] == "bollywood_top"
    assert len(bolly_data["tracks"]) > 0

    # Refresh catalog upserts updated tracks and refreshes sync timestamp
    from app.services.music_catalog import MusicCatalogService

    sample_track = {
        "id": "itunes-999000111",
        "external_source": "itunes",
        "external_id": "999000111",
        "title": "Midnight Bollywood Test Song",
        "artist": "Arijit Singh",
        "album": "AFTERHOURS Live",
        "genre": "Bollywood",
        "mood": "Romantic",
        "language": "Hindi",
        "region": "Pan-India",
        "state": "Maharashtra",
        "is_indian": True,
        "chart_rank": 1,
        "chart_source": "bollywood_top_played",
        "category_tags": ["bollywood", "top_played", "trending"],
        "decade": "2020s",
        "release_year": 2025,
        "duration_sec": 210,
        "highlight_start_sec": 0,
        "stream_url": "https://example.com/preview.m4a",
        "full_song_url": None,
        "youtube_video_id": None,
        "is_preview": True,
        "artwork_url": "https://example.com/art.jpg",
        "license_note": "iTunes preview",
        "attribution_url": "https://music.apple.com/",
        "tags": ["bollywood", "top-played"],
        "lyrics_moments": [],
        "trending_score": 99.9,
        "is_classic": False,
        "popularity_score": 99.9,
        "synced_lyrics": [],
        "lyrics_licensed": False,
    }

    async def fake_refresh(self):
        return [sample_track]

    monkeypatch.setattr(MusicCatalogService, "refresh_all_songs", fake_refresh)
    ref = client.post("/api/music/refresh-catalog")
    assert ref.status_code == 200
    ref_body = ref.json()
    assert ref_body["updated_count"] == 1
    assert ref_body["last_catalog_sync_at"]

    disc_after = client.get("/api/music/discover?section=bollywood_top")
    assert disc_after.status_code == 200
    assert any(t["id"] == "itunes-999000111" for t in disc_after.json()["tracks"])
