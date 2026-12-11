import React, { useEffect, useRef, useState } from "react";
import {
  Bookmark,
  ChevronDown,
  ChevronUp,
  Disc3,
  Heart,
  Pause,
  Play,
  Share2,
  Sparkles,
} from "lucide-react";
import { useAudioPlayer } from "../context/AudioPlayerContext";
import type { Track } from "../types/music";

const CARD_GRADIENTS = [
  "from-[#2d0f24] via-[#121024] to-[#090910]",
  "from-[#0c2430] via-[#131229] to-[#08080f]",
  "from-[#2c190a] via-[#1a1025] to-[#08080f]",
  "from-[#1b1236] via-[#0e1b2c] to-[#07070d]",
];

function fmt(sec: number): string {
  const s = Math.max(0, Math.floor(sec));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

export const ScrollDiscoveryView: React.FC<{
  tracks: Track[];
  feedMode: "for_you" | "trending" | "full_songs";
  onChangeMode: (m: "for_you" | "trending" | "full_songs") => void;
  onLike: (t: Track) => void;
  onSave: (t: Track) => void;
  onShare: (t: Track) => void;
}> = ({ tracks, feedMode, onChangeMode, onLike, onSave, onShare }) => {
  const {
    currentTrack,
    isPlaying,
    playbackMode,
    playHighlight,
    openFullSong,
    togglePlay,
  } = useAudioPlayer();

  const containerRef = useRef<HTMLDivElement | null>(null);
  const [activeIdx, setActiveIdx] = useState(0);
  const [savedSet, setSavedSet] = useState<Set<string>>(new Set());
  const [burstId, setBurstId] = useState<string | null>(null);

  useEffect(() => {
    setActiveIdx(0);
    if (containerRef.current) {
      containerRef.current.scrollTo({ top: 0, behavior: "smooth" });
    }
  }, [feedMode, tracks.length]);

  useEffect(() => {
    const root = containerRef.current;
    if (!root || tracks.length === 0) return;

    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting && entry.intersectionRatio >= 0.65) {
            const idx = Number((entry.target as HTMLElement).dataset.idx || 0);
            setActiveIdx(idx);
            const t = tracks[idx];
            if (t && currentTrack?.id !== t.id) {
              playHighlight(t, tracks, idx);
            }
          }
        }
      },
      { root, threshold: 0.65 },
    );

    const cards = root.querySelectorAll("[data-idx]");
    cards.forEach((el) => observer.observe(el));
    return () => observer.disconnect();
  }, [tracks]);

  const scrollToIndex = (idx: number) => {
    const root = containerRef.current;
    if (!root) return;
    const bounded = Math.max(0, Math.min(idx, tracks.length - 1));
    const el = root.querySelector(`[data-idx="${bounded}"]`) as HTMLElement | null;
    if (el) {
      el.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  };

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement)?.tagName;
      if (tag === "INPUT" || tag === "TEXTAREA") return;
      if (e.code === "ArrowDown") {
        e.preventDefault();
        scrollToIndex(activeIdx + 1);
      } else if (e.code === "ArrowUp") {
        e.preventDefault();
        scrollToIndex(activeIdx - 1);
      } else if (e.code === "Space") {
        e.preventDefault();
        togglePlay();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [activeIdx, togglePlay, tracks.length]);

  return (
    <div className="relative h-[calc(100vh-8.5rem)] lg:h-[calc(100vh-6rem)] w-full overflow-hidden rounded-3xl border border-white/15 bg-[#090910] shadow-2xl">
      {/* Top Feed Mode Switcher */}
      <div className="absolute top-4 left-4 right-4 z-20 flex flex-wrap items-center justify-between gap-2 pointer-events-none">
        <div className="pointer-events-auto flex rounded-full border border-white/15 bg-black/55 p-1 text-xs font-semibold backdrop-blur-xl">
          {[
            { id: "for_you", label: "For You" },
            { id: "trending", label: "Trending India" },
            { id: "full_songs", label: "Full Songs" },
          ].map((m) => (
            <button
              key={m.id}
              onClick={() => onChangeMode(m.id as typeof feedMode)}
              className={`rounded-full px-3.5 py-1.5 transition ${
                feedMode === m.id ? "bg-orange-500 text-white shadow" : "text-slate-300 hover:text-white"
              }`}
            >
              {m.label}
            </button>
          ))}
        </div>

        <div className="pointer-events-auto hidden sm:flex items-center gap-1.5 rounded-full border border-white/15 bg-black/55 px-3 py-1.5 text-[11px] text-slate-300 backdrop-blur-xl">
          <span>Scroll ↑↓ • Auto 30s Highlight • Tap Song for Full Playback</span>
        </div>
      </div>

      {/* Vertical Snap Scroll Feed */}
      <div
        ref={containerRef}
        className="h-full w-full snap-y snap-mandatory overflow-y-scroll scroll-smooth"
      >
        {tracks.length === 0 ? (
          <div className="flex h-full items-center justify-center text-sm text-slate-400">
            Loading songs for your scroll feed...
          </div>
        ) : (
          tracks.map((track, idx) => {
            const isActive = currentTrack?.id === track.id;
            const isFullAudio = !track.is_preview || Boolean(track.full_song_url);
            const grad = CARD_GRADIENTS[idx % CARD_GRADIENTS.length];

            return (
              <section
                key={track.id}
                data-idx={idx}
                onDoubleClick={() => {
                  if (!track.liked_by_me) onLike(track);
                  setBurstId(track.id);
                  setTimeout(() => setBurstId(null), 650);
                }}
                className={`relative flex h-full w-full snap-start snap-always flex-col justify-end bg-gradient-to-b ${grad} p-5 sm:p-8`}
              >
                {/* Blurred Artwork Atmospheric Backdrop */}
                {track.artwork_url && (
                  <img
                    src={track.artwork_url}
                    alt=""
                    className="pointer-events-none absolute inset-0 h-full w-full object-cover opacity-20 blur-3xl scale-110"
                  />
                )}

                {burstId === track.id && (
                  <div className="pointer-events-none absolute inset-0 z-30 flex items-center justify-center">
                    <Heart className="h-24 w-24 fill-rose-500 text-rose-400 animate-ping" />
                  </div>
                )}

                {/* Center Artwork (Tap to open Full Song) */}
                <div className="relative z-10 my-auto flex flex-col items-center justify-center">
                  <button
                    onClick={() => openFullSong(track, tracks, idx)}
                    className="group relative overflow-hidden rounded-3xl border border-white/20 shadow-2xl transition hover:scale-[1.02]"
                  >
                    <img
                      src={track.artwork_url || "https://placehold.co/500x500/18182b/white?text=AFTERHOURS"}
                      alt={track.title}
                      className="h-60 w-60 sm:h-72 sm:w-72 object-cover"
                    />
                    <span className="absolute inset-0 flex flex-col items-center justify-center bg-black/45 opacity-0 group-hover:opacity-100 transition">
                      <Play className="h-12 w-12 text-white fill-current mb-1" />
                      <span className="rounded-full bg-white/20 px-3 py-1 text-xs font-semibold text-white backdrop-blur-md">
                        {isFullAudio ? `Listen Full Song (${fmt(track.duration_sec)})` : "Open Song Player"}
                      </span>
                    </span>
                  </button>

                  <div className="mt-4 flex items-center gap-2">
                    <button
                      onClick={() => {
                        if (isActive) togglePlay();
                        else playHighlight(track, tracks, idx);
                      }}
                      className="inline-flex items-center gap-2 rounded-full bg-white px-5 py-2 text-xs font-bold text-slate-950 shadow-lg hover:scale-105 transition"
                    >
                      {isActive && isPlaying ? (
                        <>
                          <Pause className="h-3.5 w-3.5 fill-current" />
                          {playbackMode === "full" ? "Playing Full Song" : "Playing 30s Highlight"}
                        </>
                      ) : (
                        <>
                          <Play className="h-3.5 w-3.5 fill-current" /> Play Highlight
                        </>
                      )}
                    </button>

                    <button
                      onClick={() => openFullSong(track, tracks, idx)}
                      className={`inline-flex items-center gap-1.5 rounded-full px-4 py-2 text-xs font-bold transition ${
                        isFullAudio
                          ? "bg-emerald-500 text-slate-950 hover:brightness-110"
                          : "border border-white/25 bg-black/45 text-white hover:bg-white/15"
                      }`}
                    >
                      <Disc3 className="h-3.5 w-3.5" />
                      {isFullAudio ? `Full Song (${fmt(track.duration_sec)})` : "Song Details"}
                    </button>
                  </div>
                </div>

                {/* Bottom Info + Right Action Rail */}
                <div className="relative z-10 flex items-end justify-between gap-4 pb-2">
                  <div className="min-w-0 flex-1 space-y-2">
                    {track.recommendation_reason && (
                      <span className="inline-flex items-center gap-1 rounded-full bg-white/10 px-2.5 py-1 text-[11px] font-medium text-orange-200 backdrop-blur-md">
                        <Sparkles className="h-3 w-3 text-orange-400" />
                        {track.recommendation_reason}
                      </span>
                    )}
                    <h2
                      onClick={() => openFullSong(track, tracks, idx)}
                      className="cursor-pointer font-display text-2xl sm:text-3xl font-extrabold text-white truncate hover:text-orange-300"
                    >
                      {track.title}
                    </h2>
                    <p className="text-sm sm:text-base font-medium text-slate-200 truncate">{track.artist}</p>
                    <div className="flex flex-wrap gap-1.5 text-[11px]">
                      <span className="rounded-full bg-orange-500/25 px-2.5 py-0.5 font-semibold text-orange-200">
                        {track.language}
                      </span>
                      <span className="rounded-full bg-white/15 px-2.5 py-0.5 text-white">{track.genre}</span>
                      {(track.state || track.region) && (
                        <span className="rounded-full bg-white/10 px-2.5 py-0.5 text-slate-200">
                          {track.state || track.region}
                        </span>
                      )}
                      <span
                        className={`rounded-full px-2.5 py-0.5 font-semibold ${
                          isFullAudio ? "bg-emerald-500/20 text-emerald-200" : "bg-amber-500/20 text-amber-200"
                        }`}
                      >
                        {isFullAudio ? "Full Song Authorised" : "30s Official Preview"}
                      </span>
                    </div>
                  </div>

                  {/* Right Vertical Controls */}
                  <div className="flex flex-col items-center gap-3">
                    <button
                      onClick={() => scrollToIndex(idx - 1)}
                      disabled={idx === 0}
                      className="rounded-full border border-white/15 bg-black/45 p-2 text-white hover:bg-white/15 disabled:opacity-30"
                    >
                      <ChevronUp className="h-4 w-4" />
                    </button>

                    <button onClick={() => onLike(track)} className="flex flex-col items-center gap-0.5">
                      <span
                        className={`flex h-11 w-11 items-center justify-center rounded-full border transition ${
                          track.liked_by_me
                            ? "border-rose-500 bg-rose-500/25 text-rose-400"
                            : "border-white/15 bg-black/45 text-white hover:bg-white/15"
                        }`}
                      >
                        <Heart className={`h-5 w-5 ${track.liked_by_me ? "fill-rose-500" : ""}`} />
                      </span>
                      <span className="text-[11px] font-semibold text-slate-200">{track.likes_count}</span>
                    </button>

                    <button
                      onClick={() => {
                        onSave(track);
                        setSavedSet((prev) => new Set(prev).add(track.id));
                      }}
                      className="flex flex-col items-center gap-0.5"
                    >
                      <span
                        className={`flex h-11 w-11 items-center justify-center rounded-full border transition ${
                          savedSet.has(track.id)
                            ? "border-cyan-400 bg-cyan-500/25 text-cyan-300"
                            : "border-white/15 bg-black/45 text-white hover:bg-white/15"
                        }`}
                      >
                        <Bookmark className={`h-5 w-5 ${savedSet.has(track.id) ? "fill-cyan-300" : ""}`} />
                      </span>
                      <span className="text-[11px] font-semibold text-slate-200">
                        {savedSet.has(track.id) ? "Saved" : "Save"}
                      </span>
                    </button>

                    <button onClick={() => onShare(track)} className="flex flex-col items-center gap-0.5">
                      <span className="flex h-11 w-11 items-center justify-center rounded-full border border-white/15 bg-black/45 text-white hover:bg-white/15">
                        <Share2 className="h-5 w-5 text-amber-300" />
                      </span>
                      <span className="text-[11px] font-semibold text-slate-200">Share</span>
                    </button>

                    <button
                      onClick={() => scrollToIndex(idx + 1)}
                      disabled={idx === tracks.length - 1}
                      className="rounded-full border border-white/15 bg-black/45 p-2 text-white hover:bg-white/15 disabled:opacity-30"
                    >
                      <ChevronDown className="h-4 w-4" />
                    </button>
                  </div>
                </div>
              </section>
            );
          })
        )}
      </div>
    </div>
  );
};
