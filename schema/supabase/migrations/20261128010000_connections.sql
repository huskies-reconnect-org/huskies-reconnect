-- Consent-based connections between classmates. A student sends a request (optionally
-- with their intro); contact details are shared only after the other student accepts.
-- One row per pair, whatever the direction; course_id is where they met.
create table public.connections (
  id            uuid primary key default gen_random_uuid(),
  requester_id  uuid not null references public.users (id) on delete cascade,
  addressee_id  uuid not null references public.users (id) on delete cascade,
  course_id     uuid not null references public.courses (id) on delete cascade,
  message       text check (char_length(message) between 1 and 1000),
  status        text not null default 'pending' check (status in ('pending', 'accepted', 'declined')),
  created_at    timestamptz not null default now(),
  responded_at  timestamptz,
  check (requester_id <> addressee_id)
);

create unique index connections_one_per_pair
  on public.connections (least(requester_id, addressee_id), greatest(requester_id, addressee_id));
create index connections_addressee on public.connections (addressee_id, status);

alter table public.connections enable row level security;

-- The API connects as postgres; this only matters for direct client access.
create policy "connections: read own" on public.connections
  for select to authenticated using (auth.uid() in (requester_id, addressee_id));
