-- AFTERHOURS Social Music & Taste Intelligence Platform
-- Supabase PostgreSQL Schema & Row Level Security Policies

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

-- 2. Granular Privacy & Activity Controls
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
  external_source text not null, -- 'audius' | 'itunes' | 'jamendo'
  external_id text not null,
  title text not null,
  artist text not null,
  album text not null default '',
  genre text not null default 'Indie',
  mood text not null default 'Chill',
  language text not null default 'English',
  decade text not null default '2020s',
  release_year integer not null default 2024,
  duration_sec integer not null default 30,
  stream_url text not null,
  is_preview boolean not null default false,
  artwork_url text not null default '',
  license_note text not null default 'Authorized stream',
  attribution_url text not null default '',
  tags jsonb not null default '[]'::jsonb,
  lyrics_moments jsonb not null default '[]'::jsonb,
  trending_score double precision not null default 0,
  is_classic boolean not null default false,
  created_at timestamptz not null default now()
);

create index if not exists idx_tracks_genre on public.tracks(genre);
create index if not exists idx_tracks_mood on public.tracks(mood);
create index if not exists idx_tracks_decade on public.tracks(decade);
create index if not exists idx_tracks_classic on public.tracks(is_classic);

-- 4. Continuous Listening Interactions
create table if not exists public.listening_interactions (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.profiles(id) on delete cascade,
  track_id text not null references public.tracks(id) on delete cascade,
  event_type text not null, -- 'play_start' | 'play_complete' | 'skip' | 'like' | 'unlike' | 'save_playlist' | 'comment' | 'vibe_post' | 'share' | 'random_keep'
  listen_seconds integer not null default 0,
  completion_ratio double precision not null default 0,
  time_of_day text not null default 'evening', -- 'morning' | 'afternoon' | 'evening' | 'late_night'
  context_mode text not null default 'feed', -- 'feed' | 'trending' | 'classics' | 'mood' | 'random' | 'tastematch'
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

-- 6. Playlists (User, Mood, TasteMatch Blends)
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

-- 7. Song-Centric Comments (Resso signature feature)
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

create index if not exists idx_comments_track on public.track_comments(track_id, created_at desc);

-- 8. Visual Vibes (Resso signature motion/mood backdrop)
create table if not exists public.track_vibes (
  id uuid primary key default gen_random_uuid(),
  track_id text not null references public.tracks(id) on delete cascade,
  user_id uuid not null references public.profiles(id) on delete cascade,
  vibe_name text not null,
  visual_preset text not null, -- 'aurora' | 'vinyl_neon' | 'sunset_grain' | 'cyber_pulse' | 'midnight_rain'
  palette jsonb not null default '["#ff3b6b", "#8b5cf6"]'::jsonb,
  caption text not null default '',
  created_at timestamptz not null default now()
);

-- 9. Music Shares & Quote Cards
create table if not exists public.music_shares (
  id uuid primary key default gen_random_uuid(),
  sender_id uuid not null references public.profiles(id) on delete cascade,
  recipient_id uuid references public.profiles(id) on delete set null,
  track_id text references public.tracks(id) on delete cascade,
  playlist_id uuid references public.playlists(id) on delete cascade,
  share_type text not null default 'track', -- 'track' | 'quote_card' | 'playlist'
  quote_text text,
  card_theme text not null default 'neon-noir',
  share_slug text unique not null,
  message text not null default '',
  created_at timestamptz not null default now()
);

-- 10. Taste Evolution Snapshots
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

-- 11. Social Follows
create table if not exists public.user_follows (
  follower_id uuid not null references public.profiles(id) on delete cascade,
  following_id uuid not null references public.profiles(id) on delete cascade,
  created_at timestamptz not null default now(),
  primary key (follower_id, following_id)
);

-- Row Level Security (RLS)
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

-- Public read policies for catalog & public social content
create policy "Public read tracks" on public.tracks for select using (true);
create policy "Public read playlists" on public.playlists for select using (is_public = true or auth.uid() = owner_id);
create policy "Public read playlist tracks" on public.playlist_tracks for select using (true);
create policy "Public read comments" on public.track_comments for select using (true);
create policy "Public read vibes" on public.track_vibes for select using (true);
create policy "Public read shares" on public.music_shares for select using (true);

-- User-owned read/write policies
create policy "Read matchable profiles" on public.profiles for select using (true);
create policy "Update own profile" on public.profiles for update using (auth.uid() = id);
create policy "Manage own privacy" on public.user_privacy_settings for all using (auth.uid() = user_id);
create policy "Manage own interactions" on public.listening_interactions for all using (auth.uid() = user_id);
create policy "Manage own likes" on public.liked_tracks for all using (auth.uid() = user_id);
create policy "Manage own playlists" on public.playlists for all using (auth.uid() = owner_id);
create policy "Manage own snapshots" on public.taste_snapshots for all using (auth.uid() = user_id);
create policy "Manage own follows" on public.user_follows for all using (auth.uid() = follower_id);
