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
      className={`group flex items-center justify-between gap-3 rounded-2xl border p-3 transition ${
        isCurrent
          ? "border-rose-400/50 bg-rose-500/10"
          : "border-white/10 bg-white/[0.03] hover:border-white/20 hover:bg-white/[0.06]"
      }`}
    >
      <div className="flex min-w-0 flex-1 items-center gap-3">
        {rank !== undefined && (
          <span className="w-6 flex-shrink-0 text-center text-xs font-bold tabular-nums text-slate-400">
            {rank}
          </span>
        )}
        <button
          onClick={onPlay}
          aria-label={`Play ${track.title}`}
          className="relative h-12 w-12 flex-shrink-0 overflow-hidden rounded-xl bg-white/10"
        >
          <img
            src={track.artwork_url || "https://placehold.co/120x120/141428/white?text=AH"}
            alt={track.title}
            className="h-full w-full object-cover"
          />
          <div className="absolute inset-0 flex items-center justify-center bg-black/45 opacity-0 transition group-hover:opacity-100">
            {isCurrent && isPlaying ? (
              <Pause className="h-4 w-4 text-white" />
            ) : (
              <Play className="h-4 w-4 fill-current text-white" />
            )}
          </div>
        </button>

        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2">
            <button onClick={onPlay} className="truncate text-left text-sm font-semibold text-white hover:text-rose-200">
              {track.title}
            </button>
            {(track.full_song_url || !track.is_preview) && (
              <span className="flex-shrink-0 rounded-full bg-emerald-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-300">
                Full
              </span>
            )}
          </div>
          <div className="truncate text-xs text-slate-400">
            {track.artist} • {track.language || track.genre}
          </div>
        </div>
      </div>

      <div className="flex flex-shrink-0 items-center gap-1">
        <button
          onClick={() => onLike(track)}
          title="Like"
          className={`rounded-xl p-2 transition ${
            track.liked_by_me ? "text-rose-400" : "text-slate-400 hover:bg-white/10 hover:text-white"
          }`}
        >
          <Heart className={`h-4 w-4 ${track.liked_by_me ? "fill-current" : ""}`} />
        </button>
        <button
          onClick={() => onSave(track)}
          title="Save"
          className="rounded-xl p-2 text-slate-400 transition hover:bg-white/10 hover:text-cyan-300"
        >
          <Bookmark className="h-4 w-4" />
        </button>
        <button
          onClick={() => onShare(track)}
          title="Share"
          className="rounded-xl p-2 text-slate-400 transition hover:bg-white/10 hover:text-amber-300"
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
    <div className="mx-auto w-full max-w-5xl px-4 pb-32 pt-6 space-y-6">
      {/* Header & Refresh */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-2xl font-extrabold text-white">Discover</h1>
          <p className="text-xs text-slate-400">
            Bollywood Top Played & Trending Songs — {formatSyncTime(lastSyncAt)}
          </p>
        </div>

        <button
          onClick={handleRefreshAll}
          disabled={refreshing}
          className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/10 px-4 py-2 text-xs font-semibold text-white transition hover:bg-white/20 disabled:opacity-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${refreshing ? "animate-spin" : ""}`} />
          {refreshing ? "Updating..." : "Refresh Songs"}
        </button>
      </div>

      {/* Search */}
      <form onSubmit={handleSearch} className="flex gap-2">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-slate-400" />
          <input
            value={searchQ}
            onChange={(e) => {
              setSearchQ(e.target.value);
              if (!e.target.value.trim()) setSearchResults(null);
            }}
            placeholder="Search songs, singers, Bollywood hits..."
            className="w-full rounded-2xl border border-white/10 bg-white/[0.04] py-2.5 pl-10 pr-4 text-sm text-white placeholder-slate-500 outline-none focus:border-rose-400"
          />
        </div>
        <button
          type="submit"
          disabled={searching}
          className="rounded-2xl bg-gradient-to-r from-rose-500 to-violet-600 px-5 text-sm font-semibold text-white hover:brightness-110 transition disabled:opacity-50"
        >
          {searching ? "..." : "Search"}
        </button>
      </form>

      {/* Search Results */}
      {searchResults ? (
        <section className="space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="font-display text-base font-bold text-white">
              Results for “{searchQ}” ({searchResults.length})
            </h2>
            <button
              onClick={() => {
                setSearchQ("");
                setSearchResults(null);
              }}
              className="text-xs font-medium text-slate-400 hover:text-white"
            >
              Clear
            </button>
          </div>
          {searchResults.length === 0 ? (
            <div className="rounded-2xl border border-white/10 bg-white/[0.03] p-6 text-center text-sm text-slate-400">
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
          {/* Clean Category Pills */}
          <div className="flex gap-2 overflow-x-auto pb-1 no-scrollbar">
            {CATEGORIES.map((c) => {
              const Icon = c.icon;
              const active = category === c.id;
              return (
                <button
                  key={c.id}
                  onClick={() => setCategory(c.id)}
                  className={`inline-flex flex-shrink-0 items-center gap-1.5 rounded-full px-4 py-2 text-xs font-semibold transition ${
                    active
                      ? "bg-white text-slate-950 shadow-sm"
                      : "border border-white/10 bg-white/[0.04] text-slate-300 hover:bg-white/10 hover:text-white"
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
                <div key={i} className="h-20 animate-pulse rounded-2xl bg-white/[0.04]" />
              ))}
            </div>
          ) : category === "all" ? (
            <div className="space-y-8">
              {/* Section 1: Bollywood Top Played */}
              <section className="space-y-3">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <Music className="h-5 w-5 text-rose-400" />
                    <h2 className="font-display text-lg font-bold text-white">Bollywood Top Played</h2>
                  </div>
                  <button
                    onClick={() => setCategory("bollywood_top")}
                    className="text-xs font-semibold text-rose-300 hover:text-rose-200"
                  >
                    See all
                  </button>
                </div>

                <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 md:grid-cols-4">
                  {bollywoodTop.slice(0, 8).map((track, idx) => {
                    const isCurr = currentTrack?.id === track.id;
                    return (
                      <div
                        key={track.id}
                        className={`group rounded-2xl border p-3 transition ${
                          isCurr
                            ? "border-rose-400/50 bg-rose-500/10"
                            : "border-white/10 bg-white/[0.03] hover:border-white/20 hover:bg-white/[0.06]"
                        }`}
                      >
                        <button
                          onClick={() => playOrToggle(track, bollywoodTop, idx)}
                          className="relative mb-2.5 block aspect-square w-full overflow-hidden rounded-xl bg-white/10"
                        >
                          <img
                            src={track.artwork_url || "https://placehold.co/300x300/141428/white?text=AH"}
                            alt={track.title}
                            className="h-full w-full object-cover transition duration-300 group-hover:scale-105"
                          />
                          <span className="absolute left-2 top-2 rounded-full bg-black/70 px-2 py-0.5 text-[10px] font-bold text-white backdrop-blur-sm">
                            #{idx + 1}
                          </span>
                          <div className="absolute bottom-2 right-2 flex h-9 w-9 items-center justify-center rounded-full bg-white text-slate-950 shadow-lg transition group-hover:scale-105">
                            {isCurr && isPlaying ? (
                              <Pause className="h-4 w-4" />
                            ) : (
                              <Play className="h-4 w-4 fill-current ml-0.5" />
                            )}
                          </div>
                        </button>
                        <div className="truncate text-sm font-semibold text-white">{track.title}</div>
                        <div className="truncate text-xs text-slate-400">{track.artist}</div>
                        <div className="mt-2 flex items-center justify-between text-slate-400">
                          <span className="truncate text-[10px] text-slate-500">{track.language || "Hindi"}</span>
                          <div className="flex items-center gap-1">
                            <button
                              onClick={() => onLike(track)}
                              aria-label="Like"
                              className={`rounded-lg p-1 hover:bg-white/10 ${track.liked_by_me ? "text-rose-400" : ""}`}
                            >
                              <Heart className={`h-3.5 w-3.5 ${track.liked_by_me ? "fill-current" : ""}`} />
                            </button>
                            <button
                              onClick={() => onSave(track)}
                              aria-label="Save"
                              className="rounded-lg p-1 hover:bg-white/10 hover:text-cyan-300"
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
              <section className="space-y-3">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <Flame className="h-5 w-5 text-orange-400" />
                    <h2 className="font-display text-lg font-bold text-white">Trending Songs</h2>
                  </div>
                  <button
                    onClick={() => setCategory("trending")}
                    className="text-xs font-semibold text-orange-300 hover:text-orange-200"
                  >
                    See all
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
            <section className="space-y-3">
              <h2 className="font-display text-lg font-bold text-white">
                {CATEGORIES.find((c) => c.id === category)?.label}
              </h2>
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
