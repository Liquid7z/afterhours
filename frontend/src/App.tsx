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

const AfterhoursShell: React.FC<{
  user: UserProfile | null;
  privacy: PrivacySettings | null;
  setUser: (u: UserProfile | null) => void;
  setPrivacy: (p: PrivacySettings | null) => void;
  tasteProfile: TasteProfile | null;
  loadingTaste: boolean;
  refreshState: TasteRefreshState;
  triggerTasteRefresh: (options?: { force?: boolean; mode?: "for_you" | "trending" | "full_songs" }) => Promise<Track[] | null>;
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
  const { updateTrackInQueue } = useAudioPlayer();
  const [page, setPage] = useState<NavPage>("scroll");
  const [feedMode, setFeedMode] = useState<"for_you" | "trending" | "full_songs">("for_you");
  const [feedTracks, setFeedTracks] = useState<Track[]>(() => readCachedJson<Track[]>(FEED_CACHE_KEY) || []);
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
      if (user) void triggerTasteRefresh({ mode: feedMode });
    };
    const onOffline = () => setIsOffline(true);
    window.addEventListener("online", onOnline);
    window.addEventListener("offline", onOffline);
    return () => {
      window.removeEventListener("online", onOnline);
      window.removeEventListener("offline", onOffline);
    };
  }, [user, feedMode, triggerTasteRefresh]);

  const loadFeed = useCallback(
    async (mode: "for_you" | "trending" | "full_songs" = feedMode) => {
      try {
        const res = await api.getFeed(mode);
        setFeedTracks(res.tracks);
        writeCachedJson(FEED_CACHE_KEY, res.tracks);
      } catch {
        const cached = readCachedJson<Track[]>(FEED_CACHE_KEY);
        if (cached?.length && feedTracks.length === 0) {
          setFeedTracks(cached);
        }
      }
    },
    [feedMode],
  );

  // Automatic asynchronous taste refresh on page reload / app mount or login
  useEffect(() => {
    if (!user) {
      initialMountSyncedRef.current = null;
      void loadFeed(feedMode);
      return;
    }

    const syncKey = `${user.id}:${feedMode}`;
    if (initialMountSyncedRef.current !== syncKey) {
      initialMountSyncedRef.current = syncKey;
      // Non-blocking background taste refresh & feed update
      void triggerTasteRefresh({ mode: feedMode }).then((updatedFeed) => {
        if (updatedFeed && updatedFeed.length > 0) {
          setFeedTracks(updatedFeed);
          writeCachedJson(FEED_CACHE_KEY, updatedFeed);
        } else if (feedTracks.length === 0) {
          void loadFeed(feedMode);
        }
      });
    }
  }, [user?.id, feedMode, triggerTasteRefresh, loadFeed]);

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
      void triggerTasteRefresh({ mode: feedMode });
    } catch {
      notify("Unable to update like while offline");
    }
  };

  const handleSave = async (track: Track) => {
    if (!user) {
      setShowAuthModal(true);
      return;
    }
    try {
      await api.saveTrack(track.id);
      void triggerTasteRefresh({ mode: feedMode });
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
    setUser(null);
    setPrivacy(null);
    void loadFeed(feedMode);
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

          {/* Subtle non-blocking taste refresh status */}
          {user && (
            <div className="mt-5 rounded-2xl border border-white/10 bg-white/[0.03] px-3.5 py-2.5 text-[11px]">
              {refreshState === "syncing" && (
                <span className="flex items-center gap-1.5 text-cyan-300">
                  <RefreshCw className="h-3 w-3 animate-spin" /> Refreshing Music DNA...
                </span>
              )}
              {refreshState === "recomputed" && (
                <span className="text-emerald-300 font-medium">Music DNA refreshed</span>
              )}
              {refreshState === "unchanged" && (
                <span className="text-slate-400">Music DNA up to date</span>
              )}
              {(refreshState === "offline" || refreshState === "error" || isOffline) && (
                <button
                  onClick={() => void triggerTasteRefresh({ force: true, mode: feedMode })}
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
      <div className="flex-1 lg:pl-60 pb-32 lg:pb-24">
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

        <main className="mx-auto max-w-6xl p-3 sm:p-6">
          {(isOffline || refreshState === "offline") && (
            <div className="mb-3 flex items-center justify-between rounded-2xl border border-amber-500/30 bg-amber-500/10 px-4 py-2 text-xs text-amber-200">
              <span className="inline-flex items-center gap-2">
                <WifiOff className="h-3.5 w-3.5" /> Offline or connection interrupted — showing saved Music DNA & tracks.
              </span>
              <button
                onClick={() => void triggerTasteRefresh({ force: true, mode: feedMode })}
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
              onChangeMode={setFeedMode}
              onLike={handleLike}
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

          {page === "states" && (
            <IndianStatesView onLike={handleLike} onSave={handleSave} onShare={handleShare} />
          )}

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
                void triggerTasteRefresh({ force: true, mode: feedMode }).then((updatedFeed) => {
                  if (updatedFeed?.length) setFeedTracks(updatedFeed);
                });
              }}
              onPrivacyUpdated={(p) => {
                setPrivacy(p);
                void triggerTasteRefresh({ mode: feedMode });
              }}
            />
          )}
        </main>
      </div>

      {/* Persistent Player */}
      <PersistentPlayer onLike={handleLike} onSave={handleSave} onShare={handleShare} />

      {/* Mobile Bottom Nav */}
      <nav className="fixed bottom-0 inset-x-0 z-40 flex lg:hidden border-t border-white/10 bg-[#0b0b14]/95 backdrop-blur-xl">
        {navItems.map((item) => {
          const Icon = item.icon;
          const active = page === item.id;
          return (
            <button
              key={item.id}
              onClick={() => setPage(item.id)}
              className={`flex flex-1 flex-col items-center py-2.5 text-[10px] font-semibold ${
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
            void triggerTasteRefresh({ force: true, mode: feedMode }).then((updatedFeed) => {
              if (updatedFeed?.length) setFeedTracks(updatedFeed);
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
  const inFlightRefreshRef = useRef<Promise<Track[] | null> | null>(null);

  const triggerTasteRefresh = useCallback(
    async (options?: { force?: boolean; mode?: "for_you" | "trending" | "full_songs" }): Promise<Track[] | null> => {
      if (!localStorage.getItem("afterhours_token")) {
        setTasteProfile(null);
        setRefreshState("idle");
        return null;
      }
      if (inFlightRefreshRef.current && !options?.force) {
        return inFlightRefreshRef.current;
      }

      const task = (async () => {
        setRefreshState("syncing");
        if (!tasteProfile) setLoadingTaste(true);
        try {
          const res = await api.refreshTaste({
            force: options?.force,
            includeFeed: true,
            feedMode: options?.mode || "for_you",
          });
          setTasteProfile(res.profile);
          writeCachedJson(TASTE_CACHE_KEY, res.profile);
          setRefreshState(res.refreshed ? "recomputed" : "unchanged");
          return res.feed_tracks ?? null;
        } catch {
          setRefreshState(navigator.onLine ? "error" : "offline");
          return null;
        } finally {
          setLoadingTaste(false);
          inFlightRefreshRef.current = null;
        }
      })();

      inFlightRefreshRef.current = task;
      return task;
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
    <AudioPlayerProvider isAuthenticated={Boolean(user)} onActivityRecorded={() => void triggerTasteRefresh()}>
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
