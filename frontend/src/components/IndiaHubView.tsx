import React, { useEffect, useState } from "react";
import {
  Bookmark,
  Disc3,
  Flame,
  Heart,
  History,
  Info,
  Mic2,
  Music,
  Pause,
  Play,
  RefreshCw,
  Search,
  Share2,
  Sparkles,
  TrendingUp,
  Youtube,
} from "lucide-react";
import { api } from "../api/client";
import { useAudioPlayer } from "../context/AudioPlayerContext";
import type { SingerCard, Track } from "../types/music";

const HUB_CATEGORIES: Array<{ id: string; label: string; icon: React.FC<{ className?: string }> }> = [
  { id: "trending", label: "Trending in India", icon: Flame },
  { id: "reels", label: "Instagram Reels", icon: TrendingUp },
  { id: "youtube", label: "YouTube Trending", icon: Youtube },
  { id: "bollywood", label: "Bollywood Hits", icon: Music },
  { id: "punjabi", label: "Punjabi Hits", icon: Sparkles },
  { id: "indie", label: "Indian Indie", icon: Disc3 },
  { id: "old_is_gold", label: "Old Is Gold", icon: History },
  { id: "classics_90s_2000s", label: "90s & 2000s", icon: History },
  { id: "new_releases", label: "New Releases", icon: Sparkles },
  { id: "top_singers", label: "Top Singers", icon: Mic2 },
  { id: "rising_artists", label: "Rising Artists", icon: TrendingUp },
  { id: "regional", label: "Regional Music", icon: Music },
];

export const TrackCompactRow: React.FC<{
  track: Track;
  index?: number;
  isCurrent: boolean;
  isPlaying: boolean;
  onPlayFull: () => void;
  onLike: (t: Track) => void;
  onSave: (t: Track) => void;
  onShare: (t: Track) => void;
}> = ({ track, index, isCurrent, isPlaying, onPlayFull, onLike, onSave, onShare }) => {
  const isFullAudio = !track.is_preview || Boolean(track.full_song_url);

  return (
    <div
      className={`group flex items-center justify-between gap-3 rounded-2xl border p-3 transition ${
        isCurrent
          ? "border-orange-400/60 bg-orange-500/10"
          : "border-white/10 bg-white/[0.03] hover:border-white/25 hover:bg-white/[0.06]"
      }`}
    >
      <div className="flex min-w-0 flex-1 items-center gap-3">
        {index !== undefined && (
          <span className="w-6 text-center text-xs font-bold text-orange-300 tabular-nums">
            {track.chart_rank ? `#${track.chart_rank}` : index + 1}
          </span>
        )}
        <button onClick={onPlayFull} className="relative h-12 w-12 flex-shrink-0 overflow-hidden rounded-xl">
          <img
            src={track.artwork_url || "https://placehold.co/120x120/18182b/white?text=R"}
            alt={track.title}
            className="h-full w-full object-cover"
          />
          <span
            className={`absolute inset-0 flex items-center justify-center bg-black/50 transition ${
              isCurrent ? "opacity-100" : "opacity-0 group-hover:opacity-100"
            }`}
          >
            {isCurrent && isPlaying ? (
              <Pause className="h-5 w-5 text-white fill-current" />
            ) : (
              <Play className="h-5 w-5 text-white fill-current ml-0.5" />
            )}
          </span>
        </button>
        <div className="min-w-0 flex-1">
          <button onClick={onPlayFull} className="block truncate text-left text-sm font-semibold text-white hover:text-orange-300">
            {track.title}
          </button>
          <div className="truncate text-xs text-slate-400">
            {track.artist} • {track.language} • {track.genre}
          </div>
          <div className="mt-1 flex flex-wrap gap-1.5">
            <span
              className={`rounded-md px-1.5 py-0.5 text-[10px] font-semibold ${
                isFullAudio ? "bg-emerald-500/15 text-emerald-300" : "bg-amber-500/15 text-amber-200"
              }`}
            >
              {isFullAudio ? "Full Song" : "30s Preview"}
            </span>
            {(track.state || track.region) && (
              <span className="rounded-md bg-white/10 px-1.5 py-0.5 text-[10px] text-slate-300">
                {track.state || track.region}
              </span>
            )}
            {track.popularity_score && (
              <span className="rounded-md bg-rose-500/15 px-1.5 py-0.5 text-[10px] text-rose-200">
                Popularity {track.popularity_score}%
              </span>
            )}
          </div>
        </div>
      </div>

      <div className="flex items-center gap-1">
        <button
          onClick={() => onLike(track)}
          className={`rounded-xl p-2 transition ${
            track.liked_by_me ? "text-rose-400 bg-rose-500/15" : "text-slate-400 hover:bg-white/10 hover:text-white"
          }`}
        >
          <Heart className={`h-4 w-4 ${track.liked_by_me ? "fill-rose-500" : ""}`} />
        </button>
        <button
          onClick={() => onSave(track)}
          title="Save song"
          className="rounded-xl p-2 text-slate-400 hover:bg-white/10 hover:text-cyan-300 transition"
        >
          <Bookmark className="h-4 w-4" />
        </button>
        <button
          onClick={() => onShare(track)}
          title="Share song"
          className="rounded-xl p-2 text-slate-400 hover:bg-white/10 hover:text-amber-300 transition"
        >
          <Share2 className="h-4 w-4" />
        </button>
      </div>
    </div>
  );
};

export const IndiaHubView: React.FC<{
  onOpenStates: () => void;
  onLike: (t: Track) => void;
  onSave: (t: Track) => void;
  onShare: (t: Track) => void;
}> = ({ onOpenStates, onLike, onSave, onShare }) => {
  const { currentTrack, isPlaying, openFullSong, togglePlay } = useAudioPlayer();
  const [category, setCategory] = useState("trending");
  const [tracks, setTracks] = useState<Track[]>([]);
  const [singers, setSingers] = useState<SingerCard[]>([]);
  const [risingArtists, setRisingArtists] = useState<SingerCard[]>([]);
  const [selectedSinger, setSelectedSinger] = useState<string | null>(null);
  const [reelsTier, setReelsTier] = useState<"trending" | "rising" | "recently_viral">("trending");
  const [sourceInfo, setSourceInfo] = useState<{ label?: string; disclaimer?: string }>({});
  const [loading, setLoading] = useState(false);

  const [searchQ, setSearchQ] = useState("");
  const [searchResults, setSearchResults] = useState<Track[] | null>(null);

  const loadCategory = async (cat: string, singer?: string | null) => {
    setLoading(true);
    try {
      if (cat === "reels") {
        const res = await api.getReels(reelsTier);
        setTracks(res.tracks);
        setSourceInfo({ label: res.source_label, disclaimer: res.disclaimer });
      } else {
        const res = await api.getHub(cat, singer || undefined);
        setTracks(res.tracks);
        setSingers(res.singers || []);
        setRisingArtists(res.rising_artists || []);
        setSourceInfo({ label: res.source_label, disclaimer: res.disclaimer });
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadCategory(category, selectedSinger);
  }, [category, reelsTier, selectedSinger]);

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!searchQ.trim()) {
      setSearchResults(null);
      return;
    }
    setLoading(true);
    try {
      const res = await api.search(searchQ.trim());
      setSearchResults(res.tracks);
    } finally {
      setLoading(false);
    }
  };

  const handlePlay = (list: Track[], idx: number) => {
    const t = list[idx];
    if (currentTrack?.id === t.id) togglePlay();
    else openFullSong(t, list, idx);
  };

  return (
    <div className="space-y-5">
      {/* Search Bar */}
      <form onSubmit={handleSearch} className="flex gap-2">
        <div className="relative flex-1">
          <Search className="absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            value={searchQ}
            onChange={(e) => setSearchQ(e.target.value)}
            placeholder="Search any song, singer, Bollywood, Punjabi, Assamese, Tamil, Bhojpuri, or indie track..."
            className="w-full rounded-2xl border border-white/10 bg-white/[0.04] py-2.5 pl-10 pr-4 text-sm text-white outline-none focus:border-orange-400"
          />
        </div>
        <button
          type="submit"
          className="rounded-2xl bg-gradient-to-r from-orange-500 to-rose-500 px-5 py-2.5 text-sm font-semibold text-white"
        >
          Search
        </button>
        {searchResults && (
          <button
            type="button"
            onClick={() => {
              setSearchQ("");
              setSearchResults(null);
            }}
            className="rounded-2xl border border-white/15 px-3.5 py-2.5 text-xs text-slate-300"
          >
            Clear
          </button>
        )}
      </form>

      {searchResults && (
        <div className="rounded-3xl border border-orange-500/30 bg-white/[0.03] p-4 space-y-3">
          <h3 className="font-display text-base font-bold">
            Search Results ({searchResults.length})
          </h3>
          <div className="grid gap-2.5 md:grid-cols-2">
            {searchResults.map((t, idx) => (
              <TrackCompactRow
                key={t.id}
                track={t}
                isCurrent={currentTrack?.id === t.id}
                isPlaying={isPlaying}
                onPlayFull={() => handlePlay(searchResults, idx)}
                onLike={onLike}
                onSave={onSave}
                onShare={onShare}
              />
            ))}
          </div>
        </div>
      )}

      {/* 12 India Music Hub Category Pills */}
      <div className="flex flex-wrap gap-2">
        {HUB_CATEGORIES.map((item) => {
          const Icon = item.icon;
          const active = category === item.id;
          return (
            <button
              key={item.id}
              onClick={() => {
                setSelectedSinger(null);
                setCategory(item.id);
              }}
              className={`inline-flex items-center gap-1.5 rounded-2xl px-3.5 py-2 text-xs font-semibold transition ${
                active
                  ? "bg-white text-slate-950 shadow-lg"
                  : "border border-white/10 bg-white/[0.03] text-slate-300 hover:bg-white/10 hover:text-white"
              }`}
            >
              <Icon className={`h-3.5 w-3.5 ${active ? "text-orange-500" : ""}`} />
              {item.label}
            </button>
          );
        })}
      </div>

      {/* Instagram Reels Dedicated Section */}
      {category === "reels" && (
        <div className="rounded-3xl border border-rose-500/25 bg-gradient-to-r from-rose-500/15 via-orange-500/10 to-transparent p-5 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="font-display text-xl font-bold">Instagram Reels Music Trends 🇮🇳</h2>
              <p className="text-xs text-slate-300">{sourceInfo.label}</p>
            </div>
            <button
              onClick={async () => {
                setLoading(true);
                const res = await api.getReels(reelsTier, true);
                setTracks(res.tracks);
                setLoading(false);
              }}
              className="inline-flex items-center gap-1.5 rounded-xl border border-white/15 bg-white/10 px-3 py-1.5 text-xs font-semibold"
            >
              <RefreshCw className="h-3.5 w-3.5" /> Refresh Trends
            </button>
          </div>

          <div className="flex flex-wrap gap-2">
            {[
              { id: "trending", label: "Trending" },
              { id: "rising", label: "Rising" },
              { id: "recently_viral", label: "Recently Viral" },
            ].map((t) => (
              <button
                key={t.id}
                onClick={() => setReelsTier(t.id as typeof reelsTier)}
                className={`rounded-full px-4 py-1.5 text-xs font-semibold transition ${
                  reelsTier === t.id ? "bg-rose-500 text-white" : "bg-white/10 text-slate-200 hover:bg-white/20"
                }`}
              >
                {t.label}
              </button>
            ))}
          </div>

          {sourceInfo.disclaimer && (
            <div className="flex items-start gap-2 rounded-xl bg-black/30 p-3 text-xs text-slate-300">
              <Info className="h-4 w-4 text-cyan-300 flex-shrink-0 mt-0.5" />
              <span>{sourceInfo.disclaimer}</span>
            </div>
          )}
        </div>
      )}

      {/* YouTube Source Notice */}
      {category === "youtube" && sourceInfo.disclaimer && (
        <div className="rounded-2xl border border-white/10 bg-white/[0.03] p-4 flex items-start gap-2.5 text-xs text-slate-300">
          <Info className="h-4 w-4 text-rose-400 flex-shrink-0 mt-0.5" />
          <div>
            <div className="font-semibold text-white">{sourceInfo.label}</div>
            <div className="mt-0.5">{sourceInfo.disclaimer}</div>
          </div>
        </div>
      )}

      {/* Top Singers or Rising Artists Grid */}
      {(category === "top_singers" || category === "rising_artists") && (
        <div className="grid gap-3 sm:grid-cols-2 md:grid-cols-4">
          {(category === "top_singers" ? singers : risingArtists).map((s) => (
            <button
              key={s.name}
              onClick={() => setSelectedSinger(s.name)}
              className={`rounded-2xl border p-4 text-left transition ${
                selectedSinger === s.name
                  ? "border-orange-400 bg-orange-500/15"
                  : "border-white/10 bg-white/[0.03] hover:border-white/25"
              }`}
            >
              <div className="font-display text-base font-bold text-white">{s.name}</div>
              <div className="text-xs text-orange-300">{s.tag}</div>
              <div className="mt-1 text-[11px] text-slate-400">{s.language}</div>
            </button>
          ))}
        </div>
      )}

      {category === "regional" && (
        <div className="flex items-center justify-between rounded-2xl border border-orange-500/25 bg-orange-500/10 p-4">
          <div className="text-sm text-white">
            Explore music across <strong>all 28 Indian States</strong> — Assamese, Bihu, Bhojpuri, Rajasthani, Bengali, Tamil, Marathi & more.
          </div>
          <button
            onClick={onOpenStates}
            className="rounded-xl bg-orange-500 px-4 py-2 text-xs font-bold text-white hover:brightness-110 flex-shrink-0"
          >
            Browse 28 States →
          </button>
        </div>
      )}

      {/* Tracks Grid */}
      {loading ? (
        <div className="p-8 text-center text-sm text-slate-400">Loading music...</div>
      ) : (
        <div className="grid gap-3 md:grid-cols-2">
          {tracks.map((t, idx) => (
            <TrackCompactRow
              key={t.id}
              track={t}
              index={idx}
              isCurrent={currentTrack?.id === t.id}
              isPlaying={isPlaying}
              onPlayFull={() => handlePlay(tracks, idx)}
              onLike={onLike}
              onSave={onSave}
              onShare={onShare}
            />
          ))}
        </div>
      )}
    </div>
  );
};
