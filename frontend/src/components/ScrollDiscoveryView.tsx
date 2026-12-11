import React, { useEffect, useRef, useState } from "react";
import {
  Bookmark,
  ChevronDown,
  ChevronUp,
  Compass,
  Disc3,
  ExternalLink,
  Heart,
  ListMusic,
  Loader2,
  MoreHorizontal,
  Music2,
  Pause,
  Play,
  RefreshCw,
  RotateCcw,
  Share2,
  Sparkles,
  ThumbsDown,
  X,
} from "lucide-react";
import { api } from "../api/client";
import { useAudioPlayer } from "../context/AudioPlayerContext";
import type { Track, TrackMoment } from "../types/music";

const CARD_BACKDROPS = [
  "from-[#221912] via-[#12100E] to-[#0A0908]",
  "from-[#1B1822] via-[#111014] to-[#0A0908]",
  "from-[#24161A] via-[#131011] to-[#0A0908]",
  "from-[#141D1B] via-[#101211] to-[#0A0908]",
];

function fmt(sec: number): string {
  const s = Math.max(0, Math.floor(sec));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

export const ScrollDiscoveryView: React.FC<{
  tracks: Track[];
  feedMode: "for_you" | "trending" | "full_songs";
  exhausted: boolean;
  loadingMore: boolean;
  onChangeMode: (m: "for_you" | "trending" | "full_songs") => void;
  onLoadMore: () => void;
  onResetCooldown: () => void;
  onOpenHub: () => void;
  onLike: (t: Track) => void;
  onDislike: (t: Track) => void;
  onSave: (t: Track) => void;
  onShare: (t: Track) => void;
}> = ({
  tracks,
  feedMode,
  exhausted,
  loadingMore,
  onChangeMode,
  onLoadMore,
  onResetCooldown,
  onOpenHub,
  onLike,
  onDislike,
  onSave,
  onShare,
}) => {
  const {
    currentTrack,
    queue,
    isPlaying,
    isBuffering,
    currentTime,
    duration,
    audioError,
    playbackMode,
    playHighlight,
    openFullSong,
    togglePlay,
    retryPlayback,
    seekTo,
  } = useAudioPlayer();

  const containerRef = useRef<HTMLDivElement | null>(null);
  const [activeIdx, setActiveIdx] = useState(0);
  const [savedSet, setSavedSet] = useState<Set<string>>(new Set());
  const [burstId, setBurstId] = useState<string | null>(null);
  const [lyricsModalTrack, setLyricsModalTrack] = useState<Track | null>(null);
  const [moreTrack, setMoreTrack] = useState<Track | null>(null);
  const [showQueue, setShowQueue] = useState(false);
  const [lyricsCache, setLyricsCache] = useState<
    Record<string, { licensed: boolean; source?: string; attribution?: string; synced: TrackMoment[]; moments: TrackMoment[] }>
  >({});

  // Reset scroll index when feed mode changes or tracks completely reset
  const firstTrackId = tracks[0]?.id;
  useEffect(() => {
    setActiveIdx(0);
    if (containerRef.current) {
      containerRef.current.scrollTo({ top: 0, behavior: "auto" });
    }
  }, [feedMode, firstTrackId]);

  // Fetch lyrics metadata once for active track
  useEffect(() => {
    const active = tracks[activeIdx];
    if (!active || lyricsCache[active.id]) return;
    if (active.lyrics_licensed && active.synced_lyrics?.length) {
      setLyricsCache((prev) => ({
        ...prev,
        [active.id]: { licensed: true, synced: active.synced_lyrics || [], moments: active.lyrics_moments || [] },
      }));
      return;
    }
    api
      .getTrackLyrics(active.id)
      .then((res) => {
        setLyricsCache((prev) => ({
          ...prev,
          [active.id]: {
            licensed: res.lyrics_licensed,
            source: res.lyrics_source,
            attribution: res.attribution,
            synced: res.synced_lyrics || [],
            moments: res.lyrics_moments || [],
          },
        }));
      })
      .catch(() => {});
  }, [activeIdx, tracks]);

  // IntersectionObserver: auto-play snapped song card + paginate seamlessly near end
  useEffect(() => {
    const root = containerRef.current;
    if (!root || tracks.length === 0) return;

    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting && entry.intersectionRatio >= 0.65) {
            const idx = Number((entry.target as HTMLElement).dataset.idx ?? -1);
            if (idx < 0 || idx >= tracks.length) continue;
            setActiveIdx(idx);
            const t = tracks[idx];
            if (t && currentTrack?.id !== t.id) {
              playHighlight(t, tracks, idx);
            }
            if (idx >= tracks.length - 3 && !exhausted && !loadingMore) {
              onLoadMore();
            }
          }
        }
      },
      { root, threshold: 0.65 },
    );

    const cards = root.querySelectorAll("[data-idx]");
    cards.forEach((el) => observer.observe(el));
    return () => observer.disconnect();
  }, [tracks, currentTrack?.id, exhausted, loadingMore, onLoadMore, playHighlight]);

  const scrollToIndex = (idx: number) => {
    const root = containerRef.current;
    if (!root) return;
    const bounded = Math.max(0, Math.min(idx, tracks.length));
    const el = root.querySelector(`[data-idx="${bounded}"]`) as HTMLElement | null;
    if (el) el.scrollIntoView({ behavior: "smooth", block: "start" });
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

  const getLinesForTrack = (t: Track) => {
    const cached = lyricsCache[t.id];
    const licensed = cached?.licensed ?? Boolean(t.lyrics_licensed);
    const synced = cached?.synced?.length ? cached.synced : t.synced_lyrics || [];
    const lines = synced.length > 0 ? synced : cached?.moments || t.lyrics_moments || [];
    const attribution =
      cached?.attribution ||
      (licensed
        ? "Licensed Time-Synced Lyrics"
        : synced.length > 0
          ? "Community Lyrics • LRCLIB / Lyrics.ovh"
          : "Track Story & Listening Cues");
    return { licensed, hasLyrics: synced.length > 0, attribution, lines };
  };

  const getActiveLineIndex = (lines: TrackMoment[], timeSec: number) => {
    if (!lines.length) return 0;
    let active = 0;
    for (let i = 0; i < lines.length; i++) {
      if (timeSec >= lines[i].time_sec) active = i;
    }
    return active;
  };

  return (
    <div className="relative h-[calc(100dvh-4rem)] lg:h-[calc(100dvh-2rem)] w-full overflow-hidden rounded-none sm:rounded-2xl border-0 sm:border border-[#C8A253]/20 bg-[#0A0908] shadow-2xl">
      {/* Top Floating Mode Selector */}
      <div className="absolute top-3.5 left-3.5 right-3.5 z-20 flex items-center justify-between gap-2 pointer-events-none">
        <div className="pointer-events-auto flex rounded-full border border-[#C8A253]/25 bg-[#0A0908]/75 p-1 text-xs font-medium backdrop-blur-xl">
          {[
            { id: "for_you", label: "For You" },
            { id: "trending", label: "Trending" },
            { id: "full_songs", label: "Full Songs" },
          ].map((m) => (
            <button
              key={m.id}
              onClick={() => onChangeMode(m.id as typeof feedMode)}
              className={`rounded-full px-3.5 py-1.5 transition ${
                feedMode === m.id
                  ? "bg-[#C8A253] text-[#0A0908] font-semibold shadow"
                  : "text-[#C5BEB2] hover:text-[#F4EFE6]"
              }`}
            >
              {m.label}
            </button>
          ))}
        </div>

        {tracks.length > 0 && (
          <div className="pointer-events-auto rounded-full border border-[#C8A253]/20 bg-[#0A0908]/75 px-3 py-1 text-[11px] font-medium text-[#C5BEB2] backdrop-blur-xl tabular-nums">
            {Math.min(activeIdx + 1, tracks.length)} / {tracks.length}
            {loadingMore ? " • Loading..." : ""}
          </div>
        )}
      </div>

      {/* Full-Screen Snap Vertical Feed */}
      <div ref={containerRef} className="h-full w-full snap-y snap-mandatory overflow-y-scroll scroll-smooth">
        {tracks.length === 0 && !exhausted ? (
          <div className="flex h-full flex-col items-center justify-center gap-3 text-sm text-[#A89F91]">
            <Loader2 className="h-7 w-7 animate-spin text-[#C8A253]" />
            <span>Curating your personalized AFTERHOURS stream...</span>
          </div>
        ) : (
          tracks.map((track, idx) => {
            const isActive = currentTrack?.id === track.id;
            const isFullAudio = !track.is_preview || Boolean(track.full_song_url);
            const grad = CARD_BACKDROPS[idx % CARD_BACKDROPS.length];
            const { hasLyrics, lines } = getLinesForTrack(track);
            const activeLineIdx = isActive ? getActiveLineIndex(lines, currentTime) : 0;
            const windowStart = Math.max(0, activeLineIdx - 1);
            const rollingLines = lines.slice(windowStart, windowStart + 3);

            return (
              <section
                key={track.id}
                data-idx={idx}
                onDoubleClick={() => {
                  if (!track.liked_by_me) onLike(track);
                  setBurstId(track.id);
                  setTimeout(() => setBurstId(null), 650);
                }}
                className={`relative flex h-full w-full snap-start snap-always flex-col justify-between overflow-hidden bg-gradient-to-b ${grad} px-4 pb-4 pt-16 sm:px-8 sm:pb-7 sm:pt-16`}
              >
                {/* Breathing Atmospheric Artwork Background */}
                {track.artwork_url && (
                  <img
                    src={track.artwork_url}
                    alt=""
                    className={`pointer-events-none absolute inset-0 h-full w-full object-cover opacity-25 blur-3xl transition-transform duration-1000 ${
                      isActive && isPlaying ? "animate-float-slow scale-110" : "scale-105"
                    }`}
                  />
                )}
                <div className="pointer-events-none absolute inset-0 bg-gradient-to-t from-black/85 via-black/25 to-black/45" />

                {burstId === track.id && (
                  <div className="pointer-events-none absolute inset-0 z-30 flex items-center justify-center">
                    <Heart className="h-24 w-24 fill-rose-500 text-rose-400 animate-ping" />
                  </div>
                )}

                {/* Center Stage: Artwork + Tap Play/Pause + Animated Synced Lyrics */}
                <div className="relative z-10 my-auto flex flex-col items-center justify-center gap-4">
                  <button
                    onClick={() => {
                      if (isActive) togglePlay();
                      else playHighlight(track, tracks, idx);
                    }}
                    className="group relative overflow-hidden rounded-2xl border border-[#C8A253]/30 shadow-[0_24px_70px_rgba(0,0,0,0.75)] transition-transform duration-300 hover:scale-[1.02]"
                  >
                    <img
                      src={track.artwork_url || "https://placehold.co/500x500/171512/F4EFE6?text=AFTERHOURS"}
                      alt={track.title}
                      className="h-52 w-52 sm:h-68 sm:w-68 object-cover"
                    />
                    <span
                      className={`absolute inset-0 flex items-center justify-center bg-[#0A0908]/45 transition ${
                        isActive && (isBuffering || !isPlaying) ? "opacity-100" : "opacity-0 group-hover:opacity-100"
                      }`}
                    >
                      {isActive && isBuffering ? (
                        <Loader2 className="h-11 w-11 animate-spin text-[#C8A253]" />
                      ) : isActive && isPlaying ? (
                        <Pause className="h-12 w-12 text-[#F4EFE6] fill-current" />
                      ) : (
                        <Play className="h-12 w-12 text-[#F4EFE6] fill-current ml-1" />
                      )}
                    </span>
                  </button>

                  {/* Error / Retry pill if stream failed */}
                  {isActive && audioError && (
                    <button
                      onClick={retryPlayback}
                      className="inline-flex items-center gap-1.5 rounded-full border border-[#C8A253]/40 bg-[#C8A253]/15 px-3.5 py-1 text-xs font-medium text-[#F4EFE6]"
                    >
                      <RefreshCw className="h-3.5 w-3.5 text-[#C8A253]" /> {audioError}
                    </button>
                  )}

                  {/* Animated Rolling Lyrics / Track Story */}
                  <button
                    onClick={() => setLyricsModalTrack(track)}
                    className="w-full max-w-md rounded-2xl border border-[#C8A253]/20 bg-[#0A0908]/50 px-5 py-3 text-center backdrop-blur-md hover:border-[#C8A253]/40 hover:bg-[#0A0908]/65 transition"
                  >
                    <div className="mb-1.5 flex items-center justify-center gap-1.5 text-[10px] font-semibold uppercase tracking-[0.22em] text-[#A89F91]">
                      <Music2 className="h-3 w-3 text-[#C8A253]" />
                      {hasLyrics ? "Synced Lyrics • Tap to expand" : "Track Story • Tap for cues"}
                    </div>
                    <div className="space-y-1">
                      {rollingLines.map((m, rIdx) => {
                        const realIdx = windowStart + rIdx;
                        const activeLine = realIdx === activeLineIdx;
                        return (
                          <p
                            key={`${m.time_sec}-${realIdx}`}
                            className={`transition-all duration-300 ${
                              activeLine
                                ? "font-display text-lg sm:text-xl font-semibold italic text-[#F4EFE6]"
                                : "text-xs text-[#A89F91]/65 truncate"
                            }`}
                          >
                            {m.line}
                          </p>
                        );
                      })}
                    </div>
                  </button>
                </div>

                {/* Bottom Track Metadata + Scrubber + Classic Vertical Action Rail */}
                <div className="relative z-10 space-y-3">
                  <div className="flex items-end justify-between gap-4">
                    <div className="min-w-0 flex-1 space-y-1.5">
                      {track.recommendation_reason && (
                        <span className="inline-flex items-center gap-1 rounded-full border border-[#C8A253]/25 bg-[#0A0908]/60 px-2.5 py-0.5 text-[11px] font-medium text-[#E5C989] backdrop-blur-md">
                          <Sparkles className="h-3 w-3 text-[#C8A253]" />
                          {track.recommendation_reason}
                        </span>
                      )}
                      <h2
                        onClick={() => openFullSong(track, tracks, idx)}
                        className="cursor-pointer font-display text-3xl sm:text-4xl font-semibold text-[#F4EFE6] truncate hover:text-[#C8A253] transition"
                      >
                        {track.title}
                      </h2>
                      <p className="text-sm sm:text-base font-medium text-[#D6CFC3] truncate">{track.artist}</p>

                      <div className="flex flex-wrap items-center gap-1.5 pt-0.5 text-[11px]">
                        <span className="rounded-full border border-[#C8A253]/30 bg-[#C8A253]/15 px-2.5 py-0.5 font-medium text-[#E5C989]">
                          {track.language}
                        </span>
                        <span className="rounded-full bg-[#F4EFE6]/10 px-2.5 py-0.5 text-[#F4EFE6]">{track.genre}</span>
                        {(track.state || track.region) && (
                          <span className="rounded-full bg-[#F4EFE6]/10 px-2.5 py-0.5 text-[#D6CFC3]">
                            {track.state || track.region}
                          </span>
                        )}
                        <button
                          onClick={() => openFullSong(track, tracks, idx)}
                          className={`inline-flex items-center gap-1 rounded-full px-3 py-0.5 font-semibold transition ${
                            isFullAudio
                              ? "bg-[#C8A253] text-[#0A0908] hover:bg-[#D8B568]"
                              : "border border-[#F4EFE6]/25 bg-[#F4EFE6]/10 text-[#F4EFE6] hover:bg-[#F4EFE6]/20"
                          }`}
                        >
                          <Disc3 className="h-3 w-3" />
                          {isFullAudio ? `Open Full Song (${fmt(track.duration_sec)})` : "Open Song Player"}
                        </button>
                      </div>
                    </div>

                    {/* Right-Hand Vertical Action Rail */}
                    <div className="flex flex-col items-center gap-2.5">
                      <button
                        onClick={() => scrollToIndex(idx - 1)}
                        disabled={idx === 0}
                        className="rounded-full border border-[#F4EFE6]/15 bg-[#0A0908]/60 p-2 text-[#F4EFE6] hover:border-[#C8A253]/40 disabled:opacity-30"
                        aria-label="Previous song"
                      >
                        <ChevronUp className="h-4 w-4" />
                      </button>

                      <button onClick={() => onLike(track)} className="flex flex-col items-center gap-0.5">
                        <span
                          className={`flex h-11 w-11 items-center justify-center rounded-full border transition ${
                            track.liked_by_me
                              ? "border-[#C96B74] bg-[#9F4A54]/30 text-[#E58D96]"
                              : "border-[#F4EFE6]/15 bg-[#0A0908]/60 text-[#F4EFE6] hover:border-[#C8A253]/40"
                          }`}
                        >
                          <Heart className={`h-5 w-5 ${track.liked_by_me ? "fill-current" : ""}`} />
                        </span>
                        <span className="text-[11px] font-medium text-[#D6CFC3] tabular-nums">{track.likes_count}</span>
                      </button>

                      <button onClick={() => setLyricsModalTrack(track)} className="flex flex-col items-center gap-0.5">
                        <span className="flex h-11 w-11 items-center justify-center rounded-full border border-[#F4EFE6]/15 bg-[#0A0908]/60 text-[#F4EFE6] hover:border-[#C8A253]/40">
                          <Music2 className="h-5 w-5 text-[#C8A253]" />
                        </span>
                        <span className="text-[11px] font-medium text-[#D6CFC3]">Lyrics</span>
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
                              ? "border-[#C8A253] bg-[#C8A253]/25 text-[#E5C989]"
                              : "border-[#F4EFE6]/15 bg-[#0A0908]/60 text-[#F4EFE6] hover:border-[#C8A253]/40"
                          }`}
                        >
                          <Bookmark className={`h-5 w-5 ${savedSet.has(track.id) ? "fill-current" : ""}`} />
                        </span>
                        <span className="text-[11px] font-medium text-[#D6CFC3]">
                          {savedSet.has(track.id) ? "Saved" : "Save"}
                        </span>
                      </button>

                      <button onClick={() => onShare(track)} className="flex flex-col items-center gap-0.5">
                        <span className="flex h-11 w-11 items-center justify-center rounded-full border border-[#F4EFE6]/15 bg-[#0A0908]/60 text-[#F4EFE6] hover:border-[#C8A253]/40">
                          <Share2 className="h-5 w-5 text-[#D6CFC3]" />
                        </span>
                        <span className="text-[11px] font-medium text-[#D6CFC3]">Share</span>
                      </button>

                      <button onClick={() => setMoreTrack(track)} className="flex flex-col items-center gap-0.5">
                        <span className="flex h-11 w-11 items-center justify-center rounded-full border border-[#F4EFE6]/15 bg-[#0A0908]/60 text-[#F4EFE6] hover:border-[#C8A253]/40">
                          <MoreHorizontal className="h-5 w-5" />
                        </span>
                      </button>

                      <button
                        onClick={() => scrollToIndex(idx + 1)}
                        className="rounded-full border border-[#F4EFE6]/15 bg-[#0A0908]/60 p-2 text-[#F4EFE6] hover:border-[#C8A253]/40"
                        aria-label="Next song"
                      >
                        <ChevronDown className="h-4 w-4" />
                      </button>
                    </div>
                  </div>

                  {/* Integrated Audio Progress Scrubber */}
                  <div className="flex items-center gap-3 rounded-xl border border-[#C8A253]/20 bg-[#0A0908]/65 px-3.5 py-2 backdrop-blur-md">
                    <button
                      onClick={() => {
                        if (isActive) togglePlay();
                        else playHighlight(track, tracks, idx);
                      }}
                      className="flex h-8 w-8 flex-shrink-0 items-center justify-center rounded-full bg-[#F4EFE6] text-[#0A0908] hover:bg-[#C8A253] transition"
                    >
                      {isActive && isPlaying ? (
                        <Pause className="h-3.5 w-3.5 fill-current" />
                      ) : (
                        <Play className="h-3.5 w-3.5 fill-current ml-0.5" />
                      )}
                    </button>
                    <span className="w-9 text-[11px] text-[#D6CFC3] tabular-nums">
                      {isActive ? fmt(currentTime) : fmt(track.highlight_start_sec || 0)}
                    </span>
                    <input
                      type="range"
                      min={0}
                      max={Math.max(1, isActive ? duration : track.duration_sec)}
                      value={isActive ? Math.min(currentTime, duration) : track.highlight_start_sec || 0}
                      onChange={(e) => {
                        if (!isActive) playHighlight(track, tracks, idx);
                        seekTo(Number(e.target.value));
                      }}
                      className="h-1 flex-1 cursor-pointer accent-[#C8A253]"
                    />
                    <span className="w-9 text-right text-[11px] text-[#D6CFC3] tabular-nums">
                      {fmt(isActive ? duration : track.duration_sec)}
                    </span>
                    <span className="hidden sm:inline-block rounded-md border border-[#F4EFE6]/10 bg-[#F4EFE6]/[0.06] px-2 py-0.5 text-[10px] font-medium text-[#D6CFC3]">
                      {isActive && playbackMode === "full" ? "Full" : "30s Highlight"}
                    </span>
                  </div>
                </div>
              </section>
            );
          })
        )}

        {/* Meaningful Empty / Exhausted End State */}
        {(exhausted || tracks.length === 0) && (
          <section
            data-idx={tracks.length}
            className="flex h-full w-full snap-start snap-always flex-col items-center justify-center gap-4 bg-gradient-to-b from-[#171410] to-[#0A0908] p-8 text-center"
          >
            <div className="flex h-16 w-16 items-center justify-center rounded-full border border-[#C8A253]/35 bg-[#C8A253]/10 text-[#C8A253]">
              <Sparkles className="h-7 w-7" />
            </div>
            <h3 className="font-display text-3xl font-semibold text-[#F4EFE6]">You’ve Heard All Unseen Tracks</h3>
            <p className="max-w-md text-sm text-[#A89F91]">
              AFTERHOURS protects your feed from repeating songs during their cooldown window. Reset your feed cooldown
              to revisit tracks fresh, or open Discover.
            </p>
            <div className="flex flex-wrap justify-center gap-3 pt-2">
              <button
                onClick={onResetCooldown}
                className="inline-flex items-center gap-2 rounded-xl bg-[#C8A253] px-5 py-3 text-sm font-bold text-[#0A0908] hover:bg-[#D8B568] transition"
              >
                <RotateCcw className="h-4 w-4" /> Reset Cooldown &amp; Refresh Feed
              </button>
              <button
                onClick={onOpenHub}
                className="inline-flex items-center gap-2 rounded-xl border border-[#C8A253]/30 bg-[#171512] px-5 py-3 text-sm font-semibold text-[#F4EFE6] hover:border-[#C8A253] transition"
              >
                <Compass className="h-4 w-4 text-[#C8A253]" /> Open Discover
              </button>
            </div>
          </section>
        )}
      </div>

      {/* Full-Screen Lyrics Modal */}
      {lyricsModalTrack && (
        <div className="fixed inset-0 z-50 flex flex-col bg-[#0A0908]/95 backdrop-blur-xl p-6">
          <div className="mx-auto flex w-full max-w-xl items-center justify-between border-b border-[#C8A253]/20 pb-4">
            <div>
              <h3 className="font-display text-2xl font-semibold text-[#F4EFE6]">{lyricsModalTrack.title}</h3>
              <p className="text-xs text-[#A89F91]">
                {lyricsModalTrack.artist} • {getLinesForTrack(lyricsModalTrack).attribution}
              </p>
            </div>
            <button
              onClick={() => setLyricsModalTrack(null)}
              className="rounded-full p-2 text-[#A89F91] hover:bg-[#F4EFE6]/10 hover:text-[#F4EFE6]"
            >
              <X className="h-5 w-5" />
            </button>
          </div>
          <div className="mx-auto my-6 w-full max-w-xl flex-1 space-y-3 overflow-y-auto pr-1">
            {getLinesForTrack(lyricsModalTrack).lines.map((line, i) => {
              const isCurrentTrack = currentTrack?.id === lyricsModalTrack.id;
              const activeIdxNow = isCurrentTrack
                ? getActiveLineIndex(getLinesForTrack(lyricsModalTrack).lines, currentTime)
                : -1;
              return (
                <button
                  key={`${line.time_sec}-${i}`}
                  onClick={() => {
                    if (!isCurrentTrack) openFullSong(lyricsModalTrack);
                    seekTo(line.time_sec);
                  }}
                  className={`block w-full rounded-xl px-4 py-3 text-left transition ${
                    i === activeIdxNow
                      ? "border border-[#C8A253]/30 bg-[#C8A253]/12 font-display text-xl italic font-semibold text-[#F4EFE6]"
                      : "text-sm text-[#A89F91] hover:bg-[#F4EFE6]/[0.05] hover:text-[#F4EFE6]"
                  }`}
                >
                  <span className="mr-3 text-xs text-[#C8A253] tabular-nums">{fmt(line.time_sec)}</span>
                  {line.line}
                </button>
              );
            })}
          </div>
        </div>
      )}

      {/* More Actions Bottom Sheet */}
      {moreTrack && (
        <div className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-black/80 backdrop-blur-sm p-4">
          <div className="w-full max-w-md rounded-2xl border border-[#C8A253]/25 bg-[#14120F] p-5 space-y-2.5">
            <div className="flex items-center justify-between border-b border-[#F4EFE6]/10 pb-3 mb-2">
              <div className="min-w-0">
                <div className="truncate font-display text-lg font-semibold text-[#F4EFE6]">{moreTrack.title}</div>
                <div className="truncate text-xs text-[#A89F91]">{moreTrack.artist}</div>
              </div>
              <button
                onClick={() => setMoreTrack(null)}
                className="rounded-full p-1.5 text-[#A89F91] hover:bg-[#F4EFE6]/10"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <button
              onClick={() => {
                openFullSong(moreTrack, tracks);
                setMoreTrack(null);
              }}
              className="flex w-full items-center gap-3 rounded-xl bg-[#F4EFE6]/[0.05] px-4 py-3 text-sm font-medium text-[#F4EFE6] hover:bg-[#F4EFE6]/10"
            >
              <Disc3 className="h-4 w-4 text-[#C8A253]" /> Listen Full Song / Open Player
            </button>

            <button
              onClick={() => {
                setShowQueue(true);
                setMoreTrack(null);
              }}
              className="flex w-full items-center gap-3 rounded-xl bg-[#F4EFE6]/[0.05] px-4 py-3 text-sm font-medium text-[#F4EFE6] hover:bg-[#F4EFE6]/10"
            >
              <ListMusic className="h-4 w-4 text-[#C8A253]" /> View Up Next Queue ({queue.length})
            </button>

            <button
              onClick={() => {
                onDislike(moreTrack);
                setMoreTrack(null);
              }}
              className="flex w-full items-center gap-3 rounded-xl border border-[#9F4A54]/30 bg-[#9F4A54]/15 px-4 py-3 text-sm font-medium text-[#E5A0A7] hover:bg-[#9F4A54]/25"
            >
              <ThumbsDown className="h-4 w-4" /> Not Interested (Hide &amp; Improve Feed)
            </button>

            {moreTrack.attribution_url && (
              <a
                href={moreTrack.attribution_url}
                target="_blank"
                rel="noreferrer"
                className="flex w-full items-center justify-between rounded-xl bg-[#F4EFE6]/[0.05] px-4 py-3 text-xs text-[#A89F91] hover:bg-[#F4EFE6]/10 hover:text-[#F4EFE6]"
              >
                <span>{moreTrack.license_note}</span>
                <ExternalLink className="h-4 w-4" />
              </a>
            )}
          </div>
        </div>
      )}

      {/* Up Next Queue Modal */}
      {showQueue && (
        <div className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-black/80 backdrop-blur-sm p-4">
          <div className="w-full max-w-md rounded-2xl border border-[#C8A253]/25 bg-[#14120F] p-5 space-y-3 max-h-[75vh] flex flex-col">
            <div className="flex items-center justify-between border-b border-[#F4EFE6]/10 pb-3">
              <h3 className="font-display text-xl font-semibold text-[#F4EFE6]">Up Next Queue ({queue.length})</h3>
              <button
                onClick={() => setShowQueue(false)}
                className="rounded-full p-1.5 text-[#A89F91] hover:bg-[#F4EFE6]/10"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="flex-1 overflow-y-auto space-y-2">
              {queue.map((qTrack, qIdx) => (
                <button
                  key={qTrack.id}
                  onClick={() => {
                    setShowQueue(false);
                    scrollToIndex(qIdx);
                  }}
                  className={`flex w-full items-center gap-3 rounded-xl p-2.5 text-left transition ${
                    currentTrack?.id === qTrack.id
                      ? "bg-[#C8A253]/15 border border-[#C8A253]/40"
                      : "bg-[#F4EFE6]/[0.04] hover:bg-[#F4EFE6]/[0.08]"
                  }`}
                >
                  <img
                    src={qTrack.artwork_url || "https://placehold.co/80x80/171512/F4EFE6?text=A"}
                    alt={qTrack.title}
                    className="h-10 w-10 rounded-lg object-cover"
                  />
                  <div className="min-w-0 flex-1">
                    <div className="truncate text-xs font-semibold text-[#F4EFE6]">{qTrack.title}</div>
                    <div className="truncate text-[11px] text-[#A89F91]">{qTrack.artist}</div>
                  </div>
                </button>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
