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

  const isFullAudio = !currentTrack.is_preview || Boolean(currentTrack.full_song_url);

  return (
    <>
      {/* Persistent Bottom Mini Player (hidden on full-screen Scroll tab) */}
      {!hideMiniBar && (
      <div className="fixed bottom-16 lg:bottom-4 left-3 right-3 lg:left-64 z-30 rounded-2xl border border-white/15 bg-[#11111e]/95 px-3.5 py-2.5 shadow-2xl backdrop-blur-xl">
        <div className="flex items-center justify-between gap-3">
          <button
            onClick={() => setFullPlayerOpen(true)}
            className="flex min-w-0 flex-1 items-center gap-3 text-left group"
          >
            <img
              src={currentTrack.artwork_url || "https://placehold.co/96x96/18182b/white?text=R"}
              alt={currentTrack.title}
              className="h-11 w-11 rounded-xl object-cover flex-shrink-0"
            />
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <span className="truncate text-sm font-semibold text-white group-hover:text-orange-300">
                  {currentTrack.title}
                </span>
                <span
                  className={`hidden sm:inline-block rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                    isFullAudio
                      ? "bg-emerald-500/20 text-emerald-300"
                      : "bg-amber-500/20 text-amber-200"
                  }`}
                >
                  {playbackMode === "highlight" ? "30s Highlight" : isFullAudio ? "Full Song" : "30s Preview"}
                </span>
              </div>
              <div className="truncate text-xs text-slate-400">
                {currentTrack.artist} • {currentTrack.language} • {currentTrack.genre}
              </div>
            </div>
          </button>

          <div className="hidden md:flex flex-1 max-w-xs items-center gap-2 text-[11px] text-slate-400">
            <span className="tabular-nums">{fmt(currentTime)}</span>
            <input
              type="range"
              min={0}
              max={Math.max(1, duration)}
              value={Math.min(currentTime, duration)}
              onChange={(e) => seekTo(Number(e.target.value))}
              className="h-1 w-full cursor-pointer accent-orange-500"
            />
            <span className="tabular-nums">{fmt(duration)}</span>
          </div>

          <div className="flex items-center gap-1">
            <button onClick={() => onLike(currentTrack)} className="rounded-full p-2 text-slate-300 hover:bg-white/10">
              <Heart className={`h-4 w-4 ${currentTrack.liked_by_me ? "fill-rose-500 text-rose-500" : ""}`} />
            </button>
            <button onClick={prevTrack} className="rounded-full p-2 text-slate-300 hover:bg-white/10">
              <SkipBack className="h-4 w-4" />
            </button>
            <button
              onClick={togglePlay}
              className="flex h-9 w-9 items-center justify-center rounded-full bg-white text-slate-950 hover:scale-105 transition"
            >
              {isPlaying ? <Pause className="h-4 w-4 fill-current" /> : <Play className="h-4 w-4 fill-current ml-0.5" />}
            </button>
            <button onClick={() => nextTrack("next")} className="rounded-full p-2 text-slate-300 hover:bg-white/10">
              <SkipForward className="h-4 w-4" />
            </button>
            <button
              onClick={() => setFullPlayerOpen(true)}
              title="Open Full Player"
              className="rounded-full p-2 text-slate-300 hover:bg-white/10 hover:text-orange-300"
            >
              <Maximize2 className="h-4 w-4" />
            </button>
          </div>
        </div>
      </div>
      )}

      {/* Expandable Full-Song Player Sheet */}
      {isFullPlayerOpen && (
        <div className="fixed inset-0 z-50 flex flex-col justify-between bg-gradient-to-b from-[#1e1026] via-[#0c0c16] to-[#07070d] p-5 sm:p-8 overflow-y-auto">
          <div className="mx-auto flex w-full max-w-2xl items-center justify-between">
            <button
              onClick={() => setFullPlayerOpen(false)}
              className="inline-flex items-center gap-1.5 rounded-full border border-white/15 bg-white/5 px-3.5 py-1.5 text-xs font-semibold text-slate-200 hover:bg-white/10"
            >
              <ChevronDown className="h-4 w-4" /> Back to Discovery
            </button>
            <span
              className={`rounded-full px-3 py-1 text-xs font-semibold ${
                isFullAudio ? "bg-emerald-500/20 text-emerald-300" : "bg-amber-500/20 text-amber-200"
              }`}
            >
              {currentTrack.license_note}
            </span>
          </div>

          <div className="mx-auto my-6 flex w-full max-w-2xl flex-col items-center text-center">
            {currentTrack.youtube_video_id ? (
              <div className="w-full max-w-lg overflow-hidden rounded-3xl border border-white/15 shadow-2xl aspect-video mb-6">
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
                src={currentTrack.artwork_url || "https://placehold.co/500x500/18182b/white?text=AFTERHOURS"}
                alt={currentTrack.title}
                className="mb-6 h-60 w-60 sm:h-72 sm:w-72 rounded-3xl object-cover shadow-2xl border border-white/15"
              />
            )}

            <h2 className="font-display text-2xl sm:text-3xl font-extrabold text-white">{currentTrack.title}</h2>
            <p className="mt-1 text-base text-slate-300">{currentTrack.artist}</p>
            <div className="mt-3 flex flex-wrap justify-center gap-2 text-xs">
              <span className="rounded-full bg-orange-500/20 px-3 py-1 text-orange-200">{currentTrack.language}</span>
              <span className="rounded-full bg-white/10 px-3 py-1 text-slate-200">{currentTrack.genre}</span>
              <span className="rounded-full bg-white/10 px-3 py-1 text-slate-200">
                {currentTrack.state || currentTrack.region}
              </span>
              <span className="rounded-full bg-white/10 px-3 py-1 text-slate-300">{currentTrack.decade}</span>
            </div>

            {playbackMode === "highlight" && isFullAudio && (
              <button
                onClick={() => openFullSong(currentTrack)}
                className="mt-4 rounded-full bg-emerald-500 px-4 py-1.5 text-xs font-bold text-slate-950 hover:brightness-110"
              >
                Switch to Full-Length Track ({fmt(currentTrack.duration_sec)})
              </button>
            )}

            {!isFullAudio && (
              <div className="mt-4 flex flex-wrap items-center justify-center gap-2 rounded-2xl border border-amber-400/25 bg-amber-500/10 px-4 py-2.5 text-xs text-amber-100">
                <span>Authorized 30-second commercial preview.</span>
                {currentTrack.attribution_url && (
                  <a
                    href={currentTrack.attribution_url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 font-semibold underline hover:text-white"
                  >
                    Listen Full Song on Apple Music <ExternalLink className="h-3 w-3" />
                  </a>
                )}
              </div>
            )}
          </div>

          <div className="mx-auto w-full max-w-2xl space-y-4">
            {audioError && (
              <div className="rounded-xl bg-amber-500/15 px-3 py-2 text-center text-xs text-amber-200">{audioError}</div>
            )}
            <div className="flex items-center gap-3 text-xs text-slate-300">
              <span className="w-10 text-right tabular-nums">{fmt(currentTime)}</span>
              <input
                type="range"
                min={0}
                max={Math.max(1, duration)}
                value={Math.min(currentTime, duration)}
                onChange={(e) => seekTo(Number(e.target.value))}
                className="h-1.5 flex-1 cursor-pointer accent-orange-500"
              />
              <span className="w-10 tabular-nums">{fmt(duration)}</span>
            </div>

            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <button
                  onClick={() => onLike(currentTrack)}
                  className="rounded-full border border-white/15 bg-white/5 p-3 text-white hover:bg-white/15"
                >
                  <Heart className={`h-5 w-5 ${currentTrack.liked_by_me ? "fill-rose-500 text-rose-500" : ""}`} />
                </button>
                <button
                  onClick={() => onSave(currentTrack)}
                  className="rounded-full border border-white/15 bg-white/5 p-3 text-white hover:bg-white/15"
                >
                  <Bookmark className="h-5 w-5 text-cyan-300" />
                </button>
              </div>

              <div className="flex items-center gap-4">
                <button onClick={prevTrack} className="rounded-full p-2.5 text-slate-200 hover:bg-white/10">
                  <SkipBack className="h-6 w-6" />
                </button>
                <button
                  onClick={togglePlay}
                  className="flex h-14 w-14 items-center justify-center rounded-full bg-white text-slate-950 shadow-xl hover:scale-105 transition"
                >
                  {isPlaying ? <Pause className="h-6 w-6 fill-current" /> : <Play className="h-6 w-6 fill-current ml-0.5" />}
                </button>
                <button onClick={() => nextTrack("next")} className="rounded-full p-2.5 text-slate-200 hover:bg-white/10">
                  <SkipForward className="h-6 w-6" />
                </button>
              </div>

              <button
                onClick={() => onShare(currentTrack)}
                className="rounded-full border border-white/15 bg-white/5 p-3 text-white hover:bg-white/15"
              >
                <Share2 className="h-5 w-5 text-amber-300" />
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
};
