-- Migration 002: India-First Music Market, 28 States, Highlight Offsets & Full-Song Playback

alter table public.profiles
  add column if not exists home_region text not null default 'Pan-India',
  add column if not exists city text not null default '',
  add column if not exists preferred_regions jsonb not null default '[]'::jsonb;

alter table public.tracks
  add column if not exists region text not null default 'Pan-India',
  add column if not exists state text not null default '',
  add column if not exists is_indian boolean not null default true,
  add column if not exists chart_rank integer,
  add column if not exists chart_source text not null default '',
  add column if not exists category_tags jsonb not null default '[]'::jsonb,
  add column if not exists highlight_start_sec integer not null default 0,
  add column if not exists full_song_url text,
  add column if not exists youtube_video_id text;

create index if not exists idx_tracks_region on public.tracks(region);
create index if not exists idx_tracks_state on public.tracks(state);
create index if not exists idx_tracks_indian on public.tracks(is_indian);
create index if not exists idx_tracks_language on public.tracks(language);
