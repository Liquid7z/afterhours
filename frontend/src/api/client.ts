import type {
  ArtistEnrichment,
  AuthResponse,
  DiscoverResponse,
  DiscoverSectionResponse,
  FeedPageResponse,
  IndianStateInfo,
  MusicEvent,
  PrivacySettings,
  RadioStation,
  SingerCard,
  TasteMatch,
  TasteProfile,
  TasteRefreshResponse,
  Track,
  TrackMoment,
  UserProfile,
} from "../types/music";

const BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, "") || "";

function getToken(): string | null {
  return localStorage.getItem("afterhours_token");
}

export function setToken(token: string | null): void {
  if (token) localStorage.setItem("afterhours_token", token);
  else localStorage.removeItem("afterhours_token");
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getToken();
  const headers = new Headers(init.headers);
  if (!headers.has("Content-Type") && init.body) {
    headers.set("Content-Type", "application/json");
  }
  if (token) headers.set("Authorization", `Bearer ${token}`);
  const res = await fetch(`${BASE}${path}`, { ...init, headers });
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (data?.detail) msg = String(data.detail);
    } catch {
      // ignore
    }
    throw new Error(msg);
  }
  return (await res.json()) as T;
}

export const api = {
  health: () =>
    request<{
      status: string;
      brand: string;
      primary_market: string;
      storage_backend: string;
      music_sources: string[];
      youtube_live_enabled: boolean;
      cached_tracks: number;
      full_song_tracks: number;
    }>("/api/health"),

  signup: (payload: { email: string; username: string; display_name: string; password: string }) =>
    request<AuthResponse>("/api/auth/signup", { method: "POST", body: JSON.stringify(payload) }),

  login: (payload: { email_or_username: string; password: string }) =>
    request<AuthResponse>("/api/auth/login", { method: "POST", body: JSON.stringify(payload) }),

  demoLogin: () => request<AuthResponse>("/api/auth/demo", { method: "POST" }),

  getMe: () => request<{ user: UserProfile; privacy: PrivacySettings }>("/api/auth/me"),

  updatePreferences: (payload: Partial<UserProfile>) =>
    request<{ user: UserProfile }>("/api/me/preferences", { method: "PUT", body: JSON.stringify(payload) }),

  updatePrivacy: (payload: Partial<PrivacySettings>) =>
    request<PrivacySettings>("/api/me/privacy", { method: "PUT", body: JSON.stringify(payload) }),

  clearHistory: () => request<{ cleared: number }>("/api/me/history", { method: "DELETE" }),

  getFeed: (
    mode: "for_you" | "trending" | "full_songs" = "for_you",
    options?: { limit?: number; excludeIds?: string[]; sessionId?: string },
  ) => {
    const q = new URLSearchParams({ mode, limit: String(options?.limit ?? 12) });
    if (options?.excludeIds?.length) q.set("exclude_ids", options.excludeIds.join(","));
    if (options?.sessionId) q.set("session_id", options.sessionId);
    return request<FeedPageResponse>(`/api/music/feed?${q.toString()}`);
  },

  resetFeedCooldown: () => request<{ cleared: number }>("/api/music/feed/reset-cooldown", { method: "POST" }),

  discover: (section: string = "all", refresh = false) =>
    request<DiscoverResponse | DiscoverSectionResponse>(
      `/api/music/discover?section=${encodeURIComponent(section)}&refresh=${refresh}`,
    ),

  refreshCatalog: () =>
    request<{ updated_count: number; last_catalog_sync_at: string }>("/api/music/refresh-catalog", {
      method: "POST",
    }),

  getHub: (category: string, singer?: string) => {
    const q = new URLSearchParams({ category });
    if (singer) q.set("singer", singer);
    return request<{
      category: string;
      tracks: Track[];
      singers: SingerCard[];
      rising_artists: SingerCard[];
      source_label?: string;
      disclaimer?: string;
    }>(`/api/music/hub?${q.toString()}`);
  },

  getReels: (tier: "trending" | "rising" | "recently_viral", refresh = false) =>
    request<{
      tier: string;
      source_label: string;
      disclaimer: string;
      tracks: Track[];
    }>(`/api/music/reels?tier=${tier}&refresh=${refresh}`),

  getStates: () => request<{ count: number; states: IndianStateInfo[] }>("/api/music/states"),

  getStateMusic: (slug: string, refresh = false) =>
    request<{ state: IndianStateInfo; tracks: Track[] }>(
      `/api/music/states/${encodeURIComponent(slug)}?refresh=${refresh}`,
    ),

  search: (query: string) => request<{ tracks: Track[] }>(`/api/music/search?q=${encodeURIComponent(query)}`),

  recordInteraction: (payload: {
    track_id: string;
    event_type: string;
    listen_seconds?: number;
    completion_ratio?: number;
    context_mode?: string;
  }) => request<{ recorded: boolean; reason?: string }>("/api/interactions", { method: "POST", body: JSON.stringify(payload) }),

  likeTrack: (trackId: string) =>
    request<{ liked: boolean; likes_count: number }>(`/api/tracks/${encodeURIComponent(trackId)}/like`, { method: "POST" }),

  unlikeTrack: (trackId: string) =>
    request<{ liked: boolean; likes_count: number }>(`/api/tracks/${encodeURIComponent(trackId)}/like`, { method: "DELETE" }),

  dislikeTrack: (trackId: string) =>
    request<{ disliked: boolean }>(`/api/tracks/${encodeURIComponent(trackId)}/dislike`, { method: "POST" }),

  getTrackLyrics: (trackId: string) =>
    request<{
      track_id: string;
      lyrics_licensed: boolean;
      lyrics_source?: string;
      attribution?: string;
      plain_lyrics?: string;
      synced_lyrics: TrackMoment[];
      lyrics_moments: TrackMoment[];
    }>(`/api/tracks/${encodeURIComponent(trackId)}/lyrics`),

  getRadioStations: (tag = "bollywood", countryCode = "IN", limit = 12) =>
    request<{ tag: string; country_code: string; stations: RadioStation[]; source: string }>(
      `/api/radio/stations?tag=${encodeURIComponent(tag)}&country_code=${encodeURIComponent(countryCode)}&limit=${limit}`,
    ),

  getMusicEvents: (country = "IN", limit = 10) =>
    request<{ country: string; events: MusicEvent[] }>(
      `/api/events/music?country=${encodeURIComponent(country)}&limit=${limit}`,
    ),

  getArtistInfo: (artist: string) =>
    request<ArtistEnrichment>(`/api/music/artist-info?artist=${encodeURIComponent(artist)}`),

  getProvidersStatus: () =>
    request<{ cache_entries: number; providers: Array<Record<string, unknown>> }>("/api/providers/status"),

  saveTrack: (trackId: string) =>
    request<{ saved: boolean }>(`/api/tracks/${encodeURIComponent(trackId)}/save`, { method: "POST" }),

  getSavedTracks: () => request<{ tracks: Track[] }>("/api/me/saved"),

  getTasteProfile: () => request<TasteProfile>("/api/taste/profile"),

  refreshTaste: (options?: {
    force?: boolean;
    includeFeed?: boolean;
    feedMode?: "for_you" | "trending" | "full_songs";
    excludeIds?: string[];
  }) => {
    const q = new URLSearchParams();
    if (options?.force) q.set("force", "true");
    if (options?.includeFeed !== undefined) q.set("include_feed", String(options.includeFeed));
    if (options?.feedMode) q.set("feed_mode", options.feedMode);
    if (options?.excludeIds?.length) q.set("exclude_ids", options.excludeIds.join(","));
    const qs = q.toString();
    return request<TasteRefreshResponse>(`/api/taste/refresh${qs ? `?${qs}` : ""}`, { method: "POST" });
  },

  getTasteMatches: () => request<{ matches: TasteMatch[] }>("/api/taste/matches"),

  followUser: (targetUserId: string) =>
    request<{ following: boolean }>(`/api/users/${encodeURIComponent(targetUserId)}/follow`, { method: "POST" }),

  unfollowUser: (targetUserId: string) =>
    request<{ following: boolean }>(`/api/users/${encodeURIComponent(targetUserId)}/follow`, { method: "DELETE" }),
};
