import React, { useEffect, useState } from "react";
import { Award, Edit3, Globe2, Lock, MapPin, Play, RefreshCw, Sparkles, UserCheck, UserPlus, Users, WifiOff } from "lucide-react";
import { api } from "../api/client";
import { useAudioPlayer } from "../context/AudioPlayerContext";
import type { PrivacySettings, TasteMatch, TasteProfile, Track } from "../types/music";

export const MyMusicDnaView: React.FC<{
  profile: TasteProfile | null;
  privacy: PrivacySettings | null;
  loading: boolean;
  refreshState: "idle" | "syncing" | "recomputed" | "unchanged" | "offline" | "error";
  isAuthenticated: boolean;
  onRequireAuth: () => void;
  onEditInterests: () => void;
  onForceRefresh: () => void;
  onPrivacyUpdated: (p: PrivacySettings) => void;
}> = ({
  profile,
  privacy,
  loading,
  refreshState,
  isAuthenticated,
  onRequireAuth,
  onEditInterests,
  onForceRefresh,
  onPrivacyUpdated,
}) => {
  const { openFullSong } = useAudioPlayer();
  const [matches, setMatches] = useState<TasteMatch[]>([]);
  const [savedTracks, setSavedTracks] = useState<Track[]>([]);

  useEffect(() => {
    if (!isAuthenticated) return;
    api.getTasteMatches().then((res) => setMatches(res.matches)).catch(() => {});
    api.getSavedTracks().then((res) => setSavedTracks(res.tracks)).catch(() => {});
  }, [isAuthenticated, profile?.data_points_count]);

  if (!isAuthenticated) {
    return (
      <div className="rounded-3xl border border-white/10 bg-white/[0.03] p-10 text-center space-y-4">
        <Sparkles className="mx-auto h-10 w-10 text-orange-400" />
        <h2 className="font-display text-2xl font-bold">My Music DNA</h2>
        <p className="mx-auto max-w-md text-sm text-slate-400">
          Sign in or try the instant India demo to build your personalized Music DNA across favourite singers, genres,
          languages, Indian states, moods, and compatible listeners.
        </p>
        <button
          onClick={onRequireAuth}
          className="rounded-2xl bg-gradient-to-r from-orange-500 to-rose-500 px-6 py-3 text-sm font-semibold text-white"
        >
          Sign In / Demo
        </button>
      </div>
    );
  }

  if (loading && !profile) {
    return <div className="p-10 text-center text-sm text-slate-400">Building My Music DNA...</div>;
  }
  if (!profile) return null;

  const toggleSaveActivity = async () => {
    if (!privacy) return;
    const updated = await api.updatePrivacy({ save_listening_history: !privacy.save_listening_history });
    onPrivacyUpdated(updated);
  };

  const toggleFollow = async (m: TasteMatch) => {
    if (m.is_following) await api.unfollowUser(m.user.id);
    else await api.followUser(m.user.id);
    setMatches((prev) => prev.map((x) => (x.user.id === m.user.id ? { ...x, is_following: !m.is_following } : x)));
  };

  return (
    <div className="space-y-6">
      {/* Header Card */}
      <div className="rounded-3xl border border-orange-500/25 bg-gradient-to-br from-[#27111a] via-[#131126] to-[#081a24] p-6 space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center gap-1.5 rounded-full bg-orange-500/20 px-3 py-1 text-xs font-semibold text-orange-200">
                <Award className="h-3.5 w-3.5" /> My Music DNA • {profile.archetype_badge}
              </span>
              {refreshState === "syncing" && (
                <span className="inline-flex items-center gap-1 rounded-full bg-cyan-500/15 px-2.5 py-1 text-[11px] font-medium text-cyan-200">
                  <RefreshCw className="h-3 w-3 animate-spin" /> Syncing taste...
                </span>
              )}
              {refreshState === "recomputed" && (
                <span className="rounded-full bg-emerald-500/15 px-2.5 py-1 text-[11px] font-medium text-emerald-200">
                  Updated from latest activity
                </span>
              )}
              {refreshState === "unchanged" && (
                <span className="rounded-full bg-white/10 px-2.5 py-1 text-[11px] text-slate-300">
                  Up to date
                </span>
              )}
              {(refreshState === "offline" || refreshState === "error") && (
                <span className="inline-flex items-center gap-1 rounded-full bg-amber-500/20 px-2.5 py-1 text-[11px] font-medium text-amber-200">
                  <WifiOff className="h-3 w-3" /> Offline cached profile
                </span>
              )}
            </div>
            <h2 className="font-display text-3xl font-extrabold text-white">{profile.archetype}</h2>
            <p className="text-sm text-slate-300 max-w-xl">{profile.archetype_tagline}</p>
            {profile.last_analyzed_at && (
              <p className="text-[11px] text-slate-400">
                Last analyzed: {new Date(profile.last_analyzed_at).toLocaleString()}
              </p>
            )}
            <div className="flex flex-wrap gap-1.5 pt-1">
              {profile.taste_tags.map((tag) => (
                <span key={tag} className="rounded-full bg-white/10 px-3 py-1 text-xs font-semibold text-amber-200">
                  {tag}
                </span>
              ))}
            </div>
          </div>

          <div className="flex flex-wrap gap-2">
            <button
              onClick={onForceRefresh}
              disabled={refreshState === "syncing"}
              className="inline-flex items-center gap-1.5 rounded-xl border border-white/15 bg-white/10 px-3.5 py-2 text-xs font-semibold text-white hover:bg-white/20 disabled:opacity-50"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${refreshState === "syncing" ? "animate-spin" : ""}`} /> Refresh DNA
            </button>
            <button
              onClick={onEditInterests}
              className="inline-flex items-center gap-1.5 rounded-xl border border-white/15 bg-white/10 px-4 py-2 text-xs font-semibold text-white hover:bg-white/20"
            >
              <Edit3 className="h-3.5 w-3.5" /> Edit Interests
            </button>
            {privacy && (
              <button
                onClick={toggleSaveActivity}
                className={`inline-flex items-center gap-1.5 rounded-xl border px-4 py-2 text-xs font-semibold transition ${
                  privacy.save_listening_history
                    ? "border-emerald-400/40 bg-emerald-500/15 text-emerald-200"
                    : "border-amber-400/40 bg-amber-500/15 text-amber-200"
                }`}
              >
                <Lock className="h-3.5 w-3.5" />
                {privacy.save_listening_history ? "Saving Listening Activity: ON" : "Listening Activity Paused"}
              </button>
            )}
          </div>
        </div>

        {/* India vs International */}
        <div className="max-w-md space-y-1">
          <div className="flex justify-between text-xs font-semibold">
            <span className="text-orange-300">Indian Music: {profile.indian_affinity_pct}% 🇮🇳</span>
            <span className="text-cyan-300">International: {profile.international_affinity_pct}% 🌐</span>
          </div>
          <div className="flex h-2.5 w-full overflow-hidden rounded-full bg-white/10">
            <div className="bg-gradient-to-r from-orange-500 to-rose-500" style={{ width: `${profile.indian_affinity_pct}%` }} />
            <div className="bg-cyan-400" style={{ width: `${profile.international_affinity_pct}%` }} />
          </div>
        </div>
      </div>

      {/* Taste Percentages Grid */}
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {[
          { title: "Favourite Genres", items: profile.dominant_genres, bar: "bg-rose-500" },
          { title: "Preferred Languages", items: profile.favorite_languages, bar: "bg-orange-400" },
          { title: "States & Regions", items: profile.regional_preferences, bar: "bg-cyan-400" },
          { title: "Dominant Moods", items: profile.dominant_moods, bar: "bg-violet-500" },
          { title: "Favourite Decades", items: profile.preferred_decades, bar: "bg-amber-400" },
          { title: "Favourite Singers", items: profile.favorite_artists.slice(0, 6), bar: "bg-emerald-400" },
        ].map((card) => (
          <div key={card.title} className="rounded-3xl border border-white/10 bg-white/[0.03] p-5 space-y-3">
            <h3 className="font-display text-base font-bold text-white">{card.title}</h3>
            <div className="space-y-2">
              {card.items.slice(0, 6).map((item) => (
                <div key={item.name} className="space-y-1">
                  <div className="flex justify-between text-xs">
                    <span className="truncate font-medium text-slate-200">{item.name}</span>
                    <span className="font-semibold text-white tabular-nums">{item.percentage}%</span>
                  </div>
                  <div className="h-1.5 w-full overflow-hidden rounded-full bg-white/10">
                    <div className={`h-full rounded-full ${card.bar}`} style={{ width: `${item.percentage}%` }} />
                  </div>
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>

      {/* Personalised Recommendations & Saved Songs */}
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-3xl border border-white/10 bg-white/[0.03] p-5 space-y-3">
          <div className="flex items-center gap-2">
            <Globe2 className="h-4 w-4 text-orange-400" />
            <h3 className="font-display text-lg font-bold">Personalised For Your DNA</h3>
          </div>
          <div className="space-y-2.5">
            {profile.recommended_tracks.slice(0, 6).map((t, idx) => (
              <div key={t.id} className="flex items-center justify-between gap-3 rounded-2xl bg-white/[0.03] p-3 border border-white/10">
                <div className="flex items-center gap-3 min-w-0">
                  <img
                    src={t.artwork_url || "https://placehold.co/80x80/18182b/white?text=R"}
                    alt={t.title}
                    className="h-11 w-11 rounded-xl object-cover flex-shrink-0"
                  />
                  <div className="min-w-0">
                    <div className="truncate text-sm font-semibold text-white">{t.title}</div>
                    <div className="truncate text-xs text-slate-400">
                      {t.artist} • {t.language}
                    </div>
                    {t.recommendation_reason && (
                      <div className="truncate text-[11px] text-orange-300">{t.recommendation_reason}</div>
                    )}
                  </div>
                </div>
                <button
                  onClick={() => openFullSong(t, profile.recommended_tracks, idx)}
                  className="flex h-9 w-9 flex-shrink-0 items-center justify-center rounded-full bg-white text-slate-950 hover:scale-105 transition"
                >
                  <Play className="h-4 w-4 fill-current ml-0.5" />
                </button>
              </div>
            ))}
          </div>
        </div>

        {/* Similar Listeners & Saved */}
        <div className="space-y-5">
          <div className="rounded-3xl border border-white/10 bg-white/[0.03] p-5 space-y-3">
            <div className="flex items-center gap-2">
              <Users className="h-4 w-4 text-rose-400" />
              <h3 className="font-display text-lg font-bold">Similar Listeners & Compatibility</h3>
            </div>
            <div className="space-y-2.5">
              {matches.slice(0, 4).map((m) => (
                <div key={m.user.id} className="flex items-center justify-between gap-3 rounded-2xl border border-white/10 bg-white/[0.02] p-3">
                  <div className="flex items-center gap-3 min-w-0">
                    <div
                      className="flex h-10 w-10 flex-shrink-0 items-center justify-center rounded-xl font-bold text-white"
                      style={{ backgroundColor: m.user.avatar_color }}
                    >
                      {m.user.display_name.slice(0, 1).toUpperCase()}
                    </div>
                    <div className="min-w-0">
                      <div className="truncate text-sm font-semibold text-white">{m.user.display_name}</div>
                      <div className="flex items-center gap-2 text-xs text-slate-400">
                        <span className="inline-flex items-center gap-0.5 text-orange-300">
                          <MapPin className="h-3 w-3" /> {m.user.city || m.user.home_region}
                        </span>
                        <span>• {m.shared_languages.slice(0, 2).join(", ")}</span>
                      </div>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="rounded-full bg-orange-500/20 px-2.5 py-1 text-xs font-bold text-orange-200">
                      {Math.round(m.compatibility_score)}%
                    </span>
                    <button
                      onClick={() => toggleFollow(m)}
                      className="rounded-xl border border-white/15 bg-white/5 p-2 text-slate-200 hover:bg-white/15"
                    >
                      {m.is_following ? <UserCheck className="h-4 w-4 text-emerald-400" /> : <UserPlus className="h-4 w-4" />}
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {savedTracks.length > 0 && (
            <div className="rounded-3xl border border-white/10 bg-white/[0.03] p-5 space-y-2.5">
              <h3 className="font-display text-base font-bold">Saved Songs ({savedTracks.length})</h3>
              {savedTracks.slice(0, 4).map((t, idx) => (
                <div key={t.id} className="flex items-center justify-between gap-2 text-xs">
                  <span className="truncate text-slate-200">
                    {t.title} — <span className="text-slate-400">{t.artist}</span>
                  </span>
                  <button
                    onClick={() => openFullSong(t, savedTracks, idx)}
                    className="rounded-full bg-white/10 px-2.5 py-1 text-white hover:bg-white/20"
                  >
                    Play
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
