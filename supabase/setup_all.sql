-- AFTERHOURS Complete Idempotent Supabase Setup Script
-- Run this single script in Supabase Dashboard -> SQL Editor -> New Query

create extension if not exists "pgcrypto";

-- 1. User Profiles & Seeded Music Interests
create table if not exists public.profiles (
  id uuid primary key default gen_random_uuid(),
  email text unique,
  username text unique not null,
  display_name text not null,
  password_hash text,
  bio text not null default '',
  avatar_color text not null default '#ff3b6b',
  home_region text not null default 'Pan-India',
  city text not null default '',
  preferred_regions jsonb not null default '[]'::jsonb,
  favorite_artists jsonb not null default '[]'::jsonb,
  favorite_genres jsonb not null default '[]'::jsonb,
  favorite_languages jsonb not null default '[]'::jsonb,
  preferred_decades jsonb not null default '[]'::jsonb,
  preferred_moods jsonb not null default '[]'::jsonb,
  favorite_songs jsonb not null default '[]'::jsonb,
  onboarding_completed boolean not null default false,
  is_demo boolean not null default false,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

alter table public.profiles add column if not exists home_region text not null default 'Pan-India';
alter table public.profiles add column if not exists city text not null default '';
alter table public.profiles add column if not exists preferred_regions jsonb not null default '[]'::jsonb;

-- 2. Privacy & Activity Controls
create table if not exists public.user_privacy_settings (
  user_id uuid primary key references public.profiles(id) on delete cascade,
  save_listening_history boolean not null default true,
  private_session boolean not null default false,
  allow_tastematch boolean not null default true,
  show_public_activity boolean not null default true,
  show_public_social boolean not null default true,
  updated_at timestamptz not null default now()
);

-- 3. Authorized Music Catalog Cache
create table if not exists public.tracks (
  id text primary key,
  external_source text not null,
  external_id text not null,
  title text not null,
  artist text not null,
  album text not null default '',
  genre text not null default 'Indie',
  mood text not null default 'Chill',
  language text not null default 'Hindi',
  region text not null default 'Pan-India',
  state text not null default '',
  is_indian boolean not null default true,
  chart_rank integer,
  chart_source text not null default '',
  category_tags jsonb not null default '[]'::jsonb,
  decade text not null default '2020s',
  release_year integer not null default 2024,
  duration_sec integer not null default 30,
  highlight_start_sec integer not null default 0,
  stream_url text not null,
  full_song_url text,
  youtube_video_id text,
  is_preview boolean not null default false,
  artwork_url text not null default '',
  license_note text not null default 'Authorized stream',
  attribution_url text not null default '',
  tags jsonb not null default '[]'::jsonb,
  lyrics_moments jsonb not null default '[]'::jsonb,
  lyrics_licensed boolean not null default false,
  synced_lyrics jsonb not null default '[]'::jsonb,
  trending_score double precision not null default 0,
  is_classic boolean not null default false,
  created_at timestamptz not null default now()
);

alter table public.tracks add column if not exists region text not null default 'Pan-India';
alter table public.tracks add column if not exists state text not null default '';
alter table public.tracks add column if not exists is_indian boolean not null default true;
alter table public.tracks add column if not exists chart_rank integer;
alter table public.tracks add column if not exists chart_source text not null default '';
alter table public.tracks add column if not exists category_tags jsonb not null default '[]'::jsonb;
alter table public.tracks add column if not exists highlight_start_sec integer not null default 0;
alter table public.tracks add column if not exists full_song_url text;
alter table public.tracks add column if not exists youtube_video_id text;
alter table public.tracks add column if not exists lyrics_licensed boolean not null default false;
alter table public.tracks add column if not exists synced_lyrics jsonb not null default '[]'::jsonb;

create index if not exists idx_tracks_genre on public.tracks(genre);
create index if not exists idx_tracks_mood on public.tracks(mood);
create index if not exists idx_tracks_decade on public.tracks(decade);
create index if not exists idx_tracks_classic on public.tracks(is_classic);
create index if not exists idx_tracks_region on public.tracks(region);
create index if not exists idx_tracks_state on public.tracks(state);
create index if not exists idx_tracks_indian on public.tracks(is_indian);
create index if not exists idx_tracks_language on public.tracks(language);

-- 4. Continuous Listening Interactions
create table if not exists public.listening_interactions (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.profiles(id) on delete cascade,
  track_id text not null references public.tracks(id) on delete cascade,
  event_type text not null,
  listen_seconds integer not null default 0,
  completion_ratio double precision not null default 0,
  time_of_day text not null default 'evening',
  context_mode text not null default 'feed',
  created_at timestamptz not null default now()
);

create index if not exists idx_interactions_user_created on public.listening_interactions(user_id, created_at desc);

-- 5. Liked Tracks
create table if not exists public.liked_tracks (
  user_id uuid not null references public.profiles(id) on delete cascade,
  track_id text not null references public.tracks(id) on delete cascade,
  created_at timestamptz not null default now(),
  primary key (user_id, track_id)
);

-- 6. Playlists (Saved Songs & Blends)
create table if not exists public.playlists (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid references public.profiles(id) on delete cascade,
  title text not null,
  description text not null default '',
  mood text not null default 'Chill',
  is_public boolean not null default true,
  is_mood_curated boolean not null default false,
  cover_gradient text not null default 'from-rose-500 via-fuchsia-600 to-indigo-700',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.playlist_tracks (
  playlist_id uuid not null references public.playlists(id) on delete cascade,
  track_id text not null references public.tracks(id) on delete cascade,
  position integer not null default 0,
  added_by uuid references public.profiles(id) on delete set null,
  added_at timestamptz not null default now(),
  primary key (playlist_id, track_id)
);

-- 7. Comments, Vibes, Shares (Optional compatibility tables)
create table if not exists public.track_comments (
  id uuid primary key default gen_random_uuid(),
  track_id text not null references public.tracks(id) on delete cascade,
  user_id uuid not null references public.profiles(id) on delete cascade,
  content text not null,
  timestamp_sec integer,
  quote_line text,
  likes_count integer not null default 0,
  created_at timestamptz not null default now()
);

create table if not exists public.track_vibes (
  id uuid primary key default gen_random_uuid(),
  track_id text not null references public.tracks(id) on delete cascade,
  user_id uuid not null references public.profiles(id) on delete cascade,
  vibe_name text not null,
  visual_preset text not null,
  palette jsonb not null default '["#ff3b6b", "#8b5cf6"]'::jsonb,
  caption text not null default '',
  created_at timestamptz not null default now()
);

create table if not exists public.music_shares (
  id uuid primary key default gen_random_uuid(),
  sender_id uuid not null references public.profiles(id) on delete cascade,
  recipient_id uuid references public.profiles(id) on delete set null,
  track_id text references public.tracks(id) on delete cascade,
  playlist_id uuid references public.playlists(id) on delete cascade,
  share_type text not null default 'track',
  quote_text text,
  card_theme text not null default 'neon-noir',
  share_slug text unique not null,
  message text not null default '',
  created_at timestamptz not null default now()
);

-- 8. Taste Evolution Snapshots
create table if not exists public.taste_snapshots (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.profiles(id) on delete cascade,
  period_label text not null,
  recorded_at timestamptz not null default now(),
  dominant_genres jsonb not null default '{}'::jsonb,
  dominant_moods jsonb not null default '{}'::jsonb,
  preferred_decades jsonb not null default '{}'::jsonb,
  preferred_languages jsonb not null default '{}'::jsonb,
  archetype text not null default 'Sonic Explorer',
  diversity_score double precision not null default 0.5
);

create index if not exists idx_snapshots_user on public.taste_snapshots(user_id, recorded_at asc);

-- 9. Social Follows
create table if not exists public.user_follows (
  follower_id uuid not null references public.profiles(id) on delete cascade,
  following_id uuid not null references public.profiles(id) on delete cascade,
  created_at timestamptz not null default now(),
  primary key (follower_id, following_id)
);

-- 10. Persisted Music DNA Profile Cache (for Automatic Taste Refresh)
create table if not exists public.user_taste_profiles (
  user_id uuid primary key references public.profiles(id) on delete cascade,
  signal_fingerprint text not null,
  profile_payload jsonb not null default '{}'::jsonb,
  last_analyzed_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- 11. Feed Deduplication History & Dislikes
create table if not exists public.user_feed_history (
  user_id uuid not null references public.profiles(id) on delete cascade,
  track_id text not null references public.tracks(id) on delete cascade,
  shown_at timestamptz not null default now(),
  played_at timestamptz,
  cooldown_until timestamptz not null,
  session_id text not null default '',
  primary key (user_id, track_id)
);

create index if not exists idx_feed_history_cooldown on public.user_feed_history(user_id, cooldown_until desc);

create table if not exists public.disliked_tracks (
  user_id uuid not null references public.profiles(id) on delete cascade,
  track_id text not null references public.tracks(id) on delete cascade,
  created_at timestamptz not null default now(),
  primary key (user_id, track_id)
);

-- Row Level Security
alter table public.profiles enable row level security;
alter table public.user_privacy_settings enable row level security;
alter table public.tracks enable row level security;
alter table public.listening_interactions enable row level security;
alter table public.liked_tracks enable row level security;
alter table public.playlists enable row level security;
alter table public.playlist_tracks enable row level security;
alter table public.track_comments enable row level security;
alter table public.track_vibes enable row level security;
alter table public.music_shares enable row level security;
alter table public.taste_snapshots enable row level security;
alter table public.user_follows enable row level security;
alter table public.user_taste_profiles enable row level security;
alter table public.user_feed_history enable row level security;
alter table public.disliked_tracks enable row level security;

drop policy if exists "Public read tracks" on public.tracks;
create policy "Public read tracks" on public.tracks for select using (true);

drop policy if exists "Public read playlists" on public.playlists;
create policy "Public read playlists" on public.playlists for select using (is_public = true or auth.uid() = owner_id);

drop policy if exists "Public read playlist tracks" on public.playlist_tracks;
create policy "Public read playlist tracks" on public.playlist_tracks for select using (true);

drop policy if exists "Read matchable profiles" on public.profiles;
create policy "Read matchable profiles" on public.profiles for select using (true);

drop policy if exists "Update own profile" on public.profiles;
create policy "Update own profile" on public.profiles for update using (auth.uid() = id);

drop policy if exists "Manage own privacy" on public.user_privacy_settings;
create policy "Manage own privacy" on public.user_privacy_settings for all using (auth.uid() = user_id);

drop policy if exists "Manage own interactions" on public.listening_interactions;
create policy "Manage own interactions" on public.listening_interactions for all using (auth.uid() = user_id);

drop policy if exists "Manage own likes" on public.liked_tracks;
create policy "Manage own likes" on public.liked_tracks for all using (auth.uid() = user_id);

drop policy if exists "Manage own playlists" on public.playlists;
create policy "Manage own playlists" on public.playlists for all using (auth.uid() = owner_id);

drop policy if exists "Manage own snapshots" on public.taste_snapshots;
create policy "Manage own snapshots" on public.taste_snapshots for all using (auth.uid() = user_id);

drop policy if exists "Manage own follows" on public.user_follows;
create policy "Manage own follows" on public.user_follows for all using (auth.uid() = follower_id);

drop policy if exists "Manage own taste profile cache" on public.user_taste_profiles;
create policy "Manage own taste profile cache" on public.user_taste_profiles for all using (auth.uid() = user_id);

drop policy if exists "Manage own feed history" on public.user_feed_history;
create policy "Manage own feed history" on public.user_feed_history for all using (auth.uid() = user_id);

drop policy if exists "Manage own dislikes" on public.disliked_tracks;
create policy "Manage own dislikes" on public.disliked_tracks for all using (auth.uid() = user_id);

-- Refresh PostgREST schema cache
notify pgrst, 'reload schema';
