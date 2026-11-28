"""Fictional demo classmates for the showcase.

Each gets a real profile embedding (same embedder as real users) so match scores
are meaningful. Users are created directly in auth.users with an unusable email
and a permanent ban, so nobody can ever sign in as one. All flagged is_demo.
"""
import uuid
from dataclasses import dataclass
from datetime import date

import psycopg
from psycopg.types.json import Jsonb

from app.embeddings import Embedder, embedding_tag, profile_text, to_pgvector

_NAMESPACE = uuid.UUID("6f1c9a52-3b8e-4d71-9a0e-5c2f7d4b8e11")
DEMO_COURSES = ("CS5100", "CS6120")
# "Been there" helpers took these courses in an earlier offering that the seed creates.
PAST_TERM, PAST_ENDS_ON = "2026SP", date(2026, 4, 24)
_BANNED_UNTIL = "2100-01-01T00:00:00Z"  # finite: Supabase Auth can't parse 'infinity'


@dataclass(frozen=True)
class DemoStudent:
    slug: str
    full_name: str
    major: str
    grad_year: int
    interests: str
    goals: str
    courses: tuple[str, ...] = ("CS5100",)
    avatar_color: str | None = None
    avatar_badge: str | None = None
    # (course code, what they can help with): finished in PAST_TERM, opted in to "Been there".
    helps: tuple[tuple[str, str], ...] = ()

    @property
    def id(self) -> str:
        return str(uuid.uuid5(_NAMESPACE, self.slug))

    @property
    def email(self) -> str:
        return f"demo.{self.slug}@northeastern.edu"


STUDENTS: tuple[DemoStudent, ...] = (
    DemoStudent("maya.patel", "Maya Patel", "MS Computer Science", 2027,
                "Natural language processing, evaluating large language models, contributing to open-source ML libraries",
                "Join an NLP research group and start a study group for CS6120",
                ("CS5100", "CS6120"),
                avatar_color="blush", avatar_badge="Natural language processing"),
    DemoStudent("daniel.okafor", "Daniel Okafor", "MS Artificial Intelligence", 2027,
                "Reinforcement learning, robotics, building and flying drones",
                "Land a robotics co-op and find a partner for an RL course project",
                avatar_color="peach", avatar_badge="robotics"),
    DemoStudent("sofia.ramirez", "Sofia Ramirez", "MS Data Science", 2026,
                "Machine learning for healthcare, clinical data, fairness in medical AI",
                "Find a health-tech co-op and connect with other women in data science",
                avatar_color="mint", avatar_badge="Machine learning for healthcare"),
    DemoStudent("ethan.liu", "Ethan Liu", "MS Computer Science", 2027,
                "Computer vision, augmented reality, street photography",
                "Build a computer vision portfolio project and form a hackathon team",
                avatar_color="lavender", avatar_badge="Computer vision"),
    DemoStudent("priya.raman", "Priya Raman", "MS Computer Science", 2026,
                "Time-series forecasting, fintech, competitive chess",
                "Get a quant or fintech internship and find a mock-interview partner",
                avatar_color="butter", avatar_badge="fintech"),
    DemoStudent("jordan.kim", "Jordan Kim", "MS Computer Science (Align)", 2027,
                "AI in education, accessibility, career switch from high school teaching",
                "Find an algorithms study group and a mentor who also switched into tech",
                avatar_color="teal", avatar_badge="AI in education"),
    DemoStudent("aisha.hassan", "Aisha Hassan", "MS Artificial Intelligence", 2027,
                "AI ethics and policy, language model safety, debate",
                "Co-write a paper on responsible AI and start a reading group on LLM safety",
                ("CS5100", "CS6120"),
                avatar_color="sky", avatar_badge="AI ethics and policy"),
    DemoStudent("lucas.moreau", "Lucas Moreau", "MS Computer Science", 2026,
                "Game AI, procedural generation, indie games, composing music",
                "Form a team for a game jam and find a co-founder for an indie game",
                avatar_color="stone", avatar_badge="Game AI"),
    # Took the courses last spring and offered to help this semester's students.
    DemoStudent("rohan.mehta", "Rohan Mehta", "MS Computer Science", 2026,
                "Large language models, retrieval-augmented generation, teaching intro Python",
                "Help newer students find their way through the AI courses and land an ML engineering role",
                courses=(), avatar_color="mint", avatar_badge="Large language models",
                helps=(("CS5100", "The search and planning projects, and which electives pair well with CS5100"),
                       ("CS6120", "Getting started with transformer projects and picking a final project topic"))),
    DemoStudent("grace.adeyemi", "Grace Adeyemi", "MS Data Science", 2026,
                "Natural language processing for healthcare, clinical notes, model evaluation",
                "Mentor students preparing for data science co-ops",
                courses=(), avatar_color="lavender", avatar_badge="Natural language processing",
                helps=(("CS5100", "Balancing CS5100 with a co-op search, and turning the final project into a portfolio piece"),)),
    DemoStudent("mateo.silva", "Mateo Silva", "MS Artificial Intelligence", 2026,
                "Speech recognition, multilingual NLP, running",
                "Pay it forward: help students in the AI track and build an NLP study network",
                courses=(), avatar_color="butter", avatar_badge="Speech recognition",
                helps=(("CS5100", "How to prepare for the midterm, and what I'd do differently"),
                       ("CS6120", "Which readings matter most, and how to scope the term project"))),
)


async def seed(conn: psycopg.AsyncConnection, embedder: Embedder) -> int:
    """Create or update every demo student. Embeds first, so a Gemini failure writes nothing."""
    vectors = {s.slug: to_pgvector(await embedder.embed(profile_text(s.interests, s.goals)))
               for s in STUDENTS}

    async with conn.transaction():
        course_ids = dict(await (await conn.execute(
            "select code, id from public.courses where code = any(%s) and term = '2026FA'",
            (list(DEMO_COURSES),))).fetchall())
        missing = set(DEMO_COURSES) - set(course_ids)
        if missing:
            raise RuntimeError(f"Demo courses not found: {sorted(missing)}")
        # Earlier offerings for "Been there" (same code and title, ended last spring).
        past_codes = sorted({code for s in STUDENTS for code, _ in s.helps})
        for code in past_codes:
            await conn.execute(
                """insert into public.courses (code, title, term, ends_on)
                   select code, title, %(term)s, %(ends)s from public.courses
                    where id = %(cur)s
                      and not exists (select 1 from public.courses where code = %(code)s and term = %(term)s)""",
                {"term": PAST_TERM, "ends": PAST_ENDS_ON, "cur": course_ids[code], "code": code})
        past_ids = dict(await (await conn.execute(
            "select code, id from public.courses where code = any(%s) and term = %s",
            (past_codes, PAST_TERM))).fetchall())

        for s in STUDENTS:
            # Empty-string token columns: Supabase Auth fails to read rows where they're NULL.
            await conn.execute(
                """insert into auth.users
                     (instance_id, id, aud, role, email, encrypted_password, email_confirmed_at,
                      raw_app_meta_data, raw_user_meta_data, banned_until, created_at, updated_at,
                      confirmation_token, recovery_token, email_change_token_new, email_change)
                   values ('00000000-0000-0000-0000-000000000000', %(id)s, 'authenticated', 'authenticated',
                           %(email)s, '', now(), %(app_meta)s, %(user_meta)s, %(banned)s, now(), now(),
                           '', '', '', '')
                   on conflict (id) do update set banned_until = excluded.banned_until""",
                {"id": s.id, "email": s.email, "banned": _BANNED_UNTIL,
                 "app_meta": Jsonb({"provider": "email", "providers": ["email"], "demo": True}),
                 "user_meta": Jsonb({"full_name": s.full_name})},
            )
            await conn.execute(
                """update public.users
                      set full_name = %(full_name)s, major = %(major)s, grad_year = %(grad_year)s,
                          interests = %(interests)s, goals = %(goals)s, is_demo = true,
                          avatar_color = %(avatar_color)s, avatar_badge = %(avatar_badge)s,
                          embedding = %(embedding)s::extensions.vector,
                          embedding_model = %(model)s, embedded_at = now()
                    where id = %(id)s""",
                {"id": s.id, "full_name": s.full_name, "major": s.major, "grad_year": s.grad_year,
                 "interests": s.interests, "goals": s.goals, "embedding": vectors[s.slug],
                 "avatar_color": s.avatar_color, "avatar_badge": s.avatar_badge,
                 "model": embedding_tag(embedder.model)},
            )
            for code in s.courses:
                await conn.execute(
                    """insert into public.course_members (user_id, course_id)
                       values (%s, %s) on conflict do nothing""",
                    (s.id, course_ids[code]),
                )
            for code, note in s.helps:
                await conn.execute(
                    """insert into public.course_members (user_id, course_id, status, open_to_help, help_note)
                       values (%s, %s, 'alumni', true, %s)
                       on conflict (user_id, course_id) do update
                          set status = 'alumni', open_to_help = true, help_note = excluded.help_note""",
                    (s.id, past_ids[code], note),
                )
    return len(STUDENTS)


async def remove(conn: psycopg.AsyncConnection) -> int:
    """Delete every is_demo user (cascades to profiles and memberships)."""
    async with conn.transaction():
        cur = await conn.execute(
            "delete from auth.users where id in (select id from public.users where is_demo)")
        return cur.rowcount
