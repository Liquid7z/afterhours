from typing import Any, Literal
from pydantic import BaseModel, Field


class SignupRequest(BaseModel):
    email: str = Field(min_length=3, max_length=120)
    username: str = Field(min_length=2, max_length=32)
    display_name: str = Field(min_length=1, max_length=60)
    password: str = Field(min_length=6, max_length=128)


class LoginRequest(BaseModel):
    email_or_username: str
    password: str


class PreferencesUpdate(BaseModel):
    bio: str | None = None
    display_name: str | None = None
    avatar_color: str | None = None
    home_region: str | None = None
    city: str | None = None
    preferred_regions: list[str] | None = None
    favorite_artists: list[str] | None = None
    favorite_genres: list[str] | None = None
    favorite_languages: list[str] | None = None
    preferred_decades: list[str] | None = None
    preferred_moods: list[str] | None = None
    favorite_songs: list[str] | None = None
    onboarding_completed: bool | None = None


class PrivacySettingsUpdate(BaseModel):
    save_listening_history: bool | None = None
    private_session: bool | None = None
    allow_tastematch: bool | None = None
    show_public_activity: bool | None = None
    show_public_social: bool | None = None


class PrivacySettingsOut(BaseModel):
    user_id: str
    save_listening_history: bool = True
    private_session: bool = False
    allow_tastematch: bool = True
    show_public_activity: bool = True
    show_public_social: bool = True
    updated_at: str = ""


class UserProfileOut(BaseModel):
    id: str
    email: str | None = None
    username: str
    display_name: str
    bio: str = ""
    avatar_color: str = "#ff3b6b"
    home_region: str = "Pan-India"
    city: str = ""
    preferred_regions: list[str] = Field(default_factory=list)
    favorite_artists: list[str] = Field(default_factory=list)
    favorite_genres: list[str] = Field(default_factory=list)
    favorite_languages: list[str] = Field(default_factory=list)
    preferred_decades: list[str] = Field(default_factory=list)
    preferred_moods: list[str] = Field(default_factory=list)
    favorite_songs: list[str] = Field(default_factory=list)
    onboarding_completed: bool = False
    is_demo: bool = False
    created_at: str = ""


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserProfileOut
    privacy: PrivacySettingsOut


class TrackMoment(BaseModel):
    time_sec: int
    line: str
    mood_note: str = ""


class TrackOut(BaseModel):
    id: str
    external_source: str
    external_id: str
    title: str
    artist: str
    album: str = ""
    genre: str
    mood: str
    language: str
    region: str = "Pan-India"
    is_indian: bool = True
    chart_rank: int | None = None
    chart_source: str = ""
    category_tags: list[str] = Field(default_factory=list)
    decade: str
    release_year: int
    duration_sec: int
    highlight_start_sec: int = 0
    stream_url: str
    full_song_url: str | None = None
    youtube_video_id: str | None = None
    is_preview: bool = False
    state: str = ""
    artwork_url: str = ""
    license_note: str
    attribution_url: str = ""
    tags: list[str] = Field(default_factory=list)
    lyrics_moments: list[TrackMoment] = Field(default_factory=list)
    lyrics_licensed: bool = False
    synced_lyrics: list[TrackMoment] = Field(default_factory=list)
    trending_score: float = 0.0
    is_classic: bool = False
    liked_by_me: bool = False
    disliked_by_me: bool = False
    likes_count: int = 0
    comments_count: int = 0
    vibes_count: int = 0
    recommendation_reason: str | None = None


class InteractionCreate(BaseModel):
    track_id: str
    event_type: Literal[
        "play_start",
        "play_complete",
        "skip",
        "like",
        "unlike",
        "dislike",
        "save_playlist",
        "comment",
        "vibe_post",
        "share",
        "random_keep",
    ]
    listen_seconds: int = 0
    completion_ratio: float = 0.0
    time_of_day: Literal["morning", "afternoon", "evening", "late_night"] | None = None
    context_mode: str = "feed"


class CommentCreate(BaseModel):
    content: str = Field(min_length=1, max_length=500)
    timestamp_sec: int | None = None
    quote_line: str | None = None


class CommentOut(BaseModel):
    id: str
    track_id: str
    user_id: str
    username: str
    display_name: str
    avatar_color: str
    content: str
    timestamp_sec: int | None = None
    quote_line: str | None = None
    likes_count: int = 0
    created_at: str


class VibeCreate(BaseModel):
    vibe_name: str = Field(min_length=1, max_length=50)
    visual_preset: Literal["aurora", "vinyl_neon", "sunset_grain", "cyber_pulse", "midnight_rain"]
    palette: list[str] = Field(min_length=2, max_length=4)
    caption: str = Field(default="", max_length=160)


class VibeOut(BaseModel):
    id: str
    track_id: str
    user_id: str
    username: str
    display_name: str
    vibe_name: str
    visual_preset: str
    palette: list[str]
    caption: str
    created_at: str


class PlaylistCreate(BaseModel):
    title: str = Field(min_length=1, max_length=80)
    description: str = Field(default="", max_length=300)
    mood: str = "Chill"
    is_public: bool = True
    cover_gradient: str = "from-rose-500 via-fuchsia-600 to-indigo-700"
    initial_track_ids: list[str] = Field(default_factory=list)


class PlaylistOut(BaseModel):
    id: str
    owner_id: str | None = None
    owner_name: str = "AFTERHOURS Curated"
    title: str
    description: str
    mood: str
    is_public: bool
    is_mood_curated: bool
    cover_gradient: str
    track_count: int = 0
    tracks: list[TrackOut] = Field(default_factory=list)
    created_at: str = ""


class ShareCreate(BaseModel):
    track_id: str | None = None
    playlist_id: str | None = None
    recipient_id: str | None = None
    share_type: Literal["track", "quote_card", "playlist"] = "track"
    quote_text: str | None = None
    card_theme: str = "neon-noir"
    message: str = Field(default="", max_length=240)


class ShareOut(BaseModel):
    id: str
    sender_id: str
    sender_username: str
    sender_display_name: str
    recipient_id: str | None = None
    recipient_username: str | None = None
    track_id: str | None = None
    track_title: str | None = None
    track_artist: str | None = None
    track_artwork: str | None = None
    playlist_id: str | None = None
    playlist_title: str | None = None
    share_type: str
    quote_text: str | None = None
    card_theme: str
    share_slug: str
    message: str
    created_at: str


class DistributionItem(BaseModel):
    name: str
    percentage: float
    score: float
    count: int = 0
    color: str = "#ff3b6b"


class TasteSnapshotOut(BaseModel):
    period_label: str
    recorded_at: str
    archetype: str
    diversity_score: float
    dominant_genres: dict[str, float]
    dominant_moods: dict[str, float]
    preferred_decades: dict[str, float]
    preferred_languages: dict[str, float]


class ListeningPatterns(BaseModel):
    total_listens: int
    total_minutes: int
    liked_count: int
    playlist_count: int
    completion_rate: float
    exploration_score: float
    social_expressiveness: float
    peak_time_of_day: str
    time_of_day_distribution: list[DistributionItem]
    recent_interactions: list[dict[str, Any]] = Field(default_factory=list)


class TasteProfileOut(BaseModel):
    user: UserProfileOut
    privacy: PrivacySettingsOut
    archetype: str
    archetype_tagline: str
    archetype_badge: str
    indian_affinity_pct: float = 80.0
    international_affinity_pct: float = 20.0
    taste_tags: list[str]
    dominant_genres: list[DistributionItem]
    dominant_moods: list[DistributionItem]
    favorite_artists: list[DistributionItem]
    favorite_languages: list[DistributionItem]
    regional_preferences: list[DistributionItem] = Field(default_factory=list)
    preferred_decades: list[DistributionItem]
    listening_patterns: ListeningPatterns
    evolution: list[TasteSnapshotOut]
    recommended_tracks: list[TrackOut]
    recommended_playlists: list[PlaylistOut]
    data_points_count: int
    last_analyzed_at: str = ""
    signal_fingerprint: str = ""


class TasteMatchOut(BaseModel):
    user: UserProfileOut
    compatibility_score: float
    match_label: str
    shared_genres: list[str]
    shared_moods: list[str]
    shared_decades: list[str]
    shared_languages: list[str]
    shared_regions: list[str] = Field(default_factory=list)
    shared_artists: list[str]
    dimension_scores: dict[str, float]
    shared_tracks: list[TrackOut]
    bridge_tracks: list[TrackOut]
    is_following: bool = False
