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
  currentTime: number;
  duration: number;
  audioError: string | null;
  playQueue: (tracks: Track[], startIndex?: number, mode?: PlaybackMode, contextMode?: string) => void;
  playHighlight: (track: Track, queue?: Track[], idx?: number) => void;
  openFullSong: (track: Track, queue?: Track[], idx?: number) => void;
  togglePlay: () => void;
  nextTrack: (reason?: "next" | "skip") => void;
  prevTrack: () => void;
  seekTo: (sec: number) => void;
  updateTrackInQueue: (trackId: string, patch: Partial<Track>) => void;
}

const AudioPlayerContext = createContext<AudioPlayerContextValue | null>(null);

export const AudioPlayerProvider: React.FC<{
  isAuthenticated: boolean;
  onActivityRecorded?: () => void;
  children: React.ReactNode;
}> = ({ isAuthenticated, onActivityRecorded, children }) => {
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const [queue, setQueue] = useState<Track[]>([]);
  const [currentIndex, setCurrentIndex] = useState(0);
  const [playbackMode, setPlaybackMode] = useState<PlaybackMode>("highlight");
  const [isFullPlayerOpen, setFullPlayerOpen] = useState(false);
  const [isPlaying, setIsPlaying] = useState(false);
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
    audio.preload = "metadata";
    audio.crossOrigin = "anonymous";
    audio.volume = 0.9;
    audioRef.current = audio;
    return () => {
      audio.pause();
      audio.src = "";
    };
  }, []);

  useEffect(() => {
    const audio = audioRef.current;
    if (!audio) return;

    const onTimeUpdate = () => {
      const t = audio.currentTime || 0;
      const d = audio.duration || currentTrack?.duration_sec || 30;
      setCurrentTime(t);
      setDuration(Number.isFinite(d) && d > 0 ? d : 30);

      // In Scroll Highlight mode, loop the 30s highlight segment cleanly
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

    const onError = () => {
      setAudioError("Playback unavailable or blocked by browser autoplay policy — tap Play.");
      setIsPlaying(false);
    };

    audio.addEventListener("timeupdate", onTimeUpdate);
    audio.addEventListener("loadedmetadata", onLoadedMetadata);
    audio.addEventListener("ended", onEnded);
    audio.addEventListener("error", onError);
    return () => {
      audio.removeEventListener("timeupdate", onTimeUpdate);
      audio.removeEventListener("loadedmetadata", onLoadedMetadata);
      audio.removeEventListener("ended", onEnded);
      audio.removeEventListener("error", onError);
    };
  }, [currentTrack, currentIndex, queue.length, playbackMode, logInteraction]);

  useEffect(() => {
    const audio = audioRef.current;
    if (!audio || !currentTrack) return;
    setAudioError(null);
    completedTrackRef.current = null;

    const targetStart = playbackMode === "highlight" ? currentTrack.highlight_start_sec || 0 : 0;
    highlightStartRef.current = targetStart;
    setCurrentTime(targetStart);
    setDuration(currentTrack.duration_sec || 30);

    const src = playbackMode === "full" && currentTrack.full_song_url ? currentTrack.full_song_url : currentTrack.stream_url;
    if (audio.src !== src) {
      audio.src = src;
    }

    if (isPlaying) {
      if (startedTrackRef.current !== currentTrack.id) {
        startedTrackRef.current = currentTrack.id;
        void logInteraction(currentTrack, "play_start", 0, 0);
      }
      audio.play().catch(() => {
        setIsPlaying(false);
      });
    } else {
      audio.pause();
    }
  }, [currentTrack?.id, playbackMode, isPlaying]);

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
      if (audioRef.current) {
        audioRef.current.currentTime = 0;
      }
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
      setIsPlaying(true);
      if (startedTrackRef.current !== currentTrack.id) {
        startedTrackRef.current = currentTrack.id;
        void logInteraction(currentTrack, "play_start", currentTime, 0);
      }
      audio.play().catch(() => setIsPlaying(false));
    }
  }, [currentTrack, isPlaying, currentTime, logInteraction]);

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
        currentTime,
        duration,
        audioError,
        playQueue,
        playHighlight,
        openFullSong,
        togglePlay,
        nextTrack,
        prevTrack,
        seekTo,
        updateTrackInQueue,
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
