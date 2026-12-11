-- Migration 004: Feed Deduplication History, Cooldowns, Dislikes, and Licensed Synced Lyrics

alter table public.tracks
  add column if not exists lyrics_licensed boolean not null default false,
  add column if not exists synced_lyrics jsonb not null default '[]'::jsonb;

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

alter table public.user_feed_history enable row level security;
alter table public.disliked_tracks enable row level security;

drop policy if exists "Manage own feed history" on public.user_feed_history;
create policy "Manage own feed history" on public.user_feed_history for all using (auth.uid() = user_id);

drop policy if exists "Manage own dislikes" on public.disliked_tracks;
create policy "Manage own dislikes" on public.disliked_tracks for all using (auth.uid() = user_id);
