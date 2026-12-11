import React, { useState } from "react";
import { Disc3, Sparkles, X, Check } from "lucide-react";
import { api, setToken } from "../api/client";
import type { PrivacySettings, UserProfile } from "../types/music";

const GENRE_OPTIONS = [
  "Bollywood", "Punjabi", "Indian Indie", "Indian Hip-Hop", "Sufi", "Tamil Regional", "Telugu Regional", "Malayalam Regional", "Kannada Regional", "Bengali Regional", "Assamese Regional", "Marathi Regional", "Electronic", "Pop", "Rock"
];
const MOOD_OPTIONS = ["Romantic", "Chill", "Euphoric", "Nostalgic", "Fiery", "Focus", "Melancholy"];
const DECADE_OPTIONS = ["1960s", "1970s", "1980s", "1990s", "2000s", "2010s", "2020s"];
const LANGUAGE_OPTIONS = ["Hindi", "Punjabi", "Tamil", "Telugu", "Malayalam", "Kannada", "Bengali", "Assamese", "Marathi", "English"];
const REGION_OPTIONS = ["Pan-India", "North India", "South India", "East India", "Northeast India", "West India", "International"];

export const AuthModal: React.FC<{
  onAuthenticated: (user: UserProfile, privacy: PrivacySettings) => void;
  onClose?: () => void;
}> = ({ onAuthenticated, onClose }) => {
  const [mode, setMode] = useState<"login" | "signup">("login");
  const [email, setEmail] = useState("");
  const [username, setUsername] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const res =
        mode === "signup"
          ? await api.signup({ email, username, display_name: displayName || username, password })
          : await api.login({ email_or_username: email, password });
      setToken(res.access_token);
      onAuthenticated(res.user, res.privacy);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed");
    } finally {
      setLoading(false);
    }
  };

  const handleDemo = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.demoLogin();
      setToken(res.access_token);
      onAuthenticated(res.user, res.privacy);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Demo login failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/85 backdrop-blur-md p-4">
      <div className="relative w-full max-w-md rounded-2xl border border-[#C8A253]/25 bg-[#12100E] p-6 shadow-2xl">
        {onClose && (
          <button
            onClick={onClose}
            className="absolute right-4 top-4 rounded-full p-2 text-[#A89F91] hover:bg-[#F4EFE6]/10 hover:text-[#F4EFE6]"
            aria-label="Close"
          >
            <X className="h-5 w-5" />
          </button>
        )}

        <div className="flex items-center gap-3 mb-5">
          <div className="flex h-11 w-11 items-center justify-center rounded-full border border-[#C8A253]/45 bg-[#191611]">
            <Disc3 className="h-6 w-6 text-[#C8A253]" />
          </div>
          <div>
            <h2 className="font-display text-2xl font-semibold text-[#F4EFE6]">Welcome to AFTERHOURS</h2>
            <p className="text-xs text-[#A89F91]">Curated listening &amp; live Taste Intelligence</p>
          </div>
        </div>

        <button
          type="button"
          onClick={handleDemo}
          disabled={loading}
          className="mb-5 flex w-full items-center justify-center gap-2 rounded-xl bg-[#C8A253] px-4 py-3 text-sm font-bold text-[#0A0908] hover:bg-[#D8B568] transition disabled:opacity-60"
        >
          <Sparkles className="h-4 w-4" />
          Instant Demo Sign-In (Aarav Sharma)
        </button>

        <div className="mb-4 flex rounded-xl border border-[#F4EFE6]/10 bg-[#181512] p-1 text-xs font-medium">
          <button
            type="button"
            onClick={() => setMode("login")}
            className={`flex-1 rounded-lg py-2 transition ${mode === "login" ? "bg-[#C8A253]/20 text-[#E5C989]" : "text-[#A89F91] hover:text-[#F4EFE6]"}`}
          >
            Sign In
          </button>
          <button
            type="button"
            onClick={() => setMode("signup")}
            className={`flex-1 rounded-lg py-2 transition ${mode === "signup" ? "bg-[#C8A253]/20 text-[#E5C989]" : "text-[#A89F91] hover:text-[#F4EFE6]"}`}
          >
            Create Account
          </button>
        </div>

        {error && (
          <div className="mb-3 rounded-xl border border-[#9F4A54]/50 bg-[#9F4A54]/15 px-3 py-2 text-xs text-[#E5A0A7]">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-3">
          <div>
            <label className="mb-1 block text-xs text-slate-400">
              {mode === "signup" ? "Email" : "Email or Username"}
            </label>
            <input
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder={mode === "signup" ? "you@example.com" : "maya_lin or email"}
              className="w-full rounded-xl border border-[#F4EFE6]/10 bg-[#181512] px-3.5 py-2.5 text-sm text-[#F4EFE6] outline-none focus:border-[#C8A253]"
            />
          </div>
          {mode === "signup" && (
            <div className="grid grid-cols-2 gap-2.5">
              <div>
                <label className="mb-1 block text-xs text-slate-400">Username</label>
                <input
                  required
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  placeholder="sonic_owl"
                  className="w-full rounded-xl border border-[#F4EFE6]/10 bg-[#181512] px-3.5 py-2.5 text-sm text-[#F4EFE6] outline-none focus:border-[#C8A253]"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs text-slate-400">Display Name</label>
                <input
                  required
                  value={displayName}
                  onChange={(e) => setDisplayName(e.target.value)}
                  placeholder="Alex Rivera"
                  className="w-full rounded-xl border border-[#F4EFE6]/10 bg-[#181512] px-3.5 py-2.5 text-sm text-[#F4EFE6] outline-none focus:border-[#C8A253]"
                />
              </div>
            </div>
          )}
          <div>
            <label className="mb-1 block text-xs text-slate-400">Password</label>
            <input
              required
              type="password"
              minLength={6}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="At least 6 characters"
              className="w-full rounded-xl border border-[#F4EFE6]/10 bg-[#181512] px-3.5 py-2.5 text-sm text-[#F4EFE6] outline-none focus:border-[#C8A253]"
            />
          </div>
          <button
            type="submit"
            disabled={loading}
            className="w-full rounded-xl bg-[#F4EFE6] text-[#0A0908] font-semibold py-2.5 text-sm hover:bg-[#C8A253] transition disabled:opacity-60"
          >
            {loading ? "Connecting..." : mode === "signup" ? "Create Account & Build Taste Profile" : "Sign In"}
          </button>
        </form>
      </div>
    </div>
  );
};

export const OnboardingPreferencesModal: React.FC<{
  user: UserProfile;
  onSaved: (updated: UserProfile) => void;
  onClose?: () => void;
}> = ({ user, onSaved, onClose }) => {
  const [genres, setGenres] = useState<string[]>(user.favorite_genres.length ? user.favorite_genres : ["Bollywood", "Indian Indie"]);
  const [moods, setMoods] = useState<string[]>(user.preferred_moods.length ? user.preferred_moods : ["Romantic", "Chill"]);
  const [decades, setDecades] = useState<string[]>(user.preferred_decades.length ? user.preferred_decades : ["2020s", "1990s", "2000s"]);
  const [languages, setLanguages] = useState<string[]>(user.favorite_languages.length ? user.favorite_languages : ["Hindi", "Punjabi"]);
  const [regions, setRegions] = useState<string[]>(user.preferred_regions?.length ? user.preferred_regions : ["Pan-India"]);
  const [city, setCity] = useState(user.city || "Mumbai, IN");
  const [artistsText, setArtistsText] = useState(user.favorite_artists.join(", "));
  const [songsText, setSongsText] = useState(user.favorite_songs.join(", "));
  const [bio, setBio] = useState(user.bio || "");
  const [saving, setSaving] = useState(false);

  const toggleItem = (list: string[], setList: (v: string[]) => void, item: string) => {
    setList(list.includes(item) ? list.filter((x) => x !== item) : [...list, item]);
  };

  const handleSave = async () => {
    setSaving(true);
    try {
      const res = await api.updatePreferences({
        bio,
        city,
        home_region: regions[0] || "Pan-India",
        preferred_regions: regions,
        favorite_genres: genres,
        preferred_moods: moods,
        preferred_decades: decades,
        favorite_languages: languages,
        favorite_artists: artistsText
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
        favorite_songs: songsText
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
        onboarding_completed: true,
      });
      onSaved(res.user);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/85 backdrop-blur-md p-4 overflow-y-auto">
      <div className="relative my-8 w-full max-w-2xl rounded-2xl border border-[#C8A253]/25 bg-[#12100E] p-6 shadow-2xl">
        {onClose && (
          <button
            onClick={onClose}
            className="absolute right-4 top-4 rounded-full p-2 text-[#A89F91] hover:bg-[#F4EFE6]/10 hover:text-[#F4EFE6]"
            aria-label="Close"
          >
            <X className="h-5 w-5" />
          </button>
        )}
        <div className="mb-5">
          <span className="inline-flex items-center gap-1.5 rounded-full border border-[#C8A253]/30 bg-[#C8A253]/12 px-3 py-1 text-xs font-medium text-[#E5C989]">
            <Sparkles className="h-3.5 w-3.5 text-[#C8A253]" /> Music Taste Calibration
          </span>
          <h2 className="mt-2 font-display text-3xl font-semibold text-[#F4EFE6]">Shape Your Musical DNA</h2>
          <p className="text-sm text-[#A89F91]">
            Stored in your database profile and continuously refined as you listen, like, skip, and vibe.
          </p>
        </div>

        <div className="space-y-5 max-h-[65vh] overflow-y-auto pr-1">
          <div>
            <label className="mb-2 block text-xs font-semibold uppercase tracking-wider text-slate-400">Favorite Genres</label>
            <div className="flex flex-wrap gap-2">
              {GENRE_OPTIONS.map((g) => (
                <button
                  type="button"
                  key={g}
                  onClick={() => toggleItem(genres, setGenres, g)}
                  className={`rounded-full px-3 py-1.5 text-xs font-medium border transition ${
                    genres.includes(g)
                      ? "border-[#C8A253] bg-[#C8A253]/20 text-[#F4EFE6]"
                      : "border-[#F4EFE6]/10 bg-[#181512] text-[#A89F91] hover:border-[#C8A253]/35"
                  }`}
                >
                  {g}
                </button>
              ))}
            </div>
          </div>

          <div>
            <label className="mb-2 block text-xs font-semibold uppercase tracking-wider text-slate-400">Preferred Moods</label>
            <div className="flex flex-wrap gap-2">
              {MOOD_OPTIONS.map((m) => (
                <button
                  type="button"
                  key={m}
                  onClick={() => toggleItem(moods, setMoods, m)}
                  className={`rounded-full px-3 py-1.5 text-xs font-medium border transition ${
                    moods.includes(m)
                      ? "border-[#C8A253] bg-[#C8A253]/20 text-[#F4EFE6]"
                      : "border-[#F4EFE6]/10 bg-[#181512] text-[#A89F91] hover:border-[#C8A253]/35"
                  }`}
                >
                  {m}
                </button>
              ))}
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-2 block text-xs font-semibold uppercase tracking-wider text-slate-400">Preferred Decades</label>
              <div className="flex flex-wrap gap-1.5">
                {DECADE_OPTIONS.map((d) => (
                  <button
                    type="button"
                    key={d}
                    onClick={() => toggleItem(decades, setDecades, d)}
                    className={`rounded-lg px-2.5 py-1 text-xs font-medium border transition ${
                      decades.includes(d)
                        ? "border-[#C8A253] bg-[#C8A253]/20 text-[#F4EFE6]"
                        : "border-[#F4EFE6]/10 bg-[#181512] text-[#A89F91] hover:border-[#C8A253]/35"
                    }`}
                  >
                    {d}
                  </button>
                ))}
              </div>
            </div>
            <div>
              <label className="mb-2 block text-xs font-semibold uppercase tracking-wider text-slate-400">Languages</label>
              <div className="flex flex-wrap gap-1.5">
                {LANGUAGE_OPTIONS.map((l) => (
                  <button
                    type="button"
                    key={l}
                    onClick={() => toggleItem(languages, setLanguages, l)}
                    className={`rounded-lg px-2.5 py-1 text-xs font-medium border transition ${
                      languages.includes(l)
                        ? "border-[#C8A253] bg-[#C8A253]/20 text-[#F4EFE6]"
                        : "border-[#F4EFE6]/10 bg-[#181512] text-[#A89F91] hover:border-[#C8A253]/35"
                    }`}
                  >
                    {l}
                  </button>
                ))}
              </div>
            </div>
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-2 block text-xs font-semibold uppercase tracking-wider text-slate-400">Regional Tastes</label>
              <div className="flex flex-wrap gap-1.5">
                {REGION_OPTIONS.map((r) => (
                  <button
                    type="button"
                    key={r}
                    onClick={() => toggleItem(regions, setRegions, r)}
                    className={`rounded-lg px-2.5 py-1 text-xs font-medium border transition ${
                      regions.includes(r)
                        ? "border-[#C8A253] bg-[#C8A253]/20 text-[#F4EFE6]"
                        : "border-[#F4EFE6]/10 bg-[#181512] text-[#A89F91] hover:border-[#C8A253]/35"
                    }`}
                  >
                    {r}
                  </button>
                ))}
              </div>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold uppercase tracking-wider text-slate-400">City / State</label>
              <input
                value={city}
                onChange={(e) => setCity(e.target.value)}
                placeholder="Mumbai, Guwahati, Chennai, Delhi..."
                className="w-full rounded-xl border border-[#F4EFE6]/10 bg-[#181512] px-3 py-2 text-sm text-[#F4EFE6] outline-none focus:border-[#C8A253]"
              />
            </div>
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold uppercase tracking-wider text-slate-400">
                Favorite Artists (comma separated)
              </label>
              <input
                value={artistsText}
                onChange={(e) => setArtistsText(e.target.value)}
                placeholder="Daft Punk, Boston, A.R. Rahman"
                className="w-full rounded-xl border border-[#F4EFE6]/10 bg-[#181512] px-3 py-2 text-sm text-[#F4EFE6] outline-none focus:border-[#C8A253]"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold uppercase tracking-wider text-slate-400">
                Favorite Songs (comma separated)
              </label>
              <input
                value={songsText}
                onChange={(e) => setSongsText(e.target.value)}
                placeholder="Plastic Love, Nightcall"
                className="w-full rounded-xl border border-[#F4EFE6]/10 bg-[#181512] px-3 py-2 text-sm text-[#F4EFE6] outline-none focus:border-[#C8A253]"
              />
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold uppercase tracking-wider text-slate-400">Musical Bio</label>
            <input
              value={bio}
              onChange={(e) => setBio(e.target.value)}
              placeholder="What kind of soundscapes define your mood?"
              className="w-full rounded-xl border border-[#F4EFE6]/10 bg-[#181512] px-3 py-2 text-sm text-[#F4EFE6] outline-none focus:border-[#C8A253]"
            />
          </div>
        </div>

        <div className="mt-6 flex justify-end gap-3">
          {onClose && (
            <button
              type="button"
              onClick={onClose}
              className="rounded-xl border border-white/15 px-4 py-2 text-sm text-slate-300 hover:bg-white/5"
            >
              Cancel
            </button>
          )}
          <button
            type="button"
            onClick={handleSave}
            disabled={saving}
            className="inline-flex items-center gap-2 rounded-xl bg-[#C8A253] px-5 py-2.5 text-sm font-bold text-[#0A0908] hover:bg-[#D8B568] transition disabled:opacity-60"
          >
            <Check className="h-4 w-4" />
            {saving ? "Saving..." : "Save Music Interests"}
          </button>
        </div>
      </div>
    </div>
  );
};
