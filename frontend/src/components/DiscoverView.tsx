import React, { useEffect, useState } from "react";
import {
  Bookmark,
  Disc3,
  Flame,
  Heart,
  History,
  Music,
  Pause,
  Play,
  RefreshCw,
  Search,
  Share2,
  Sparkles,
  TrendingUp,
} from "lucide-react";
import { api } from "../api/client";
import { useAudioPlayer } from "../context/AudioPlayerContext";
import type { DiscoverResponse, DiscoverSectionResponse, Track } from "../types/music";

type DiscoverCategory = "all" | "bollywood_top" | "trending" | "classics" | "indie" | "punjabi" | "regional";

const CATEGORIES: Array<{ id: DiscoverCategory; label: string; icon: React.FC<{ className?: string }> }> = [
  { id: "all", label: "All", icon: Sparkles },
  { id: "bollywood_top", label: "Bollywood Top Played", icon: Music },
  { id: "trending", label: "Trending Songs", icon: Flame },
  { id: "classics", label: "90s & 2000s", icon: History },
  { id: "indie", label: "Indie", icon: Disc3 },
  { id: "punjabi", label: "Punjabi", icon: TrendingUp },
  { id: "regional", label: "Regional", icon: Music },
];

function formatSyncTime(iso?: string | null): string {
  if (!iso) return "Auto-updated";
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) return "Auto-updated";
  const diffMin = Math.max(0, Math.round((Date.now() - parsed.getTime()) / 60000));
  if (diffMin < 1) return "Updated just now";
  if (diffMin < 60) return `Updated ${diffMin}m ago`;
  return `Updated ${parsed.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}`;
}

const TrackRow: React.FC<{
  track: Track;
  rank?: number;
  isCurrent: boolean;
  isPlaying: boolean;
  onPlay: () => void;
  onLike: (t: Track) => void;
  onSave: (t: Track) => void;
  onShare: (t: Track) => void;
}> = ({ track, rank, isCurrent, isPlaying, onPlay, onLike, onSave, onShare }) => {
  return (
    <div
      className={`group flex items-center justify-between gap-3 rounded-xl border p-3 transition ${
        isCurrent
          ? "border-[#C8A253]/55 bg-[#C8A253]/10"
          : "border-[#F4EFE6]/10 bg-[#14120F] hover:border-[#C8A253]/30 hover:bg-[#191612]"
      }`}
    >
      <div className="flex min-w-0 flex-1 items-center gap-3.5">
        {rank !== undefined && (
          <span
            className={`w-6 flex-shrink-0 text-center font-display text-sm font-semibold italic tabular-nums ${
              rank <= 3 ? "text-[#C8A253]" : "text-[#8A8174]"
            }`}
          >
            {String(rank).padStart(2, "0")}
          </span>
        )}
        <button
          onClick={onPlay}
          aria-label={`Play ${track.title}`}
          className="relative h-12 w-12 flex-shrink-0 overflow-hidden rounded-lg border border-[#F4EFE6]/10 bg-[#1E1B16]"
        >
          <img
            src={track.artwork_url || "https://placehold.co/120x120/171512/F4EFE6?text=AH"}
            alt={track.title}
            className="h-full w-full object-cover"
          />
          <div className="absolute inset-0 flex items-center justify-center bg-[#0A0908]/60 opacity-0 transition group-hover:opacity-100">
            {isCurrent && isPlaying ? (
              <Pause className="h-4 w-4 text-[#C8A253]" />
            ) : (
              <Play className="h-4 w-4 fill-current text-[#F4EFE6]" />
            )}
          </div>
        </button>

        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2">
            <button
              onClick={onPlay}
              className="truncate text-left text-sm font-semibold text-[#F4EFE6] hover:text-[#C8A253] transition"
            >
              {track.title}
            </button>
            {(track.full_song_url || !track.is_preview) && (
              <span className="flex-shrink-0 rounded-full border border-[#6F8F72]/35 bg-[#6F8F72]/15 px-2 py-0.5 text-[10px] font-medium tracking-wide text-[#A5C7A8]">
                Full
              </span>
            )}
          </div>
          <div className="truncate text-xs text-[#A89F91]">
            {track.artist} • {track.language || track.genre}
          </div>
        </div>
      </div>

      <div className="flex flex-shrink-0 items-center gap-1">
        <button
          onClick={() => onLike(track)}
          title="Like"
          className={`rounded-lg p-2 transition ${
            track.liked_by_me
              ? "text-[#C96B74]"
              : "text-[#A89F91] hover:bg-[#F4EFE6]/[0.06] hover:text-[#F4EFE6]"
          }`}
        >
          <Heart className={`h-4 w-4 ${track.liked_by_me ? "fill-current" : ""}`} />
        </button>
        <button
          onClick={() => onSave(track)}
          title="Save"
          className="rounded-lg p-2 text-[#A89F91] transition hover:bg-[#F4EFE6]/[0.06] hover:text-[#C8A253]"
        >
          <Bookmark className="h-4 w-4" />
        </button>
        <button
          onClick={() => onShare(track)}
          title="Share"
          className="rounded-lg p-2 text-[#A89F91] transition hover:bg-[#F4EFE6]/[0.06] hover:text-[#F4EFE6]"
        >
          <Share2 className="h-4 w-4" />
        </button>
      </div>
    </div>
  );
};

export const DiscoverView: React.FC<{
  onLike: (t: Track) => void;
  onSave: (t: Track) => void;
  onShare: (t: Track) => void;
}> = ({ onLike, onSave, onShare }) => {
  const { currentTrack, isPlaying, openFullSong, togglePlay } = useAudioPlayer();

  const [category, setCategory] = useState<DiscoverCategory>("all");
  const [bollywoodTop, setBollywoodTop] = useState<Track[]>([]);
  const [trendingSongs, setTrendingSongs] = useState<Track[]>([]);
  const [sectionTracks, setSectionTracks] = useState<Track[]>([]);
  const [lastSyncAt, setLastSyncAt] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);

  const [searchQ, setSearchQ] = useState("");
  const [searchResults, setSearchResults] = useState<Track[] | null>(null);
  const [searching, setSearching] = useState(false);

  const loadDiscover = async (cat: DiscoverCategory, forceRefresh = false) => {
    if (forceRefresh) setRefreshing(true);
    else setLoading(true);
    try {
      const data = await api.discover(cat, forceRefresh);
      setLastSyncAt(data.last_catalog_sync_at || null);
      if (cat === "all") {
        const allData = data as DiscoverResponse;
        setBollywoodTop(allData.bollywood_top || []);
        setTrendingSongs(allData.trending || []);
      } else {
        const secData = data as DiscoverSectionResponse;
        setSectionTracks(secData.tracks || []);
      }
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  };

  useEffect(() => {
    void loadDiscover(category);
  }, [category]);

  const handleRefreshAll = async () => {
    setRefreshing(true);
    try {
      const syncRes = await api.refreshCatalog();
      setLastSyncAt(syncRes.last_catalog_sync_at);
      await loadDiscover(category, false);
    } finally {
      setRefreshing(false);
    }
  };

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    const q = searchQ.trim();
    if (!q) {
      setSearchResults(null);
      return;
    }
    setSearching(true);
    try {
      const res = await api.search(q);
      setSearchResults(res.tracks);
    } finally {
      setSearching(false);
    }
  };

  const playOrToggle = (track: Track, list: Track[], index: number) => {
    if (currentTrack?.id === track.id) {
      togglePlay();
    } else {
      openFullSong(track, list, index);
    }
  };

  return (
    <div className="mx-auto w-full max-w-5xl px-4 pb-32 pt-6 space-y-7">
      {/* Editorial Header & Sync Status */}
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-[#C8A253]/15 pb-5">
        <div>
          <span className="block text-[10px] font-semibold uppercase tracking-[0.26em] text-[#C8A253]">
            Curated Selection
          </span>
          <h1 className="font-display text-3xl sm:text-4xl font-semibold text-[#F4EFE6]">Discover</h1>
          <p className="mt-0.5 text-xs text-[#A89F91]">
            Bollywood Top Played &amp; Trending Songs — {formatSyncTime(lastSyncAt)}
          </p>
        </div>

        <button
          onClick={handleRefreshAll}
          disabled={refreshing}
          className="inline-flex items-center gap-2 rounded-full border border-[#C8A253]/35 bg-[#171512] px-4 py-2 text-xs font-medium text-[#F4EFE6] transition hover:border-[#C8A253] hover:bg-[#C8A253]/10 disabled:opacity-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 text-[#C8A253] ${refreshing ? "animate-spin" : ""}`} />
          {refreshing ? "Updating..." : "Refresh Songs"}
        </button>
      </div>

      {/* Classic Search Bar */}
      <form onSubmit={handleSearch} className="flex gap-2.5">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-4 top-3 h-4 w-4 text-[#8A8174]" />
          <input
            value={searchQ}
            onChange={(e) => {
              setSearchQ(e.target.value);
              if (!e.target.value.trim()) setSearchResults(null);
            }}
            placeholder="Search songs, singers, Bollywood hits..."
            className="w-full rounded-xl border border-[#F4EFE6]/10 bg-[#14120F] py-2.5 pl-11 pr-4 text-sm text-[#F4EFE6] placeholder-[#787065] outline-none focus:border-[#C8A253]/60 transition"
          />
        </div>
        <button
          type="submit"
          disabled={searching}
          className="rounded-xl bg-[#C8A253] px-5 text-xs font-bold uppercase tracking-wider text-[#0A0908] hover:bg-[#D8B568] transition disabled:opacity-50"
        >
          {searching ? "..." : "Search"}
        </button>
      </form>

      {/* Search Results */}
      {searchResults ? (
        <section className="space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="font-display text-2xl font-semibold text-[#F4EFE6]">
              Results for &ldquo;{searchQ}&rdquo; ({searchResults.length})
            </h2>
            <button
              onClick={() => {
                setSearchQ("");
                setSearchResults(null);
              }}
              className="text-xs font-medium text-[#C8A253] hover:text-[#F4EFE6]"
            >
              Clear
            </button>
          </div>
          {searchResults.length === 0 ? (
            <div className="rounded-xl border border-[#F4EFE6]/10 bg-[#14120F] p-8 text-center text-sm text-[#A89F91]">
              No matching tracks found. Try another song or singer.
            </div>
          ) : (
            <div className="grid gap-2.5 md:grid-cols-2">
              {searchResults.map((track, idx) => (
                <TrackRow
                  key={track.id}
                  track={track}
                  isCurrent={currentTrack?.id === track.id}
                  isPlaying={isPlaying}
                  onPlay={() => playOrToggle(track, searchResults, idx)}
                  onLike={onLike}
                  onSave={onSave}
                  onShare={onShare}
                />
              ))}
            </div>
          )}
        </section>
      ) : (
        <>
          {/* Understated Editorial Category Filter Pills */}
          <div className="flex gap-2 overflow-x-auto pb-1 no-scrollbar">
            {CATEGORIES.map((c) => {
              const Icon = c.icon;
              const active = category === c.id;
              return (
                <button
                  key={c.id}
                  onClick={() => setCategory(c.id)}
                  className={`inline-flex flex-shrink-0 items-center gap-1.5 rounded-full px-4 py-2 text-xs font-medium transition ${
                    active
                      ? "bg-[#C8A253] text-[#0A0908] font-semibold shadow-sm"
                      : "border border-[#F4EFE6]/10 bg-[#14120F] text-[#A89F91] hover:border-[#C8A253]/35 hover:text-[#F4EFE6]"
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" />
                  {c.label}
                </button>
              );
            })}
          </div>

          {loading ? (
            <div className="grid gap-3 md:grid-cols-2">
              {Array.from({ length: 6 }).map((_, i) => (
                <div key={i} className="h-20 animate-pulse rounded-xl bg-[#161411]" />
              ))}
            </div>
          ) : category === "all" ? (
            <div className="space-y-10">
              {/* Section 1: Bollywood Top Played */}
              <section className="space-y-4">
                <div className="flex items-end justify-between border-b border-[#F4EFE6]/10 pb-2.5">
                  <div className="flex items-center gap-2.5">
                    <Music className="h-4 w-4 text-[#C8A253]" />
                    <h2 className="font-display text-2xl font-semibold text-[#F4EFE6]">Bollywood Top Played</h2>
                  </div>
                  <button
                    onClick={() => setCategory("bollywood_top")}
                    className="text-xs font-medium tracking-wide text-[#C8A253] hover:text-[#F4EFE6] transition"
                  >
                    View all →
                  </button>
                </div>

                <div className="grid grid-cols-2 gap-3.5 sm:grid-cols-3 md:grid-cols-4">
                  {bollywoodTop.slice(0, 8).map((track, idx) => {
                    const isCurr = currentTrack?.id === track.id;
                    return (
                      <div
                        key={track.id}
                        className={`group rounded-xl border p-3 transition ${
                          isCurr
                            ? "border-[#C8A253]/60 bg-[#C8A253]/10"
                            : "border-[#F4EFE6]/10 bg-[#14120F] hover:border-[#C8A253]/35 hover:bg-[#191612]"
                        }`}
                      >
                        <button
                          onClick={() => playOrToggle(track, bollywoodTop, idx)}
                          className="relative mb-3 block aspect-square w-full overflow-hidden rounded-lg border border-[#F4EFE6]/10 bg-[#1D1A15]"
                        >
                          <img
                            src={track.artwork_url || "https://placehold.co/300x300/171512/F4EFE6?text=AH"}
                            alt={track.title}
                            className="h-full w-full object-cover transition duration-500 group-hover:scale-105"
                          />
                          <span className="absolute left-2 top-2 rounded-full border border-[#C8A253]/40 bg-[#0A0908]/85 px-2.5 py-0.5 font-display text-[11px] font-semibold italic text-[#C8A253] backdrop-blur-sm">
                            No. {String(idx + 1).padStart(2, "0")}
                          </span>
                          <div className="absolute bottom-2.5 right-2.5 flex h-9 w-9 items-center justify-center rounded-full bg-[#F4EFE6] text-[#0A0908] shadow-lg transition group-hover:scale-105 group-hover:bg-[#C8A253]">
                            {isCurr && isPlaying ? (
                              <Pause className="h-4 w-4" />
                            ) : (
                              <Play className="h-4 w-4 fill-current ml-0.5" />
                            )}
                          </div>
                        </button>
                        <div className="truncate font-display text-base font-semibold text-[#F4EFE6]">
                          {track.title}
                        </div>
                        <div className="truncate text-xs text-[#A89F91]">{track.artist}</div>
                        <div className="mt-2.5 flex items-center justify-between border-t border-[#F4EFE6]/[0.06] pt-2 text-[#8A8174]">
                          <span className="truncate text-[10px] uppercase tracking-wider">
                            {track.language || "Hindi"}
                          </span>
                          <div className="flex items-center gap-1">
                            <button
                              onClick={() => onLike(track)}
                              aria-label="Like"
                              className={`rounded-md p-1 hover:bg-[#F4EFE6]/10 ${
                                track.liked_by_me ? "text-[#C96B74]" : ""
                              }`}
                            >
                              <Heart className={`h-3.5 w-3.5 ${track.liked_by_me ? "fill-current" : ""}`} />
                            </button>
                            <button
                              onClick={() => onSave(track)}
                              aria-label="Save"
                              className="rounded-md p-1 hover:bg-[#F4EFE6]/10 hover:text-[#C8A253]"
                            >
                              <Bookmark className="h-3.5 w-3.5" />
                            </button>
                          </div>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </section>

              {/* Section 2: Trending Songs */}
              <section className="space-y-4">
                <div className="flex items-end justify-between border-b border-[#F4EFE6]/10 pb-2.5">
                  <div className="flex items-center gap-2.5">
                    <Flame className="h-4 w-4 text-[#C8A253]" />
                    <h2 className="font-display text-2xl font-semibold text-[#F4EFE6]">Trending Songs</h2>
                  </div>
                  <button
                    onClick={() => setCategory("trending")}
                    className="text-xs font-medium tracking-wide text-[#C8A253] hover:text-[#F4EFE6] transition"
                  >
                    View all →
                  </button>
                </div>

                <div className="grid gap-2.5 md:grid-cols-2">
                  {trendingSongs.slice(0, 12).map((track, idx) => (
                    <TrackRow
                      key={track.id}
                      track={track}
                      rank={idx + 1}
                      isCurrent={currentTrack?.id === track.id}
                      isPlaying={isPlaying}
                      onPlay={() => playOrToggle(track, trendingSongs, idx)}
                      onLike={onLike}
                      onSave={onSave}
                      onShare={onShare}
                    />
                  ))}
                </div>
              </section>
            </div>
          ) : (
            <section className="space-y-4">
              <div className="border-b border-[#F4EFE6]/10 pb-2.5">
                <h2 className="font-display text-2xl font-semibold text-[#F4EFE6]">
                  {CATEGORIES.find((c) => c.id === category)?.label}
                </h2>
              </div>
              <div className="grid gap-2.5 md:grid-cols-2">
                {sectionTracks.map((track, idx) => (
                  <TrackRow
                    key={track.id}
                    track={track}
                    rank={idx + 1}
                    isCurrent={currentTrack?.id === track.id}
                    isPlaying={isPlaying}
                    onPlay={() => playOrToggle(track, sectionTracks, idx)}
                    onLike={onLike}
                    onSave={onSave}
                    onShare={onShare}
                  />
                ))}
              </div>
            </section>
          )}
        </>
      )}
    </div>
  );
};
