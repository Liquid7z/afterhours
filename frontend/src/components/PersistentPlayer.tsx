import React from "react";
import {
  Bookmark,
  ChevronDown,
  ExternalLink,
  Heart,
  Maximize2,
  Pause,
  Play,
  Share2,
  SkipBack,
  SkipForward,
} from "lucide-react";
import { useAudioPlayer } from "../context/AudioPlayerContext";
import type { Track } from "../types/music";

function fmt(sec: number): string {
  const s = Math.max(0, Math.floor(sec));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

export const PersistentPlayer: React.FC<{
  hideMiniBar?: boolean;
  onLike: (t: Track) => void;
  onSave: (t: Track) => void;
  onShare: (t: Track) => void;
}> = ({ hideMiniBar = false, onLike, onSave, onShare }) => {
  const {
    currentTrack,
    playbackMode,
    isFullPlayerOpen,
    setFullPlayerOpen,
    isPlaying,
    currentTime,
    duration,
    audioError,
    togglePlay,
    nextTrack,
    prevTrack,
    seekTo,
    openFullSong,
  } = useAudioPlayer();

  if (!currentTrack) return null;

  const isRadio = currentTrack.external_source === "radio_browser";
  const isFullAudio = !currentTrack.is_preview || Boolean(currentTrack.full_song_url);

  return (
    <>
      {/* Persistent Bottom Mini Player (hidden on full-screen Scroll tab) */}
      {!hideMiniBar && (
      <div className="fixed bottom-16 lg:bottom-4 left-3 right-3 lg:left-68 z-30 rounded-xl border border-[#C8A253]/25 bg-[#14120F]/95 px-4 py-2.5 shadow-2xl backdrop-blur-xl">
        <div className="flex items-center justify-between gap-3">
          <button
            onClick={() => setFullPlayerOpen(true)}
            className="flex min-w-0 flex-1 items-center gap-3 text-left group"
          >
            <img
              src={currentTrack.artwork_url || "https://placehold.co/96x96/171512/F4EFE6?text=AH"}
              alt={currentTrack.title}
              className="h-11 w-11 rounded-lg border border-[#F4EFE6]/10 object-cover flex-shrink-0"
            />
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <span className="truncate font-display text-base font-semibold text-[#F4EFE6] group-hover:text-[#C8A253] transition">
                  {currentTrack.title}
                </span>
                <span
                  className={`hidden sm:inline-block rounded-full px-2 py-0.5 text-[10px] font-medium ${
                    isFullAudio
                      ? "border border-[#6F8F72]/35 bg-[#6F8F72]/15 text-[#A5C7A8]"
                      : "border border-[#C8A253]/30 bg-[#C8A253]/12 text-[#E5C989]"
                  }`}
                >
                  {isRadio
                    ? "LIVE RADIO"
                    : playbackMode === "highlight"
                      ? "30s Highlight"
                      : isFullAudio
                        ? "Full Song"
                        : "30s Preview"}
                </span>
              </div>
              <div className="truncate text-xs text-[#A89F91]">
                {currentTrack.artist} • {currentTrack.language} • {currentTrack.genre}
              </div>
            </div>
          </button>

          {isRadio ? (
            <div className="hidden md:flex flex-1 max-w-xs items-center justify-center gap-2 text-[11px] font-semibold uppercase tracking-[0.2em] text-[#C8A253]">
              <span className="h-2 w-2 rounded-full bg-[#C8A253] animate-pulse" />
              Live Broadcast
            </div>
          ) : (
            <div className="hidden md:flex flex-1 max-w-xs items-center gap-2 text-[11px] text-[#A89F91]">
              <span className="tabular-nums">{fmt(currentTime)}</span>
              <input
                type="range"
                min={0}
                max={Math.max(1, duration)}
                value={Math.min(currentTime, duration)}
                onChange={(e) => seekTo(Number(e.target.value))}
                className="h-1 w-full cursor-pointer accent-[#C8A253]"
              />
              <span className="tabular-nums">{fmt(duration)}</span>
            </div>
          )}

          <div className="flex items-center gap-1">
            <button onClick={() => onLike(currentTrack)} className="rounded-full p-2 text-[#A89F91] hover:bg-[#F4EFE6]/10 hover:text-[#F4EFE6]">
              <Heart className={`h-4 w-4 ${currentTrack.liked_by_me ? "fill-[#C96B74] text-[#C96B74]" : ""}`} />
            </button>
            <button onClick={prevTrack} className="rounded-full p-2 text-[#D6CFC3] hover:bg-[#F4EFE6]/10">
              <SkipBack className="h-4 w-4" />
            </button>
            <button
              onClick={togglePlay}
              className="flex h-9 w-9 items-center justify-center rounded-full bg-[#F4EFE6] text-[#0A0908] hover:bg-[#C8A253] transition"
            >
              {isPlaying ? <Pause className="h-4 w-4 fill-current" /> : <Play className="h-4 w-4 fill-current ml-0.5" />}
            </button>
            <button onClick={() => nextTrack("next")} className="rounded-full p-2 text-[#D6CFC3] hover:bg-[#F4EFE6]/10">
              <SkipForward className="h-4 w-4" />
            </button>
            <button
              onClick={() => setFullPlayerOpen(true)}
              title="Open Full Player"
              className="rounded-full p-2 text-[#A89F91] hover:bg-[#F4EFE6]/10 hover:text-[#C8A253]"
            >
              <Maximize2 className="h-4 w-4" />
            </button>
          </div>
        </div>
      </div>
      )}

      {/* Expandable Full-Song Player Sheet */}
      {isFullPlayerOpen && (
        <div className="fixed inset-0 z-50 flex flex-col justify-between bg-gradient-to-b from-[#1E1812] via-[#100F0D] to-[#0A0908] p-5 sm:p-8 overflow-y-auto">
          <div className="mx-auto flex w-full max-w-2xl items-center justify-between">
            <button
              onClick={() => setFullPlayerOpen(false)}
              className="inline-flex items-center gap-1.5 rounded-full border border-[#C8A253]/25 bg-[#171512] px-3.5 py-1.5 text-xs font-medium text-[#F4EFE6] hover:border-[#C8A253]"
            >
              <ChevronDown className="h-4 w-4 text-[#C8A253]" /> Back to Discovery
            </button>
            <span
              className={`rounded-full px-3 py-1 text-xs font-medium ${
                isFullAudio
                  ? "border border-[#6F8F72]/35 bg-[#6F8F72]/15 text-[#A5C7A8]"
                  : "border border-[#C8A253]/30 bg-[#C8A253]/12 text-[#E5C989]"
              }`}
            >
              {currentTrack.license_note}
            </span>
          </div>

          <div className="mx-auto my-6 flex w-full max-w-2xl flex-col items-center text-center">
            {currentTrack.youtube_video_id ? (
              <div className="w-full max-w-lg overflow-hidden rounded-2xl border border-[#C8A253]/30 shadow-2xl aspect-video mb-6">
                <iframe
                  title={currentTrack.title}
                  src={`https://www.youtube.com/embed/${currentTrack.youtube_video_id}?autoplay=1`}
                  allow="autoplay; encrypted-media"
                  allowFullScreen
                  className="h-full w-full"
                />
              </div>
            ) : (
              <img
                src={currentTrack.artwork_url || "https://placehold.co/500x500/171512/F4EFE6?text=AFTERHOURS"}
                alt={currentTrack.title}
                className="mb-6 h-60 w-60 sm:h-72 sm:w-72 rounded-2xl object-cover shadow-[0_24px_70px_rgba(0,0,0,0.8)] border border-[#C8A253]/30"
              />
            )}

            <h2 className="font-display text-3xl sm:text-4xl font-semibold text-[#F4EFE6]">{currentTrack.title}</h2>
            <p className="mt-1 text-base text-[#C5BEB2]">{currentTrack.artist}</p>
            <div className="mt-3 flex flex-wrap justify-center gap-2 text-xs">
              <span className="rounded-full border border-[#C8A253]/30 bg-[#C8A253]/15 px-3 py-1 text-[#E5C989]">
                {currentTrack.language}
              </span>
              <span className="rounded-full bg-[#F4EFE6]/10 px-3 py-1 text-[#F4EFE6]">{currentTrack.genre}</span>
              <span className="rounded-full bg-[#F4EFE6]/10 px-3 py-1 text-[#D6CFC3]">
                {currentTrack.state || currentTrack.region}
              </span>
              <span className="rounded-full bg-[#F4EFE6]/10 px-3 py-1 text-[#A89F91]">{currentTrack.decade}</span>
            </div>

            {playbackMode === "highlight" && isFullAudio && (
              <button
                onClick={() => openFullSong(currentTrack)}
                className="mt-4 rounded-full bg-[#C8A253] px-4 py-1.5 text-xs font-bold text-[#0A0908] hover:bg-[#D8B568]"
              >
                Switch to Full-Length Track ({fmt(currentTrack.duration_sec)})
              </button>
            )}

            {!isFullAudio && (
              <div className="mt-4 flex flex-wrap items-center justify-center gap-2 rounded-xl border border-[#C8A253]/25 bg-[#C8A253]/10 px-4 py-2.5 text-xs text-[#E5C989]">
                <span>Authorized 30-second commercial preview.</span>
                {currentTrack.attribution_url && (
                  <a
                    href={currentTrack.attribution_url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 font-semibold underline hover:text-[#F4EFE6]"
                  >
                    Listen Full Song on Apple Music <ExternalLink className="h-3 w-3" />
                  </a>
                )}
              </div>
            )}
          </div>

          <div className="mx-auto w-full max-w-2xl space-y-4">
            {audioError && (
              <div className="rounded-xl border border-[#C8A253]/25 bg-[#C8A253]/15 px-3 py-2 text-center text-xs text-[#E5C989]">
                {audioError}
              </div>
            )}
            <div className="flex items-center gap-3 text-xs text-[#D6CFC3]">
              <span className="w-10 text-right tabular-nums">{fmt(currentTime)}</span>
              <input
                type="range"
                min={0}
                max={Math.max(1, duration)}
                value={Math.min(currentTime, duration)}
                onChange={(e) => seekTo(Number(e.target.value))}
                className="h-1.5 flex-1 cursor-pointer accent-[#C8A253]"
              />
              <span className="w-10 tabular-nums">{fmt(duration)}</span>
            </div>

            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <button
                  onClick={() => onLike(currentTrack)}
                  className="rounded-full border border-[#F4EFE6]/15 bg-[#171512] p-3 text-[#F4EFE6] hover:border-[#C8A253]/40"
                >
                  <Heart className={`h-5 w-5 ${currentTrack.liked_by_me ? "fill-[#C96B74] text-[#C96B74]" : ""}`} />
                </button>
                <button
                  onClick={() => onSave(currentTrack)}
                  className="rounded-full border border-[#F4EFE6]/15 bg-[#171512] p-3 text-[#F4EFE6] hover:border-[#C8A253]/40"
                >
                  <Bookmark className="h-5 w-5 text-[#C8A253]" />
                </button>
              </div>

              <div className="flex items-center gap-4">
                <button onClick={prevTrack} className="rounded-full p-2.5 text-[#D6CFC3] hover:bg-[#F4EFE6]/10">
                  <SkipBack className="h-6 w-6" />
                </button>
                <button
                  onClick={togglePlay}
                  className="flex h-14 w-14 items-center justify-center rounded-full bg-[#F4EFE6] text-[#0A0908] shadow-xl hover:bg-[#C8A253] transition"
                >
                  {isPlaying ? <Pause className="h-6 w-6 fill-current" /> : <Play className="h-6 w-6 fill-current ml-0.5" />}
                </button>
                <button onClick={() => nextTrack("next")} className="rounded-full p-2.5 text-[#D6CFC3] hover:bg-[#F4EFE6]/10">
                  <SkipForward className="h-6 w-6" />
                </button>
              </div>

              <button
                onClick={() => onShare(currentTrack)}
                className="rounded-full border border-[#F4EFE6]/15 bg-[#171512] p-3 text-[#F4EFE6] hover:border-[#C8A253]/40"
              >
                <Share2 className="h-5 w-5 text-[#D6CFC3]" />
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
};
