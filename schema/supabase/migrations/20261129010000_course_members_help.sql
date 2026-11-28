-- "Been there": students who finished a course can offer to help the next class.
-- Opt-in only (default false). The note is shown to later students, so it's short
-- and checked by the API for contact details.
alter table public.course_members
  add column open_to_help boolean not null default false,
  add column help_note text check (char_length(help_note) between 1 and 200);

-- Finding helpers: alumni of other offerings of the same course who opted in.
create index course_members_helpers_idx on public.course_members (course_id)
  where open_to_help and status = 'alumni';
