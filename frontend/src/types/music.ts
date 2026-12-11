export interface TrackMoment {
  time_sec: number;
  line: string;
  mood_note: string;
}

export interface Track {
  id: string;
  canonical_id?: string;
  external_source: string;
  external_id: string;
  source_attribution?: string;
  available_sources?: string[];
  playback_availability?: "full" | "preview_30s" | string;
  title: string;
  artist: string;
  album: string;
  genre: string;
  mood: string;
  language: string;
  region: string;
  state: string;
  is_indian: boolean;
  chart_rank?: number | null;
  chart_source?: string;
  category_tags?: string[];
  decade: string;
  release_year: number;
  duration_sec: number;
  highlight_start_sec: number;
  stream_url: string;
  full_song_url?: string | null;
  youtube_video_id?: string | null;
  is_preview: boolean;
  artwork_url: string;
  license_note: string;
  attribution_url: string;
  tags: string[];
  lyrics_moments: TrackMoment[];
  lyrics_licensed?: boolean;
  synced_lyrics?: TrackMoment[];
  trending_score: number;
  popularity_score?: number;
  is_classic: boolean;
  liked_by_me: boolean;
  disliked_by_me?: boolean;
  likes_count: number;
  recommendation_reason?: string | null;
}

export interface FeedPageResponse {
  tracks: Track[];
  exhausted: boolean;
  cooldown_count: number;
  total_catalog: number;
  cooldown_hours: number;
}

export interface IndianStateInfo {
  slug: string;
  name: string;
  region: string;
  languages: string[];
  genres: string[];
  popular_singers: string[];
  emerging_talent: string[];
  query: string;
  culture_note: string;
}

export interface SingerCard {
  name: string;
  tag: string;
  language: string;
  query: string;
}

export interface UserProfile {
  id: string;
  email?: string | null;
  username: string;
  display_name: string;
  bio: string;
  avatar_color: string;
  home_region: string;
  city: string;
  preferred_regions: string[];
  favorite_artists: string[];
  favorite_genres: string[];
  favorite_languages: string[];
  preferred_decades: string[];
  preferred_moods: string[];
  favorite_songs: string[];
  onboarding_completed: boolean;
  is_demo: boolean;
  created_at: string;
}

export interface PrivacySettings {
  user_id: string;
  save_listening_history: boolean;
  private_session: boolean;
  allow_tastematch: boolean;
  show_public_activity: boolean;
  show_public_social: boolean;
  updated_at: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: UserProfile;
  privacy: PrivacySettings;
}

export interface DistributionItem {
  name: string;
  percentage: number;
  score: number;
  count: number;
  color: string;
}

export interface TasteProfile {
  user: UserProfile;
  privacy: PrivacySettings;
  archetype: string;
  archetype_tagline: string;
  archetype_badge: string;
  indian_affinity_pct: number;
  international_affinity_pct: number;
  taste_tags: string[];
  dominant_genres: DistributionItem[];
  dominant_moods: DistributionItem[];
  favorite_artists: DistributionItem[];
  favorite_languages: DistributionItem[];
  regional_preferences: DistributionItem[];
  preferred_decades: DistributionItem[];
  recommended_tracks: Track[];
  data_points_count: number;
  last_analyzed_at?: string;
  signal_fingerprint?: string;
}

export interface TasteRefreshResponse {
  refreshed: boolean;
  status: "recomputed" | "unchanged";
  last_analyzed_at: string;
  signal_fingerprint: string;
  profile: TasteProfile;
  feed_tracks?: Track[] | null;
  feed_exhausted?: boolean;
}

export interface TasteMatch {
  user: UserProfile;
  compatibility_score: number;
  match_label: string;
  shared_genres: string[];
  shared_moods: string[];
  shared_decades: string[];
  shared_languages: string[];
  shared_regions: string[];
  shared_artists: string[];
  bridge_tracks: Track[];
  is_following: boolean;
}

export interface DiscoverResponse {
  bollywood_top: Track[];
  trending: Track[];
  classics: Track[];
  indie: Track[];
  punjabi: Track[];
  regional: Track[];
  last_catalog_sync_at?: string | null;
}

export interface DiscoverSectionResponse {
  section: string;
  tracks: Track[];
  last_catalog_sync_at?: string | null;
}

export interface RadioStation {
  id: string;
  external_source: string;
  external_id: string;
  name: string;
  stream_url: string;
  homepage: string;
  favicon: string;
  country: string;
  language: string;
  codec: string;
  bitrate: number;
  tags: string[];
  source_attribution: string;
}

export interface MusicEvent {
  id: string;
  title: string;
  kind: string;
  city: string;
  country: string;
  venue: string;
  starts_at: string;
  ends_at: string;
  url: string;
  source: string;
}

export interface ArtistEnrichment {
  artist: string;
  country: string;
  area: string;
  mbid: string;
  genre: string;
  mood: string;
  bio: string;
  image_url: string;
  banner_url: string;
  tags: string[];
  similar_artists: Array<{ name: string; match: number; url: string }>;
  sources: string[];
}
