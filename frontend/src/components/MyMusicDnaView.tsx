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
      <div className="rounded-2xl border border-[#C8A253]/20 bg-[#14120F] p-10 text-center space-y-4">
        <Sparkles className="mx-auto h-10 w-10 text-[#C8A253]" />
        <h2 className="font-display text-3xl font-semibold text-[#F4EFE6]">My Music DNA</h2>
        <p className="mx-auto max-w-md text-sm text-[#A89F91]">
          Sign in or try the instant demo to build your personalized Music DNA across favourite singers, genres,
          languages, moods, and compatible listeners.
        </p>
        <button
          onClick={onRequireAuth}
          className="rounded-xl bg-[#C8A253] px-6 py-3 text-sm font-bold text-[#0A0908] hover:bg-[#D8B568] transition"
        >
          Sign In / Demo
        </button>
      </div>
    );
  }

  if (loading && !profile) {
    return <div className="p-10 text-center text-sm text-[#A89F91]">Building My Music DNA...</div>;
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
      <div className="rounded-2xl border border-[#C8A253]/25 bg-gradient-to-br from-[#1C1812] via-[#14120F] to-[#0D0C0A] p-6 sm:p-7 space-y-5 shadow-xl">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center gap-1.5 rounded-full border border-[#C8A253]/35 bg-[#C8A253]/12 px-3 py-1 text-xs font-medium text-[#E5C989]">
                <Award className="h-3.5 w-3.5 text-[#C8A253]" /> My Music DNA • {profile.archetype_badge}
              </span>
              {refreshState === "syncing" && (
                <span className="inline-flex items-center gap-1 rounded-full bg-[#C8A253]/15 px-2.5 py-1 text-[11px] font-medium text-[#E5C989]">
                  <RefreshCw className="h-3 w-3 animate-spin" /> Syncing taste...
                </span>
              )}
              {refreshState === "recomputed" && (
                <span className="rounded-full border border-[#6F8F72]/30 bg-[#6F8F72]/15 px-2.5 py-1 text-[11px] font-medium text-[#A5C7A8]">
                  Updated from latest activity
                </span>
              )}
              {refreshState === "unchanged" && (
                <span className="rounded-full bg-[#F4EFE6]/[0.07] px-2.5 py-1 text-[11px] text-[#A89F91]">
                  Up to date
                </span>
              )}
              {(refreshState === "offline" || refreshState === "error") && (
                <span className="inline-flex items-center gap-1 rounded-full bg-[#C8A253]/15 px-2.5 py-1 text-[11px] font-medium text-[#E5C989]">
                  <WifiOff className="h-3 w-3" /> Offline cached profile
                </span>
              )}
            </div>
            <h2 className="font-display text-3xl sm:text-4xl font-semibold text-[#F4EFE6]">{profile.archetype}</h2>
            <p className="text-sm text-[#C5BEB2] max-w-xl">{profile.archetype_tagline}</p>
            {profile.last_analyzed_at && (
              <p className="text-[11px] text-[#8A8174]">
                Last analyzed: {new Date(profile.last_analyzed_at).toLocaleString()}
              </p>
            )}
            <div className="flex flex-wrap gap-1.5 pt-1">
              {profile.taste_tags.map((tag) => (
                <span
                  key={tag}
                  className="rounded-full border border-[#C8A253]/25 bg-[#1B1813] px-3 py-1 text-xs font-medium text-[#E5C989]"
                >
                  {tag}
                </span>
              ))}
            </div>
          </div>

          <div className="flex flex-wrap gap-2">
            <button
              onClick={onForceRefresh}
              disabled={refreshState === "syncing"}
              className="inline-flex items-center gap-1.5 rounded-xl border border-[#C8A253]/30 bg-[#1B1813] px-3.5 py-2 text-xs font-medium text-[#F4EFE6] hover:border-[#C8A253] disabled:opacity-50 transition"
            >
              <RefreshCw className={`h-3.5 w-3.5 text-[#C8A253] ${refreshState === "syncing" ? "animate-spin" : ""}`} /> Refresh DNA
            </button>
            <button
              onClick={onEditInterests}
              className="inline-flex items-center gap-1.5 rounded-xl border border-[#F4EFE6]/15 bg-[#1B1813] px-4 py-2 text-xs font-medium text-[#F4EFE6] hover:border-[#C8A253]/40 transition"
            >
              <Edit3 className="h-3.5 w-3.5 text-[#C8A253]" /> Edit Interests
            </button>
            {privacy && (
              <button
                onClick={toggleSaveActivity}
                className={`inline-flex items-center gap-1.5 rounded-xl border px-4 py-2 text-xs font-medium transition ${
                  privacy.save_listening_history
                    ? "border-[#6F8F72]/45 bg-[#6F8F72]/15 text-[#A5C7A8]"
                    : "border-[#C8A253]/40 bg-[#C8A253]/15 text-[#E5C989]"
                }`}
              >
                <Lock className="h-3.5 w-3.5" />
                {privacy.save_listening_history ? "Saving Listening Activity: ON" : "Listening Activity Paused"}
              </button>
            )}
          </div>
        </div>

        {/* Bollywood & Regional vs International */}
        <div className="max-w-md space-y-1.5">
          <div className="flex justify-between text-xs font-medium">
            <span className="text-[#E5C989]">Bollywood &amp; Regional: {profile.indian_affinity_pct}%</span>
            <span className="text-[#A89F91]">International: {profile.international_affinity_pct}%</span>
          </div>
          <div className="flex h-2 w-full overflow-hidden rounded-full bg-[#F4EFE6]/10">
            <div className="bg-[#C8A253]" style={{ width: `${profile.indian_affinity_pct}%` }} />
            <div className="bg-[#6F8F72]" style={{ width: `${profile.international_affinity_pct}%` }} />
          </div>
        </div>
      </div>

      {/* Taste Percentages Grid */}
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {[
          { title: "Favourite Genres", items: profile.dominant_genres, bar: "bg-[#C8A253]" },
          { title: "Preferred Languages", items: profile.favorite_languages, bar: "bg-[#B88B58]" },
          { title: "Regional Styles", items: profile.regional_preferences, bar: "bg-[#6F8F72]" },
          { title: "Dominant Moods", items: profile.dominant_moods, bar: "bg-[#9F4A54]" },
          { title: "Favourite Decades", items: profile.preferred_decades, bar: "bg-[#D4B475]" },
          { title: "Favourite Singers", items: profile.favorite_artists.slice(0, 6), bar: "bg-[#A89F91]" },
        ].map((card) => (
          <div key={card.title} className="rounded-2xl border border-[#F4EFE6]/10 bg-[#14120F] p-5 space-y-3">
            <h3 className="font-display text-xl font-semibold text-[#F4EFE6]">{card.title}</h3>
            <div className="space-y-2.5">
              {card.items.slice(0, 6).map((item) => (
                <div key={item.name} className="space-y-1">
                  <div className="flex justify-between text-xs">
                    <span className="truncate font-medium text-[#D6CFC3]">{item.name}</span>
                    <span className="font-semibold text-[#F4EFE6] tabular-nums">{item.percentage}%</span>
                  </div>
                  <div className="h-1.5 w-full overflow-hidden rounded-full bg-[#F4EFE6]/10">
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
        <div className="rounded-2xl border border-[#F4EFE6]/10 bg-[#14120F] p-5 space-y-3.5">
          <div className="flex items-center gap-2 border-b border-[#F4EFE6]/10 pb-2.5">
            <Globe2 className="h-4 w-4 text-[#C8A253]" />
            <h3 className="font-display text-xl font-semibold text-[#F4EFE6]">Personalised For Your DNA</h3>
          </div>
          <div className="space-y-2.5">
            {profile.recommended_tracks.slice(0, 6).map((t, idx) => (
              <div
                key={t.id}
                className="flex items-center justify-between gap-3 rounded-xl border border-[#F4EFE6]/10 bg-[#181512] p-3 hover:border-[#C8A253]/30 transition"
              >
                <div className="flex items-center gap-3 min-w-0">
                  <img
                    src={t.artwork_url || "https://placehold.co/80x80/171512/F4EFE6?text=A"}
                    alt={t.title}
                    className="h-11 w-11 rounded-lg object-cover flex-shrink-0"
                  />
                  <div className="min-w-0">
                    <div className="truncate text-sm font-semibold text-[#F4EFE6]">{t.title}</div>
                    <div className="truncate text-xs text-[#A89F91]">
                      {t.artist} • {t.language}
                    </div>
                    {t.recommendation_reason && (
                      <div className="truncate text-[11px] text-[#C8A253]">{t.recommendation_reason}</div>
                    )}
                  </div>
                </div>
                <button
                  onClick={() => openFullSong(t, profile.recommended_tracks, idx)}
                  className="flex h-9 w-9 flex-shrink-0 items-center justify-center rounded-full bg-[#F4EFE6] text-[#0A0908] hover:bg-[#C8A253] transition"
                >
                  <Play className="h-4 w-4 fill-current ml-0.5" />
                </button>
              </div>
            ))}
          </div>
        </div>

        {/* Similar Listeners & Saved */}
        <div className="space-y-5">
          <div className="rounded-2xl border border-[#F4EFE6]/10 bg-[#14120F] p-5 space-y-3.5">
            <div className="flex items-center gap-2 border-b border-[#F4EFE6]/10 pb-2.5">
              <Users className="h-4 w-4 text-[#C8A253]" />
              <h3 className="font-display text-xl font-semibold text-[#F4EFE6]">Similar Listeners &amp; Compatibility</h3>
            </div>
            <div className="space-y-2.5">
              {matches.slice(0, 4).map((m) => (
                <div
                  key={m.user.id}
                  className="flex items-center justify-between gap-3 rounded-xl border border-[#F4EFE6]/10 bg-[#181512] p-3"
                >
                  <div className="flex items-center gap-3 min-w-0">
                    <div
                      className="flex h-10 w-10 flex-shrink-0 items-center justify-center rounded-full border border-[#C8A253]/30 font-bold text-[#F4EFE6]"
                      style={{ backgroundColor: m.user.avatar_color }}
                    >
                      {m.user.display_name.slice(0, 1).toUpperCase()}
                    </div>
                    <div className="min-w-0">
                      <div className="truncate text-sm font-semibold text-[#F4EFE6]">{m.user.display_name}</div>
                      <div className="flex items-center gap-2 text-xs text-[#A89F91]">
                        <span className="inline-flex items-center gap-0.5 text-[#C8A253]">
                          <MapPin className="h-3 w-3" /> {m.user.city || m.user.home_region}
                        </span>
                        <span>• {m.shared_languages.slice(0, 2).join(", ")}</span>
                      </div>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="rounded-full border border-[#C8A253]/30 bg-[#C8A253]/12 px-2.5 py-1 text-xs font-bold text-[#E5C989] tabular-nums">
                      {Math.round(m.compatibility_score)}%
                    </span>
                    <button
                      onClick={() => toggleFollow(m)}
                      className="rounded-lg border border-[#F4EFE6]/15 bg-[#14120F] p-2 text-[#D6CFC3] hover:border-[#C8A253]/40"
                    >
                      {m.is_following ? <UserCheck className="h-4 w-4 text-[#8FA88E]" /> : <UserPlus className="h-4 w-4" />}
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {savedTracks.length > 0 && (
            <div className="rounded-2xl border border-[#F4EFE6]/10 bg-[#14120F] p-5 space-y-2.5">
              <h3 className="font-display text-lg font-semibold text-[#F4EFE6]">Saved Songs ({savedTracks.length})</h3>
              {savedTracks.slice(0, 4).map((t, idx) => (
                <div key={t.id} className="flex items-center justify-between gap-2 text-xs">
                  <span className="truncate text-[#F4EFE6]">
                    {t.title} — <span className="text-[#A89F91]">{t.artist}</span>
                  </span>
                  <button
                    onClick={() => openFullSong(t, savedTracks, idx)}
                    className="rounded-full border border-[#C8A253]/30 bg-[#1B1813] px-3 py-1 text-[#E5C989] hover:border-[#C8A253]"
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
