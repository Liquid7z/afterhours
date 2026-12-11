import React, { useCallback, useEffect, useRef, useState } from "react";
import { BarChart3, Compass, Disc3, LogIn, LogOut, MapPin, Radio, RefreshCw, WifiOff } from "lucide-react";
import { api, setToken } from "./api/client";
import { AuthModal, OnboardingPreferencesModal } from "./components/AuthOnboardingModal";
import { IndiaHubView } from "./components/IndiaHubView";
import { IndianStatesView } from "./components/IndianStatesView";
import { MyMusicDnaView } from "./components/MyMusicDnaView";
import { PersistentPlayer } from "./components/PersistentPlayer";
import { ScrollDiscoveryView } from "./components/ScrollDiscoveryView";
import { AudioPlayerProvider, useAudioPlayer } from "./context/AudioPlayerContext";
import type { PrivacySettings, TasteProfile, Track, UserProfile } from "./types/music";

type NavPage = "scroll" | "hub" | "states" | "dna";
type TasteRefreshState = "idle" | "syncing" | "recomputed" | "unchanged" | "offline" | "error";

const TASTE_CACHE_KEY = "afterhours_taste_cache";
const FEED_CACHE_KEY = "afterhours_feed_cache";
const GUEST_SEEN_KEY = "afterhours_guest_seen_ids";

function getSessionId(): string {
  let sid = sessionStorage.getItem("afterhours_session_id");
  if (!sid) {
    sid = `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
    sessionStorage.setItem("afterhours_session_id", sid);
  }
  return sid;
}

function readCachedJson<T>(key: string): T | null {
  try {
    const raw = localStorage.getItem(key);
    return raw ? (JSON.parse(raw) as T) : null;
  } catch {
    return null;
  }
}

function writeCachedJson(key: string, value: unknown): void {
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch {
    // ignore storage quota errors
  }
}

function appendGuestSeen(ids: string[]): string[] {
  const prev = readCachedJson<string[]>(GUEST_SEEN_KEY) || [];
  const merged = Array.from(new Set([...prev, ...ids])).slice(-150);
  writeCachedJson(GUEST_SEEN_KEY, merged);
  return merged;
}

const AfterhoursShell: React.FC<{
  user: UserProfile | null;
  privacy: PrivacySettings | null;
  setUser: (u: UserProfile | null) => void;
  setPrivacy: (p: PrivacySettings | null) => void;
  tasteProfile: TasteProfile | null;
  loadingTaste: boolean;
  refreshState: TasteRefreshState;
  triggerTasteRefresh: (options?: {
    force?: boolean;
    includeFeed?: boolean;
    mode?: "for_you" | "trending" | "full_songs";
    excludeIds?: string[];
  }) => Promise<{ tracks: Track[] | null; exhausted: boolean }>;
  showAuthModal: boolean;
  setShowAuthModal: (v: boolean) => void;
  showOnboarding: boolean;
  setShowOnboarding: (v: boolean) => void;
}> = ({
  user,
  privacy,
  setUser,
  setPrivacy,
  tasteProfile,
  loadingTaste,
  refreshState,
  triggerTasteRefresh,
  showAuthModal,
  setShowAuthModal,
  showOnboarding,
  setShowOnboarding,
}) => {
  const { updateTrackInQueue, removeTrackFromQueue } = useAudioPlayer();
  const [page, setPage] = useState<NavPage>("scroll");
  const [feedMode, setFeedMode] = useState<"for_you" | "trending" | "full_songs">("for_you");
  const [feedTracks, setFeedTracks] = useState<Track[]>([]);
  const [feedExhausted, setFeedExhausted] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);
  const [toast, setToast] = useState<string | null>(null);
  const [isOffline, setIsOffline] = useState<boolean>(!navigator.onLine);
  const initialMountSyncedRef = useRef<string | null>(null);

  const notify = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(null), 2600);
  };

  useEffect(() => {
    const onOnline = () => {
      setIsOffline(false);
      if (user) void triggerTasteRefresh({ includeFeed: false, mode: feedMode });
    };
    const onOffline = () => setIsOffline(true);
    window.addEventListener("online", onOnline);
    window.addEventListener("offline", onOffline);
    return () => {
      window.removeEventListener("online", onOnline);
      window.removeEventListener("offline", onOffline);
    };
  }, [user, feedMode, triggerTasteRefresh]);

  const loadInitialFeed = useCallback(
    async (mode: "for_you" | "trending" | "full_songs" = feedMode, exclude: string[] = []) => {
      try {
        const guestSeen = user ? [] : readCachedJson<string[]>(GUEST_SEEN_KEY) || [];
        const allExclude = Array.from(new Set([...exclude, ...guestSeen]));
        const res = await api.getFeed(mode, { limit: 12, excludeIds: allExclude, sessionId: getSessionId() });
        setFeedTracks(res.tracks);
        setFeedExhausted(res.exhausted);
        if (res.tracks.length > 0) {
          writeCachedJson(FEED_CACHE_KEY, res.tracks);
          if (!user) appendGuestSeen(res.tracks.map((t) => t.id));
        }
      } catch {
        const cached = readCachedJson<Track[]>(FEED_CACHE_KEY);
        if (cached?.length) setFeedTracks(cached);
      }
    },
    [feedMode, user],
  );

  // On mount / reload / mode change: fetch fresh non-repeating batch (and async taste refresh when signed in)
  useEffect(() => {
    const syncKey = `${user?.id || "guest"}:${feedMode}`;
    if (initialMountSyncedRef.current === syncKey) return;
    initialMountSyncedRef.current = syncKey;

    if (!user) {
      void loadInitialFeed(feedMode);
      return;
    }

    void triggerTasteRefresh({ includeFeed: true, mode: feedMode }).then((res) => {
      if (res.tracks !== null) {
        setFeedTracks(res.tracks);
        setFeedExhausted(res.exhausted);
        if (res.tracks.length > 0) writeCachedJson(FEED_CACHE_KEY, res.tracks);
      } else {
        void loadInitialFeed(feedMode);
      }
    });
  }, [user?.id, feedMode, triggerTasteRefresh, loadInitialFeed]);

  const loadMoreFeed = useCallback(async () => {
    if (loadingMore || feedExhausted) return;
    setLoadingMore(true);
    try {
      const currentIds = feedTracks.map((t) => t.id);
      const guestSeen = user ? [] : readCachedJson<string[]>(GUEST_SEEN_KEY) || [];
      const excludeIds = Array.from(new Set([...currentIds, ...guestSeen]));
      const res = await api.getFeed(feedMode, { limit: 10, excludeIds, sessionId: getSessionId() });
      const existingSet = new Set(currentIds);
      const freshOnly = res.tracks.filter((t) => !existingSet.has(t.id));
      if (freshOnly.length > 0) {
        setFeedTracks((prev) => [...prev, ...freshOnly]);
        if (!user) appendGuestSeen(freshOnly.map((t) => t.id));
      }
      setFeedExhausted(res.exhausted || freshOnly.length === 0);
    } finally {
      setLoadingMore(false);
    }
  }, [loadingMore, feedExhausted, feedTracks, feedMode, user]);

  const handleResetCooldown = async () => {
    try {
      if (user) {
        await api.resetFeedCooldown();
      } else {
        localStorage.removeItem(GUEST_SEEN_KEY);
      }
      setFeedExhausted(false);
      await loadInitialFeed(feedMode);
      notify("Feed cooldown cleared — discovering fresh tracks!");
    } catch {
      notify("Unable to reset feed right now");
    }
  };

  const handleLike = async (track: Track) => {
    if (!user) {
      setShowAuthModal(true);
      return;
    }
    try {
      const res = track.liked_by_me ? await api.unlikeTrack(track.id) : await api.likeTrack(track.id);
      updateTrackInQueue(track.id, { liked_by_me: res.liked, likes_count: res.likes_count });
      setFeedTracks((prev) =>
        prev.map((t) => (t.id === track.id ? { ...t, liked_by_me: res.liked, likes_count: res.likes_count } : t)),
      );
      void triggerTasteRefresh({ includeFeed: false, mode: feedMode });
    } catch {
      notify("Unable to update like while offline");
    }
  };

  const handleDislike = async (track: Track) => {
    if (!user) {
      setShowAuthModal(true);
      return;
    }
    try {
      await api.dislikeTrack(track.id);
      removeTrackFromQueue(track.id);
      setFeedTracks((prev) => prev.filter((t) => t.id !== track.id));
      void triggerTasteRefresh({ includeFeed: false, mode: feedMode });
      notify(`Marked "${track.title}" as Not Interested`);
    } catch {
      notify("Unable to update preference while offline");
    }
  };

  const handleSave = async (track: Track) => {
    if (!user) {
      setShowAuthModal(true);
      return;
    }
    try {
      await api.saveTrack(track.id);
      void triggerTasteRefresh({ includeFeed: false, mode: feedMode });
      notify(`Saved "${track.title}"`);
    } catch {
      notify("Unable to save track while offline");
    }
  };

  const handleShare = async (track: Track) => {
    const shareText = `Listening to "${track.title}" by ${track.artist} on AFTERHOURS`;
    const shareUrl = track.attribution_url || window.location.href;
    if (navigator.share) {
      try {
        await navigator.share({ title: track.title, text: shareText, url: shareUrl });
        return;
      } catch {
        // fallback to clipboard
      }
    }
    await navigator.clipboard.writeText(`${shareText} — ${shareUrl}`);
    notify("Song link copied to clipboard");
  };

  const handleLogout = () => {
    setToken(null);
    localStorage.removeItem(TASTE_CACHE_KEY);
    initialMountSyncedRef.current = null;
    setUser(null);
    setPrivacy(null);
    void loadInitialFeed(feedMode);
  };

  const navItems: Array<{ id: NavPage; label: string; icon: React.FC<{ className?: string }> }> = [
    { id: "scroll", label: "Scroll", icon: Radio },
    { id: "hub", label: "India Hub", icon: Compass },
    { id: "states", label: "28 States", icon: MapPin },
    { id: "dna", label: "My Music DNA", icon: BarChart3 },
  ];

  return (
    <div className="min-h-screen bg-[#07070d] text-white flex flex-col lg:flex-row">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:flex lg:w-60 lg:flex-col lg:fixed lg:inset-y-0 border-r border-white/10 bg-[#0b0b14] p-5 justify-between z-30">
        <div>
          <div className="flex items-center gap-3 mb-7">
            <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-gradient-to-br from-orange-500 via-rose-500 to-violet-600 shadow-lg">
              <Disc3 className="h-5 w-5 text-white" />
            </div>
            <div>
              <span className="font-display text-lg font-extrabold tracking-tight">AFTERHOURS</span>
              <span className="block text-[10px] uppercase tracking-widest text-orange-400">Scroll • Discover • Listen</span>
            </div>
          </div>

          <nav className="space-y-1.5">
            {navItems.map((item) => {
              const Icon = item.icon;
              const active = page === item.id;
              return (
                <button
                  key={item.id}
                  onClick={() => setPage(item.id)}
                  className={`flex w-full items-center gap-3 rounded-2xl px-4 py-3 text-sm font-semibold transition ${
                    active
                      ? "bg-gradient-to-r from-orange-500/20 to-rose-500/15 text-white border border-orange-500/35"
                      : "text-slate-400 hover:bg-white/5 hover:text-white"
                  }`}
                >
                  <Icon className={`h-4 w-4 ${active ? "text-orange-400" : ""}`} />
                  {item.label}
                </button>
              );
            })}
          </nav>

          {user && (
            <div className="mt-5 rounded-2xl border border-white/10 bg-white/[0.03] px-3.5 py-2.5 text-[11px]">
              {refreshState === "syncing" && (
                <span className="flex items-center gap-1.5 text-cyan-300">
                  <RefreshCw className="h-3 w-3 animate-spin" /> Refreshing Music DNA...
                </span>
              )}
              {refreshState === "recomputed" && <span className="text-emerald-300 font-medium">Music DNA refreshed</span>}
              {refreshState === "unchanged" && <span className="text-slate-400">Music DNA up to date</span>}
              {(refreshState === "offline" || refreshState === "error" || isOffline) && (
                <button
                  onClick={() => void triggerTasteRefresh({ force: true, includeFeed: false, mode: feedMode })}
                  className="flex items-center gap-1.5 text-amber-300 hover:text-amber-200"
                >
                  <WifiOff className="h-3 w-3" /> Offline cache • Tap to retry
                </button>
              )}
            </div>
          )}
        </div>

        <div className="space-y-2.5 border-t border-white/10 pt-4">
          {user ? (
            <div className="flex items-center justify-between gap-2">
              <button onClick={() => setPage("dna")} className="flex items-center gap-2.5 min-w-0 text-left">
                <div
                  className="flex h-8 w-8 flex-shrink-0 items-center justify-center rounded-full text-xs font-bold text-white"
                  style={{ backgroundColor: user.avatar_color }}
                >
                  {user.display_name.slice(0, 1).toUpperCase()}
                </div>
                <div className="min-w-0">
                  <div className="truncate text-xs font-semibold text-white">{user.display_name}</div>
                  <div className="truncate text-[10px] text-slate-400">{user.city || "India"}</div>
                </div>
              </button>
              <button
                onClick={handleLogout}
                title="Sign out"
                className="rounded-xl border border-white/10 bg-white/5 p-2 text-slate-300 hover:text-rose-300"
              >
                <LogOut className="h-3.5 w-3.5" />
              </button>
            </div>
          ) : (
            <button
              onClick={() => setShowAuthModal(true)}
              className="flex w-full items-center justify-center gap-2 rounded-2xl bg-gradient-to-r from-orange-500 to-rose-500 py-2.5 text-xs font-semibold text-white"
            >
              <LogIn className="h-4 w-4" /> Sign In / Demo
            </button>
          )}
        </div>
      </aside>

      {/* Main Stage */}
      <div className={`flex-1 lg:pl-60 ${page === "scroll" ? "pb-16 lg:pb-0" : "pb-32 lg:pb-24"}`}>
        {page !== "scroll" && (
          <header className="sticky top-0 z-20 flex items-center justify-between border-b border-white/10 bg-[#07070d]/85 px-4 sm:px-6 py-3 backdrop-blur-xl lg:hidden">
            <div className="flex items-center gap-2">
              <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-gradient-to-br from-orange-500 to-rose-500">
                <Disc3 className="h-4 w-4 text-white" />
              </div>
              <span className="font-display text-base font-extrabold tracking-tight">AFTERHOURS 🇮🇳</span>
            </div>
            <div className="flex items-center gap-2">
              {refreshState === "syncing" && <RefreshCw className="h-3.5 w-3.5 animate-spin text-cyan-300" />}
              {!user ? (
                <button
                  onClick={() => setShowAuthModal(true)}
                  className="inline-flex items-center gap-1 rounded-full bg-orange-500 px-3.5 py-1.5 text-xs font-semibold text-white"
                >
                  <LogIn className="h-3.5 w-3.5" /> Sign In
                </button>
              ) : (
                <button onClick={() => setPage("dna")} className="rounded-full bg-white/10 px-3 py-1 text-xs font-semibold">
                  {user.display_name}
                </button>
              )}
            </div>
          </header>
        )}

        <main className={page === "scroll" ? "mx-auto max-w-4xl sm:p-4" : "mx-auto max-w-6xl p-3 sm:p-6"}>
          {(isOffline || refreshState === "offline") && (
            <div className="mb-3 flex items-center justify-between rounded-2xl border border-amber-500/30 bg-amber-500/10 px-4 py-2 text-xs text-amber-200">
              <span className="inline-flex items-center gap-2">
                <WifiOff className="h-3.5 w-3.5" /> Offline or connection interrupted — showing saved Music DNA & tracks.
              </span>
              <button
                onClick={() => void triggerTasteRefresh({ force: true, includeFeed: false, mode: feedMode })}
                className="rounded-lg bg-amber-400/20 px-2.5 py-1 font-semibold hover:bg-amber-400/30"
              >
                Retry
              </button>
            </div>
          )}

          {page === "scroll" && (
            <ScrollDiscoveryView
              tracks={feedTracks}
              feedMode={feedMode}
              exhausted={feedExhausted}
              loadingMore={loadingMore}
              onChangeMode={(m) => {
                initialMountSyncedRef.current = null;
                setFeedExhausted(false);
                setFeedMode(m);
              }}
              onLoadMore={loadMoreFeed}
              onResetCooldown={handleResetCooldown}
              onOpenHub={() => setPage("hub")}
              onLike={handleLike}
              onDislike={handleDislike}
              onSave={handleSave}
              onShare={handleShare}
            />
          )}

          {page === "hub" && (
            <IndiaHubView
              onOpenStates={() => setPage("states")}
              onLike={handleLike}
              onSave={handleSave}
              onShare={handleShare}
            />
          )}

          {page === "states" && <IndianStatesView onLike={handleLike} onSave={handleSave} onShare={handleShare} />}

          {page === "dna" && (
            <MyMusicDnaView
              profile={tasteProfile}
              privacy={privacy}
              loading={loadingTaste}
              refreshState={refreshState}
              isAuthenticated={Boolean(user)}
              onRequireAuth={() => setShowAuthModal(true)}
              onEditInterests={() => setShowOnboarding(true)}
              onForceRefresh={() => {
                void triggerTasteRefresh({ force: true, includeFeed: true, mode: feedMode }).then((res) => {
                  if (res.tracks?.length) setFeedTracks(res.tracks);
                });
              }}
              onPrivacyUpdated={(p) => {
                setPrivacy(p);
                void triggerTasteRefresh({ includeFeed: false, mode: feedMode });
              }}
            />
          )}
        </main>
      </div>

      {/* Persistent Player (mini bar hidden on full-screen Scroll tab) */}
      <PersistentPlayer hideMiniBar={page === "scroll"} onLike={handleLike} onSave={handleSave} onShare={handleShare} />

      {/* Mobile Bottom Nav */}
      <nav className="fixed bottom-0 inset-x-0 z-40 flex lg:hidden border-t border-white/10 bg-[#0b0b14]/95 backdrop-blur-xl h-16">
        {navItems.map((item) => {
          const Icon = item.icon;
          const active = page === item.id;
          return (
            <button
              key={item.id}
              onClick={() => setPage(item.id)}
              className={`flex flex-1 flex-col items-center justify-center text-[10px] font-semibold ${
                active ? "text-orange-400" : "text-slate-400"
              }`}
            >
              <Icon className="h-4 w-4 mb-0.5" />
              {item.label}
            </button>
          );
        })}
      </nav>

      {toast && (
        <div className="fixed top-5 right-5 z-50 rounded-2xl border border-white/15 bg-[#161626] px-4 py-2.5 text-xs font-semibold text-white shadow-2xl">
          {toast}
        </div>
      )}

      {showAuthModal && (
        <AuthModal
          onAuthenticated={(u, p) => {
            initialMountSyncedRef.current = null;
            setUser(u);
            setPrivacy(p);
            setShowAuthModal(false);
            if (!u.onboarding_completed) setShowOnboarding(true);
          }}
          onClose={() => setShowAuthModal(false)}
        />
      )}

      {showOnboarding && user && (
        <OnboardingPreferencesModal
          user={user}
          onSaved={(updated) => {
            setUser(updated);
            setShowOnboarding(false);
            void triggerTasteRefresh({ force: true, includeFeed: true, mode: feedMode }).then((res) => {
              if (res.tracks?.length) setFeedTracks(res.tracks);
            });
          }}
          onClose={() => setShowOnboarding(false)}
        />
      )}
    </div>
  );
};

export function App() {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [privacy, setPrivacy] = useState<PrivacySettings | null>(null);
  const [tasteProfile, setTasteProfile] = useState<TasteProfile | null>(() => readCachedJson<TasteProfile>(TASTE_CACHE_KEY));
  const [loadingTaste, setLoadingTaste] = useState(false);
  const [refreshState, setRefreshState] = useState<TasteRefreshState>("idle");
  const [showAuthModal, setShowAuthModal] = useState(false);
  const [showOnboarding, setShowOnboarding] = useState(false);

  const triggerTasteRefresh = useCallback(
    async (options?: {
      force?: boolean;
      includeFeed?: boolean;
      mode?: "for_you" | "trending" | "full_songs";
      excludeIds?: string[];
    }): Promise<{ tracks: Track[] | null; exhausted: boolean }> => {
      if (!localStorage.getItem("afterhours_token")) {
        setTasteProfile(null);
        setRefreshState("idle");
        return { tracks: null, exhausted: false };
      }

      setRefreshState("syncing");
      if (!tasteProfile) setLoadingTaste(true);
      try {
        const res = await api.refreshTaste({
          force: options?.force,
          includeFeed: options?.includeFeed ?? false,
          feedMode: options?.mode || "for_you",
          excludeIds: options?.excludeIds,
        });
        setTasteProfile(res.profile);
        writeCachedJson(TASTE_CACHE_KEY, res.profile);
        setRefreshState(res.refreshed ? "recomputed" : "unchanged");
        return {
          tracks: res.feed_tracks ?? null,
          exhausted: Boolean(res.feed_exhausted),
        };
      } catch {
        setRefreshState(navigator.onLine ? "error" : "offline");
        return { tracks: null, exhausted: false };
      } finally {
        setLoadingTaste(false);
      }
    },
    [tasteProfile],
  );

  useEffect(() => {
    const token = localStorage.getItem("afterhours_token");
    if (token) {
      api
        .getMe()
        .then((res) => {
          setUser(res.user);
          setPrivacy(res.privacy);
        })
        .catch(() => setToken(null));
    }
  }, []);

  return (
    <AudioPlayerProvider
      isAuthenticated={Boolean(user)}
      onActivityRecorded={() => void triggerTasteRefresh({ includeFeed: false })}
    >
      <AfterhoursShell
        user={user}
        privacy={privacy}
        setUser={setUser}
        setPrivacy={setPrivacy}
        tasteProfile={tasteProfile}
        loadingTaste={loadingTaste}
        refreshState={refreshState}
        triggerTasteRefresh={triggerTasteRefresh}
        showAuthModal={showAuthModal}
        setShowAuthModal={setShowAuthModal}
        showOnboarding={showOnboarding}
        setShowOnboarding={setShowOnboarding}
      />
    </AudioPlayerProvider>
  );
}

export default App;
