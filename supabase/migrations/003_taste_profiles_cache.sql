-- Migration 003: Persisted Music DNA Profile Cache & Signal Fingerprint for Automatic Taste Refresh

create table if not exists public.user_taste_profiles (
  user_id uuid primary key references public.profiles(id) on delete cascade,
  signal_fingerprint text not null,
  profile_payload jsonb not null default '{}'::jsonb,
  last_analyzed_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

alter table public.user_taste_profiles enable row level security;

create policy "Manage own taste profile cache"
  on public.user_taste_profiles for all
  using (auth.uid() = user_id);
