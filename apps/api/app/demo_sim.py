"""A simulated cohort for testing the Impact dashboard at scale. Not real usage.

~160 fictional students in Spring 2026 offerings of six courses (all ended), with connection
requests, acceptances, silent declines and pending requests over the semester. Generated from a
fixed seed, so every run produces the same data.

Kept apart from everything students see:
  * is_demo, email sim.NNN@northeastern.edu, banned in auth (nobody can sign in as one)
  * only in Spring 2026 offerings, which are hidden from the course list once Fall exists
  * no embeddings (never in anyone's matches), never "Been there" helpers
The admin Impact page shows them only under "Simulated cohort", never in the live numbers.
"""
import random
import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

import psycopg
from psycopg.types.json import Jsonb

SIM_TERM, SIM_ENDS_ON = "2026SP", date(2026, 4, 24)
SIM_CODES = ("CS5100", "CS6120", "CS5200", "CS5800", "CS5010", "DS5110")
SIM_EMAIL_LIKE = "sim.%@northeastern.edu"
N_STUDENTS = 160
_NAMESPACE = uuid.UUID("0b7c1e2a-5d34-4f6e-8a9b-3c2d1e0f4a5b")
_BANNED_UNTIL = "2100-01-01T00:00:00Z"

_FIRST = ("Aarav Abby Adrian Aiko Alex Amara Ana Andre Anika Arjun Ben Bianca Caleb Camila Chen Chloe Dana Dev "
          "Diego Elena Eli Emma Farah Felix Gabriel Hana Hugo Imani Isaac Ivy Jae Jonah Kai Kavya Leo Lena "
          "Liam Lucia Malik Mei Mira Nadia Nikhil Noah Olivia Omar Priyanka Quinn Rafael Rhea Sam Sana Sara "
          "Tariq Theo Uma Victor Wen Yara Yusuf Zoe").split()
_LAST = ("Ahmed Alvarez Bose Brooks Carter Chandra Cohen Das Diaz Evans Fischer Garcia Gupta Hale Huang Iyer "
         "Jensen Kapoor Kim Kowalski Lee Lopez Mehta Moreno Nair Nguyen Okoro Park Patel Quinn Rao Reyes Rossi "
         "Sato Shah Silva Singh Tanaka Torres Wang Wu Yamamoto Zhang").split()
_MAJORS = ("MS Computer Science", "MS Computer Science", "MS Artificial Intelligence", "MS Data Science",
           "MS Computer Science (Align)", "MS Information Systems")
_INTERESTS = ("Natural language processing", "Large language models", "Computer vision", "Robotics",
              "Reinforcement learning", "AI ethics", "Machine learning for healthcare", "Fintech",
              "Distributed systems", "Cloud infrastructure", "Data visualization", "Security and privacy",
              "Game AI", "Recommender systems", "AI in education", "Open-source ML")
_GOALS = ("Find a study group for the midterm", "Land a co-op in machine learning", "Find a project partner",
          "Get into a research lab", "Prepare for technical interviews with a partner", "Find a mentor",
          "Form a hackathon team", "Build a portfolio project")
# Course sizes differ, like real enrollments: weights for picking courses.
_COURSE_WEIGHT = {"CS5100": 5, "CS6120": 3, "CS5200": 4, "CS5800": 4, "CS5010": 3, "DS5110": 2}


@dataclass(frozen=True)
class SimStudent:
    n: int
    full_name: str
    major: str
    grad_year: int
    interests: str
    goals: str
    courses: tuple[str, ...]

    @property
    def id(self) -> str:
        return str(uuid.uuid5(_NAMESPACE, f"sim-{self.n}"))

    @property
    def email(self) -> str:
        return f"sim.{self.n:03d}@northeastern.edu"


@dataclass(frozen=True)
class SimConnection:
    requester: str
    addressee: str
    course: str
    status: str  # pending | accepted | declined
    created_at: datetime
    responded_at: datetime | None


def build(seed: int = 2026, n: int = N_STUDENTS) -> tuple[list[SimStudent], list[SimConnection]]:
    rng = random.Random(seed)
    codes = list(_COURSE_WEIGHT)
    weights = list(_COURSE_WEIGHT.values())
    students: list[SimStudent] = []
    for i in range(1, n + 1):
        k = rng.choices((1, 2, 3), weights=(2, 5, 3))[0]
        taken: list[str] = []
        while len(taken) < k:
            c = rng.choices(codes, weights=weights)[0]
            if c not in taken:
                taken.append(c)
        students.append(SimStudent(
            n=i, full_name=f"{rng.choice(_FIRST)} {rng.choice(_LAST)}", major=rng.choice(_MAJORS),
            grad_year=rng.choice((2026, 2027, 2027)),
            interests=", ".join(rng.sample(_INTERESTS, rng.choice((2, 3)))),
            goals=rng.choice(_GOALS), courses=tuple(taken)))

    by_course: dict[str, list[SimStudent]] = {c: [] for c in codes}
    for s in students:
        for c in s.courses:
            by_course[c].append(s)

    start = datetime(2026, 1, 12, 15, tzinfo=timezone.utc)
    seen: set[frozenset[str]] = set()
    connections: list[SimConnection] = []
    for s in students:
        for course in s.courses:
            classmates = [o for o in by_course[course] if o.n != s.n]
            # Most students send 0-2 requests per course; a few are very social.
            for other in rng.sample(classmates, min(len(classmates), rng.choices((0, 1, 2, 3), weights=(3, 4, 2, 1))[0])):
                pair = frozenset((s.id, other.id))
                if pair in seen:
                    continue
                seen.add(pair)
                sent = start + timedelta(days=rng.randint(0, 85), hours=rng.randint(0, 9))
                status = rng.choices(("accepted", "declined", "pending"), weights=(72, 12, 16))[0]
                answered = sent + timedelta(hours=rng.randint(2, 96)) if status != "pending" else None
                connections.append(SimConnection(s.id, other.id, course, status, sent, answered))
    return students, connections


async def seed(conn: psycopg.AsyncConnection, seed_value: int = 2026) -> dict[str, int]:
    """Create or refresh the simulated cohort. Idempotent: removes the previous one first."""
    students, connections = build(seed_value)
    async with conn.transaction():
        await _delete(conn)
        fall = dict(await (await conn.execute(
            "select code, id from public.courses where term = '2026FA' and code = any(%s)", (list(SIM_CODES),))).fetchall())
        for code in SIM_CODES:
            await conn.execute(
                """insert into public.courses (code, title, term, ends_on)
                   select code, title, %(term)s, %(ends)s from public.courses
                    where id = %(fall)s
                      and not exists (select 1 from public.courses where code = %(code)s and term = %(term)s)""",
                {"term": SIM_TERM, "ends": SIM_ENDS_ON, "fall": fall[code], "code": code})
        past = dict(await (await conn.execute(
            "select code, id from public.courses where term = %s and code = any(%s)",
            (SIM_TERM, list(SIM_CODES)))).fetchall())

        async with conn.cursor() as cur:
            await cur.executemany(
                """insert into auth.users
                     (instance_id, id, aud, role, email, encrypted_password, email_confirmed_at,
                      raw_app_meta_data, raw_user_meta_data, banned_until, created_at, updated_at,
                      confirmation_token, recovery_token, email_change_token_new, email_change)
                   values ('00000000-0000-0000-0000-000000000000', %s, 'authenticated', 'authenticated',
                           %s, '', now(), %s, %s, %s, now(), now(), '', '', '', '')""",
                [(s.id, s.email, Jsonb({"provider": "email", "providers": ["email"], "demo": True, "sim": True}),
                  Jsonb({"full_name": s.full_name}), _BANNED_UNTIL) for s in students])
            await cur.executemany(
                """update public.users set full_name = %s, major = %s, grad_year = %s, interests = %s, goals = %s,
                          is_demo = true where id = %s""",
                [(s.full_name, s.major, s.grad_year, s.interests, s.goals, s.id) for s in students])
            await cur.executemany(
                """insert into public.course_members (user_id, course_id, status, joined_at)
                   values (%s, %s, 'alumni', '2026-01-12')""",
                [(s.id, past[c]) for s in students for c in s.courses])
            await cur.executemany(
                """insert into public.connections (requester_id, addressee_id, course_id, status, created_at, responded_at)
                   values (%s, %s, %s, %s, %s, %s)""",
                [(c.requester, c.addressee, past[c.course], c.status, c.created_at, c.responded_at) for c in connections])
    return {"students": len(students), "memberships": sum(len(s.courses) for s in students),
            "requests": len(connections), "accepted": sum(c.status == "accepted" for c in connections)}


async def _delete(conn: psycopg.AsyncConnection) -> int:
    cur = await conn.execute("delete from auth.users where email like %s", (SIM_EMAIL_LIKE,))
    return cur.rowcount


async def remove(conn: psycopg.AsyncConnection) -> int:
    async with conn.transaction():
        return await _delete(conn)
