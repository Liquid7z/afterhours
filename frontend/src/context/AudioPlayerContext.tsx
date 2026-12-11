import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { api } from "../api/client";
import type { Track } from "../types/music";

export type PlaybackMode = "highlight" | "full";

interface AudioPlayerContextValue {
  queue: Track[];
  currentIndex: number;
  currentTrack: Track | null;
  playbackMode: PlaybackMode;
  isFullPlayerOpen: boolean;
  setFullPlayerOpen: (open: boolean) => void;
  isPlaying: boolean;
  isBuffering: boolean;
  currentTime: number;
  duration: number;
  audioError: string | null;
  playQueue: (tracks: Track[], startIndex?: number, mode?: PlaybackMode, contextMode?: string) => void;
  playHighlight: (track: Track, queue?: Track[], idx?: number) => void;
  openFullSong: (track: Track, queue?: Track[], idx?: number) => void;
  togglePlay: () => void;
  retryPlayback: () => void;
  nextTrack: (reason?: "next" | "skip") => void;
  prevTrack: () => void;
  seekTo: (sec: number) => void;
  updateTrackInQueue: (trackId: string, patch: Partial<Track>) => void;
  removeTrackFromQueue: (trackId: string) => void;
}

const AudioPlayerContext = createContext<AudioPlayerContextValue | null>(null);

export const AudioPlayerProvider: React.FC<{
  isAuthenticated: boolean;
  onActivityRecorded?: () => void;
  children: React.ReactNode;
}> = ({ isAuthenticated, onActivityRecorded, children }) => {
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const preloadRef = useRef<HTMLAudioElement | null>(null);
  const [queue, setQueue] = useState<Track[]>([]);
  const [currentIndex, setCurrentIndex] = useState(0);
  const [playbackMode, setPlaybackMode] = useState<PlaybackMode>("highlight");
  const [isFullPlayerOpen, setFullPlayerOpen] = useState(false);
  const [isPlaying, setIsPlaying] = useState(false);
  const [isBuffering, setIsBuffering] = useState(false);
  const [currentTime, setCurrentTime] = useState(0);
  const [duration, setDuration] = useState(30);
  const [audioError, setAudioError] = useState<string | null>(null);
  const [contextMode, setContextMode] = useState("scroll");

  const completedTrackRef = useRef<string | null>(null);
  const startedTrackRef = useRef<string | null>(null);
  const highlightStartRef = useRef<number>(0);

  const currentTrack = queue[currentIndex] ?? null;

  const logInteraction = useCallback(
    async (track: Track, eventType: string, listenSeconds: number, ratio: number) => {
      if (!isAuthenticated) return;
      try {
        const res = await api.recordInteraction({
          track_id: track.id,
          event_type: eventType,
          listen_seconds: Math.round(listenSeconds),
          completion_ratio: Number(ratio.toFixed(2)),
          context_mode: contextMode,
        });
        if (res.recorded && onActivityRecorded) onActivityRecorded();
      } catch {
        // non-fatal
      }
    },
    [isAuthenticated, contextMode, onActivityRecorded],
  );

  useEffect(() => {
    const audio = new Audio();
    audio.preload = "auto";
    audio.crossOrigin = "anonymous";
    audio.volume = 0.92;
    audioRef.current = audio;

    const pre = new Audio();
    pre.preload = "auto";
    pre.crossOrigin = "anonymous";
    pre.muted = true;
    preloadRef.current = pre;

    return () => {
      audio.pause();
      audio.src = "";
      pre.src = "";
    };
  }, []);

  // Preload next track silently for zero-lag vertical swipe transitions
  useEffect(() => {
    const next = queue[currentIndex + 1];
    const pre = preloadRef.current;
    if (pre && next?.stream_url && !next.youtube_video_id) {
      if (pre.src !== next.stream_url) {
        pre.src = next.stream_url;
        pre.load();
      }
    }
  }, [currentIndex, queue]);

  useEffect(() => {
    const audio = audioRef.current;
    if (!audio) return;

    const onLoadStart = () => setIsBuffering(true);
    const onWaiting = () => setIsBuffering(true);
    const onCanPlay = () => setIsBuffering(false);
    const onPlaying = () => {
      setIsBuffering(false);
      setAudioError(null);
    };

    const onTimeUpdate = () => {
      const t = audio.currentTime || 0;
      const d = audio.duration || currentTrack?.duration_sec || 30;
      setCurrentTime(t);
      setDuration(Number.isFinite(d) && d > 0 ? d : 30);

      if (playbackMode === "highlight" && currentTrack && !currentTrack.is_preview) {
        const start = highlightStartRef.current;
        if (t >= start + 30) {
          audio.currentTime = start;
        }
      }

      if (currentTrack && completedTrackRef.current !== currentTrack.id) {
        const ratio = t / Math.max(1, Number.isFinite(d) ? d : currentTrack.duration_sec);
        if (ratio >= 0.65 || t >= 20) {
          completedTrackRef.current = currentTrack.id;
          void logInteraction(currentTrack, "play_complete", t, Math.min(1, ratio));
        }
      }
    };

    const onLoadedMetadata = () => {
      if (Number.isFinite(audio.duration) && audio.duration > 0) {
        setDuration(audio.duration);
      }
      if (playbackMode === "highlight" && highlightStartRef.current > 0 && audio.duration > highlightStartRef.current + 10) {
        audio.currentTime = highlightStartRef.current;
      }
    };

    const onEnded = () => {
      if (playbackMode === "highlight") {
        audio.currentTime = highlightStartRef.current;
        void audio.play().catch(() => {});
        return;
      }
      if (currentIndex < queue.length - 1) {
        setCurrentIndex((i) => i + 1);
      } else {
        setIsPlaying(false);
      }
    };

    const onStalled = () => setIsBuffering(true);
    const onError = () => {
      setIsBuffering(false);
      setAudioError("Network interruption or browser autoplay block — tap Play to retry.");
      setIsPlaying(false);
    };

    audio.addEventListener("loadstart", onLoadStart);
    audio.addEventListener("waiting", onWaiting);
    audio.addEventListener("canplay", onCanPlay);
    audio.addEventListener("playing", onPlaying);
    audio.addEventListener("timeupdate", onTimeUpdate);
    audio.addEventListener("loadedmetadata", onLoadedMetadata);
    audio.addEventListener("ended", onEnded);
    audio.addEventListener("stalled", onStalled);
    audio.addEventListener("error", onError);
    return () => {
      audio.removeEventListener("loadstart", onLoadStart);
      audio.removeEventListener("waiting", onWaiting);
      audio.removeEventListener("canplay", onCanPlay);
      audio.removeEventListener("playing", onPlaying);
      audio.removeEventListener("timeupdate", onTimeUpdate);
      audio.removeEventListener("loadedmetadata", onLoadedMetadata);
      audio.removeEventListener("ended", onEnded);
      audio.removeEventListener("stalled", onStalled);
      audio.removeEventListener("error", onError);
    };
  }, [currentTrack, currentIndex, queue.length, playbackMode, logInteraction]);

  useEffect(() => {
    const audio = audioRef.current;
    if (!audio || !currentTrack) return;

    // Explicitly pause previous track before loading next
    audio.pause();
    setAudioError(null);
    completedTrackRef.current = null;

    const targetStart = playbackMode === "highlight" ? currentTrack.highlight_start_sec || 0 : 0;
    highlightStartRef.current = targetStart;
    setCurrentTime(targetStart);
    setDuration(currentTrack.duration_sec || 30);

    const src = playbackMode === "full" && currentTrack.full_song_url ? currentTrack.full_song_url : currentTrack.stream_url;
    if (audio.src !== src) {
      setIsBuffering(true);
      audio.src = src;
    }

    if (isPlaying) {
      if (startedTrackRef.current !== currentTrack.id) {
        startedTrackRef.current = currentTrack.id;
        void logInteraction(currentTrack, "play_start", 0, 0);
      }
      audio.play().catch(() => {
        setIsBuffering(false);
        setAudioError("Tap Play to enable audio in your browser.");
        setIsPlaying(false);
      });
    } else {
      setIsBuffering(false);
      audio.pause();
    }
  }, [currentTrack?.id, playbackMode, isPlaying]);

  // OS MediaSession integration for background playback controls
  useEffect(() => {
    if (!currentTrack || !("mediaSession" in navigator)) return;
    navigator.mediaSession.metadata = new MediaMetadata({
      title: currentTrack.title,
      artist: currentTrack.artist,
      album: currentTrack.album || "AFTERHOURS",
      artwork: currentTrack.artwork_url
        ? [{ src: currentTrack.artwork_url, sizes: "512x512", type: "image/jpeg" }]
        : [],
    });
    navigator.mediaSession.playbackState = isPlaying ? "playing" : "paused";
    navigator.mediaSession.setActionHandler("play", () => setIsPlaying(true));
    navigator.mediaSession.setActionHandler("pause", () => setIsPlaying(false));
    navigator.mediaSession.setActionHandler("previoustrack", () => {
      if (queue.length) setCurrentIndex((prev) => (prev - 1 + queue.length) % queue.length);
    });
    navigator.mediaSession.setActionHandler("nexttrack", () => {
      if (queue.length) setCurrentIndex((prev) => (prev + 1) % queue.length);
    });
  }, [currentTrack, isPlaying, queue.length]);

  const playQueue = useCallback((tracks: Track[], startIndex = 0, mode: PlaybackMode = "full", ctx = "hub") => {
    if (!tracks.length) return;
    setContextMode(ctx);
    setPlaybackMode(mode);
    setQueue(tracks);
    setCurrentIndex(Math.max(0, Math.min(startIndex, tracks.length - 1)));
    setIsPlaying(true);
  }, []);

  const playHighlight = useCallback(
    (track: Track, list?: Track[], idx?: number) => {
      setContextMode("scroll");
      setPlaybackMode("highlight");
      if (list && list.length) {
        setQueue(list);
        setCurrentIndex(idx ?? Math.max(0, list.findIndex((t) => t.id === track.id)));
      } else {
        const existing = queue.findIndex((t) => t.id === track.id);
        if (existing >= 0) setCurrentIndex(existing);
        else {
          setQueue([track, ...queue]);
          setCurrentIndex(0);
        }
      }
      setIsPlaying(true);
    },
    [queue],
  );

  const openFullSong = useCallback(
    (track: Track, list?: Track[], idx?: number) => {
      setContextMode("full_song");
      setPlaybackMode("full");
      if (list && list.length) {
        setQueue(list);
        setCurrentIndex(idx ?? Math.max(0, list.findIndex((t) => t.id === track.id)));
      } else {
        const existing = queue.findIndex((t) => t.id === track.id);
        if (existing >= 0) setCurrentIndex(existing);
        else {
          setQueue([track, ...queue]);
          setCurrentIndex(0);
        }
      }
      if (audioRef.current) audioRef.current.currentTime = 0;
      setIsPlaying(true);
      setFullPlayerOpen(true);
    },
    [queue],
  );

  const togglePlay = useCallback(() => {
    const audio = audioRef.current;
    if (!currentTrack || !audio) return;
    if (isPlaying) {
      audio.pause();
      setIsPlaying(false);
    } else {
      setAudioError(null);
      setIsPlaying(true);
      if (startedTrackRef.current !== currentTrack.id) {
        startedTrackRef.current = currentTrack.id;
        void logInteraction(currentTrack, "play_start", currentTime, 0);
      }
      audio.play().catch(() => {
        setAudioError("Tap Play to start audio.");
        setIsPlaying(false);
      });
    }
  }, [currentTrack, isPlaying, currentTime, logInteraction]);

  const retryPlayback = useCallback(() => {
    const audio = audioRef.current;
    if (!currentTrack || !audio) return;
    setAudioError(null);
    setIsBuffering(true);
    audio.load();
    setIsPlaying(true);
    audio.play().catch(() => {
      setIsBuffering(false);
      setAudioError("Stream still unavailable — swipe to next track.");
      setIsPlaying(false);
    });
  }, [currentTrack]);

  const nextTrack = useCallback(
    (reason: "next" | "skip" = "next") => {
      if (!queue.length) return;
      if (reason === "skip" && currentTrack && currentTime < 10) {
        void logInteraction(currentTrack, "skip", currentTime, currentTime / Math.max(1, duration));
      }
      setCurrentIndex((prev) => (prev + 1) % queue.length);
      setIsPlaying(true);
    },
    [queue.length, currentTrack, currentTime, duration, logInteraction],
  );

  const prevTrack = useCallback(() => {
    if (!queue.length) return;
    setCurrentIndex((prev) => (prev - 1 + queue.length) % queue.length);
    setIsPlaying(true);
  }, [queue.length]);

  const seekTo = useCallback((sec: number) => {
    const audio = audioRef.current;
    if (!audio) return;
    audio.currentTime = sec;
    setCurrentTime(sec);
  }, []);

  const updateTrackInQueue = useCallback((trackId: string, patch: Partial<Track>) => {
    setQueue((prev) => prev.map((t) => (t.id === trackId ? { ...t, ...patch } : t)));
  }, []);

  const removeTrackFromQueue = useCallback((trackId: string) => {
    setQueue((prev) => {
      const next = prev.filter((t) => t.id !== trackId);
      setCurrentIndex((idx) => Math.min(idx, Math.max(0, next.length - 1)));
      return next;
    });
  }, []);

  return (
    <AudioPlayerContext.Provider
      value={{
        queue,
        currentIndex,
        currentTrack,
        playbackMode,
        isFullPlayerOpen,
        setFullPlayerOpen,
        isPlaying,
        isBuffering,
        currentTime,
        duration,
        audioError,
        playQueue,
        playHighlight,
        openFullSong,
        togglePlay,
        retryPlayback,
        nextTrack,
        prevTrack,
        seekTo,
        updateTrackInQueue,
        removeTrackFromQueue,
      }}
    >
      {children}
    </AudioPlayerContext.Provider>
  );
};

export function useAudioPlayer(): AudioPlayerContextValue {
  const ctx = useContext(AudioPlayerContext);
  if (!ctx) throw new Error("useAudioPlayer must be used inside AudioPlayerProvider");
  return ctx;
}
