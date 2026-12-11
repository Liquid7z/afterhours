import React, { useEffect, useState } from "react";
import { MapPin, Mic2, RefreshCw, Search, Sparkles } from "lucide-react";
import { api } from "../api/client";
import { useAudioPlayer } from "../context/AudioPlayerContext";
import type { IndianStateInfo, Track } from "../types/music";
import { TrackCompactRow } from "./IndiaHubView";

const REGIONS = ["All", "North India", "South India", "East India", "Northeast India", "West India", "Central India"];

export const IndianStatesView: React.FC<{
  onLike: (t: Track) => void;
  onSave: (t: Track) => void;
  onShare: (t: Track) => void;
}> = ({ onLike, onSave, onShare }) => {
  const { currentTrack, isPlaying, openFullSong, togglePlay } = useAudioPlayer();
  const [states, setStates] = useState<IndianStateInfo[]>([]);
  const [regionFilter, setRegionFilter] = useState("All");
  const [query, setQuery] = useState("");
  const [selectedSlug, setSelectedSlug] = useState("assam");
  const [activeState, setActiveState] = useState<IndianStateInfo | null>(null);
  const [tracks, setTracks] = useState<Track[]>([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    api.getStates().then((res) => setStates(res.states));
  }, []);

  const loadState = async (slug: string, refresh = false) => {
    setLoading(true);
    try {
      const res = await api.getStateMusic(slug, refresh);
      setActiveState(res.state);
      setTracks(res.tracks);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadState(selectedSlug);
  }, [selectedSlug]);

  const filteredStates = states.filter((s) => {
    const matchRegion = regionFilter === "All" || s.region === regionFilter;
    const q = query.trim().toLowerCase();
    const matchQ =
      !q ||
      s.name.toLowerCase().includes(q) ||
      s.languages.some((l) => l.toLowerCase().includes(q)) ||
      s.genres.some((g) => g.toLowerCase().includes(q)) ||
      s.popular_singers.some((p) => p.toLowerCase().includes(q));
    return matchRegion && matchQ;
  });

  return (
    <div className="space-y-6">
      <div className="rounded-3xl border border-orange-500/25 bg-gradient-to-r from-orange-500/15 via-rose-500/10 to-transparent p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="font-display text-2xl font-bold">All 28 Indian States Music 🇮🇳</h2>
            <p className="text-xs text-slate-300">
              Explore Assamese & Bihu, Punjabi, Bengali, Bhojpuri, Rajasthani, Marathi, Tamil, Telugu, Malayalam, Kannada, Gujarati & every state’s regional music.
            </p>
          </div>
          <div className="relative w-full sm:w-64">
            <Search className="absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Filter state, language, singer..."
              className="w-full rounded-xl border border-white/15 bg-black/30 py-2 pl-8 pr-3 text-xs text-white outline-none focus:border-orange-400"
            />
          </div>
        </div>

        <div className="flex flex-wrap gap-1.5">
          {REGIONS.map((r) => (
            <button
              key={r}
              onClick={() => setRegionFilter(r)}
              className={`rounded-full px-3 py-1 text-xs font-medium transition ${
                regionFilter === r ? "bg-orange-500 text-white" : "bg-white/10 text-slate-200 hover:bg-white/20"
              }`}
            >
              {r}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap gap-2 max-h-40 overflow-y-auto pr-1">
          {filteredStates.map((s) => (
            <button
              key={s.slug}
              onClick={() => setSelectedSlug(s.slug)}
              className={`rounded-xl px-3 py-1.5 text-xs font-semibold transition ${
                selectedSlug === s.slug
                  ? "bg-white text-slate-950 shadow"
                  : "border border-white/10 bg-black/30 text-slate-200 hover:bg-white/10"
              }`}
            >
              {s.name}
            </button>
          ))}
        </div>
      </div>

      {/* Selected State Spotlight */}
      {activeState && (
        <div className="rounded-3xl border border-white/15 bg-white/[0.03] p-5 space-y-4">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="space-y-1.5">
              <div className="flex flex-wrap items-center gap-2">
                <span className="inline-flex items-center gap-1 rounded-full bg-orange-500/20 px-3 py-1 text-xs font-semibold text-orange-200">
                  <MapPin className="h-3.5 w-3.5" /> {activeState.name} • {activeState.region}
                </span>
                {activeState.languages.map((l) => (
                  <span key={l} className="rounded-full bg-white/10 px-2.5 py-1 text-xs text-white">
                    {l}
                  </span>
                ))}
              </div>
              <p className="text-sm text-slate-300">{activeState.culture_note}</p>
            </div>
            <button
              onClick={() => loadState(activeState.slug, true)}
              className="inline-flex items-center gap-1.5 rounded-xl border border-white/15 bg-white/5 px-3 py-2 text-xs font-semibold hover:bg-white/10"
            >
              <RefreshCw className="h-3.5 w-3.5" /> Refresh Songs
            </button>
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <div className="rounded-2xl bg-black/25 p-3.5 border border-white/10">
              <div className="flex items-center gap-1.5 text-xs font-semibold text-orange-300 mb-1.5">
                <Mic2 className="h-3.5 w-3.5" /> Popular Regional Singers
              </div>
              <div className="flex flex-wrap gap-1.5">
                {activeState.popular_singers.map((singer) => (
                  <span key={singer} className="rounded-lg bg-white/10 px-2.5 py-1 text-xs text-white">
                    {singer}
                  </span>
                ))}
              </div>
            </div>
            <div className="rounded-2xl bg-black/25 p-3.5 border border-white/10">
              <div className="flex items-center gap-1.5 text-xs font-semibold text-cyan-300 mb-1.5">
                <Sparkles className="h-3.5 w-3.5" /> Emerging Talent & Styles
              </div>
              <div className="flex flex-wrap gap-1.5">
                {[...activeState.emerging_talent, ...activeState.genres].map((item) => (
                  <span key={item} className="rounded-lg bg-cyan-500/10 px-2.5 py-1 text-xs text-cyan-200">
                    {item}
                  </span>
                ))}
              </div>
            </div>
          </div>

          {loading ? (
            <div className="p-6 text-center text-sm text-slate-400">Loading {activeState.name} songs...</div>
          ) : (
            <div className="grid gap-3 md:grid-cols-2">
              {tracks.map((t, idx) => (
                <TrackCompactRow
                  key={t.id}
                  track={t}
                  index={idx}
                  isCurrent={currentTrack?.id === t.id}
                  isPlaying={isPlaying}
                  onPlayFull={() => {
                    if (currentTrack?.id === t.id) togglePlay();
                    else openFullSong(t, tracks, idx);
                  }}
                  onLike={onLike}
                  onSave={onSave}
                  onShare={onShare}
                />
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
};
