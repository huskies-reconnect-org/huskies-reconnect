"""A starting pack for the presenter, built only from demo students, so the Pack page
has something to show before the live "Send to Maya" moment.

Every person involved is an is_demo student (labeled "Demo profile" in the app), and
the admin Impact page excludes demo students entirely, so none of this counts as traction.

Baseline:
  * CS5200 (presenter already alumni): Jordan and Priya, connected back in September,
    so the pack opens on "CS5200 has ended. Catch up with Jordan?" (catch-ups sort first)
  * CS5100: Daniel and Ethan connected; Daniel is also in CS6120 with the presenter,
    which gives "You and Daniel are both in CS6120 now."
  * CS5100: Aisha, Sofia and Lucas have sent requests with notes, so Accept can be shown live.
  * Maya is left alone: she is the live "Send to Maya" step.
Reset also clears the presenter's own "Been there" offers, and removes questions asked
to demo helpers (they're demo students, so clear() already covers them).
"""
from dataclasses import dataclass
from datetime import datetime, timezone

import psycopg

from app.demo_seed import STUDENTS

TERM = "2026FA"
LIVE_DEMO_SLUG = "maya.patel"  # never pre-connected


def _by_slug(slug: str) -> str:
    return next(s.id for s in STUDENTS if s.slug == slug)


def _at(month: int, day: int, hour: int = 15) -> datetime:
    return datetime(2026, month, day, hour, tzinfo=timezone.utc)


@dataclass(frozen=True)
class Seeded:
    slug: str
    course: str
    from_presenter: bool
    accepted: bool
    message: str | None
    sent: datetime
    answered: datetime | None


# {first} is the presenter's first name.
BASELINE: tuple[Seeded, ...] = (
    Seeded("jordan.kim", "CS5200", False, True,
           "Hi {first}! Jordan from CS5200. Want to review the SQL query unit together before the midterm?",
           _at(9, 24), _at(9, 25)),
    Seeded("priya.raman", "CS5200", True, True,
           "Hi Priya, want to be mock-interview partners for database questions?",
           _at(9, 18), _at(9, 18, 19)),
    Seeded("daniel.okafor", "CS5100", True, True,
           "Hey Daniel! Saw you're into RL. Want to compare notes on the search algorithms homework?",
           _at(10, 14), _at(10, 14, 18)),
    Seeded("ethan.liu", "CS5100", False, True,
           "Hi {first}, I'm putting together a hackathon team for an AI project. Interested?",
           _at(11, 3), _at(11, 4)),
    Seeded("sofia.ramirez", "CS5100", False, False,
           "Hi {first}, Sofia here from CS5100. I'm looking for one or two people to build a small "
           "health-AI project with over winter break. Would you be up for it?",
           _at(11, 26, 17), None),
    Seeded("lucas.moreau", "CS5100", False, False,
           "Hey {first}! I'm putting a team together for the January game jam. Your AI background would "
           "be a great fit. Want to join us?",
           _at(11, 25, 20), None),
    Seeded("aisha.hassan", "CS5100", False, False,
           "Hi {first}! I'm Aisha from CS5100. I saw you're into LLMs too. "
           "Want to start a reading group on LLM safety before the final?",
           _at(11, 27, 21), None),
)

# Extra demo memberships the baseline relies on (slug, course, status).
MEMBERSHIPS: tuple[tuple[str, str, str], ...] = (
    ("jordan.kim", "CS5200", "alumni"),
    ("priya.raman", "CS5200", "alumni"),
    ("daniel.okafor", "CS6120", "active"),
)

_PAIRS = """
    from public.connections c
    join public.users d on d.is_demo
                       and d.id = case when c.requester_id = %(me)s then c.addressee_id else c.requester_id end
   where %(me)s in (c.requester_id, c.addressee_id)
"""


async def presenter(conn: psycopg.AsyncConnection, email: str) -> tuple[str, str]:
    row = await (await conn.execute(
        "select id::text, coalesce(full_name, '') from public.users where lower(email) = lower(%s) and not is_demo",
        (email,))).fetchone()
    if row is None:
        raise RuntimeError(f"No (non-demo) account for {email}: sign in once on the live site")
    return row[0], (row[1].split() or ["there"])[0]


async def current(conn: psycopg.AsyncConnection, me: str) -> list[tuple[str, str]]:
    """(demo student name, status) for every connection the presenter has with a demo student."""
    return await (await conn.execute(
        "select d.full_name, c.status" + _PAIRS + " order by 1", {"me": me})).fetchall()


async def clear(conn: psycopg.AsyncConnection, me: str) -> int:
    cur = await conn.execute("delete from public.connections where id in (select c.id" + _PAIRS + ")", {"me": me})
    return cur.rowcount


async def reset(conn: psycopg.AsyncConnection, me: str, first: str, *, empty: bool = False) -> tuple[int, int]:
    """Remove the presenter's demo connections, then (unless empty) lay down the baseline.
    Returns (removed, created). Real students' connections are never touched."""
    async with conn.transaction():
        removed = await clear(conn, me)
        # Withdraw any "Been there" offer made on stage, so the opt-in card shows again.
        await conn.execute(
            "update public.course_members set open_to_help = false, help_note = null where user_id = %s and open_to_help",
            (me,))
        if empty:
            return removed, 0
        courses = dict(await (await conn.execute(
            "select code, id from public.courses where term = %s and code = any(%s)",
            (TERM, sorted({s.course for s in BASELINE} | {m[1] for m in MEMBERSHIPS})))).fetchall())
        mine = dict(await (await conn.execute(
            "select course_id, status from public.course_members where user_id = %s", (me,))).fetchall())
        for slug, code, status in MEMBERSHIPS:
            if courses.get(code) not in mine:
                continue  # presenter isn't in that course, so the membership would show nothing
            await conn.execute(
                """insert into public.course_members (user_id, course_id, status) values (%s, %s, %s)
                   on conflict (user_id, course_id) do update set status = excluded.status""",
                (_by_slug(slug), courses[code], status))
        created = 0
        for s in BASELINE:
            course_id = courses.get(s.course)
            if course_id not in mine:
                continue  # presenter isn't in that course: skip rather than invent a membership
            demo = _by_slug(s.slug)
            requester, addressee = (me, demo) if s.from_presenter else (demo, me)
            await conn.execute(
                """insert into public.connections
                     (requester_id, addressee_id, course_id, message, status, created_at, responded_at)
                   values (%s, %s, %s, %s, %s, %s, %s)""",
                (requester, addressee, course_id, s.message.format(first=first) if s.message else None,
                 "accepted" if s.accepted else "pending", s.sent, s.answered))
            created += 1
    return removed, created
