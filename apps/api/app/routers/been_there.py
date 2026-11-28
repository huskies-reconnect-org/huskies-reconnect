""""Been there": students who took this course in an earlier semester and offered to help.

Opt-in only (course_members.open_to_help, set from the alumni group). Asking goes through
the same consent-based connection request as classmates: contact details are shared only if
the helper accepts, and a "not now" is never shown to the asker.
"""
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from psycopg import AsyncConnection
from psycopg.rows import dict_row
from pydantic import BaseModel, Field

from app.db import get_conn
from app.deps import get_current_user_id
from app.icebreakers import Ask, Generator, Person, get_generator
from app.insights import shared_reasons
from app.routers.connections import Connection, request_connection
from app.routers.icebreakers import Icebreaker, generate
from app.routers.icebreakers import _check_rate_limit as _check_draft_limit

router = APIRouter(prefix="/courses", tags=["been-there"])

MAX_HELPERS = 6
_SEASONS = {"SP": "Spring", "SU": "Summer", "FA": "Fall", "WI": "Winter"}


def term_label(term: str) -> str:
    """'2026SP' -> 'Spring 2026'; anything else is shown as is."""
    year, season = term[:4], term[4:]
    return f"{_SEASONS[season]} {year}" if year.isdigit() and season in _SEASONS else term


class Helper(BaseModel):
    user_id: UUID
    full_name: str | None
    major: str | None
    grad_year: int | None
    avatar_color: str | None
    avatar_badge: str | None
    is_demo: bool
    took: str  # "Spring 2026"
    help_note: str | None
    shared: list[str] = []
    connection: Literal["none", "pending_out", "pending_in", "connected"] = "none"
    connection_id: UUID | None = None


class AskIn(BaseModel):
    message: str = Field(min_length=1, max_length=1000)


# Alumni of earlier offerings of the same course (same code, ended before this one) who opted in.
_HELPERS_SQL = """
    select distinct on (u.id)
           u.id as user_id, u.full_name, u.major, u.grad_year, u.avatar_color, u.avatar_badge, u.is_demo,
           u.interests, u.goals, past.term, past.ends_on, h.help_note
      from public.courses cur
      join public.courses past on past.code = cur.code and past.ends_on < cur.ends_on
      join public.course_members h on h.course_id = past.id and h.status = 'alumni' and h.open_to_help
      join public.users u on u.id = h.user_id
     where cur.id = %(course)s and u.id <> %(me)s
       {extra}
     order by u.id, past.ends_on desc
"""


async def _context(conn: AsyncConnection, course_id: UUID, me: str) -> dict:
    async with conn.cursor(row_factory=dict_row) as cur:
        await cur.execute(
            """select c.code, c.title, m.status as my_status,
                      u.full_name, u.major, u.interests, u.goals
                 from public.courses c
                 join public.users u on u.id = %(me)s
                 left join public.course_members m on m.course_id = c.id and m.user_id = u.id
                where c.id = %(course)s""", {"course": course_id, "me": me})
        row = await cur.fetchone()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Course not found")
    if row["my_status"] is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Join this course to see who's been there")
    return row


async def _helpers(conn: AsyncConnection, course_id: UUID, me: str, only: UUID | None = None) -> list[dict]:
    async with conn.cursor(row_factory=dict_row) as cur:
        await cur.execute(_HELPERS_SQL.format(extra="and u.id = %(only)s" if only else ""),
                          {"course": course_id, "me": me, "only": only})
        rows = await cur.fetchall()
    # Most recent cohort first: they know the course as it's taught now.
    return sorted(rows, key=lambda r: (-r["ends_on"].toordinal(), r["full_name"] or ""))


@router.get("/{course_id}/been-there", response_model=list[Helper])
async def been_there(course_id: UUID, me: str = Depends(get_current_user_id),
                     conn: AsyncConnection = Depends(get_conn)) -> list[Helper]:
    """Students who took this course before and said they're happy to help."""
    ctx = await _context(conn, course_id, me)
    rows = (await _helpers(conn, course_id, me))[:MAX_HELPERS]
    links = {}
    if rows:
        for cid, state, requester, other in await (await conn.execute(
            """select id, status, requester_id::text,
                      (case when requester_id = %(me)s then addressee_id else requester_id end)::text
                 from public.connections
                where %(me)s in (requester_id, addressee_id)
                  and (case when requester_id = %(me)s then addressee_id else requester_id end) = any(%(others)s)""",
            {"me": me, "others": [r["user_id"] for r in rows]})).fetchall():
            links[other] = (cid, state, requester)

    out = []
    for r in rows:
        state, cid = "none", None
        link = links.get(str(r["user_id"]))
        if link and not (link[1] == "declined" and link[2] != me):
            cid = link[0]
            state = "connected" if link[1] == "accepted" else ("pending_out" if link[2] == me else "pending_in")
        out.append(Helper(
            user_id=r["user_id"], full_name=r["full_name"], major=r["major"], grad_year=r["grad_year"],
            avatar_color=r["avatar_color"], avatar_badge=r["avatar_badge"], is_demo=r["is_demo"],
            took=term_label(r["term"]), help_note=r["help_note"],
            shared=shared_reasons(ctx["interests"], ctx["goals"], r["interests"], r["goals"]),
            connection=state, connection_id=cid))
    return out


async def _one_helper(conn: AsyncConnection, course_id: UUID, me: str, helper_id: UUID) -> dict:
    rows = await _helpers(conn, course_id, me, only=helper_id)
    if not rows:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "They're not on this course's Been there list")
    return rows[0]


@router.post("/{course_id}/been-there/{helper_id}/draft", response_model=Icebreaker)
async def draft_question(course_id: UUID, helper_id: UUID, me: str = Depends(get_current_user_id),
                         conn: AsyncConnection = Depends(get_conn),
                         generator: Generator = Depends(get_generator)) -> Icebreaker:
    """AI-drafted question to someone who's been there. Same safety checks as intros."""
    ctx = await _context(conn, course_id, me)
    if not ctx["interests"] or not ctx["goals"]:
        raise HTTPException(status.HTTP_409_CONFLICT, "Complete your profile first")
    h = await _one_helper(conn, course_id, me, helper_id)
    _check_draft_limit(me)
    sender = Person(ctx["full_name"] or "A student", ctx["major"], ctx["interests"], ctx["goals"])
    helper = Person(h["full_name"] or "Student", h["major"], h["interests"], h["goals"])
    return await generate(generator, sender, helper, f"{ctx['code']} {ctx['title']}",
                          ask=Ask(term=term_label(h["term"]), note=h["help_note"]))


@router.post("/{course_id}/been-there/{helper_id}/ask", response_model=Connection)
async def ask(course_id: UUID, helper_id: UUID, body: AskIn, me: str = Depends(get_current_user_id),
              conn: AsyncConnection = Depends(get_conn)) -> Connection:
    """Send your question as a connection request, filed under this course."""
    await _context(conn, course_id, me)
    h = await _one_helper(conn, course_id, me, helper_id)
    return await request_connection(conn, me, str(helper_id), course_id, body.message, bool(h["is_demo"]))
