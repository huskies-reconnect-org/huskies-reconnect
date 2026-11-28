from datetime import date
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from psycopg import AsyncConnection
from psycopg.rows import class_row
from pydantic import BaseModel, Field

from app.db import get_conn
from app.deps import get_current_user_id
from app.safety import check_message

router = APIRouter(prefix="/courses", tags=["courses"])


class Course(BaseModel):
    id: UUID
    code: str
    title: str
    term: str
    section: str | None
    ends_on: date
    member_count: int
    joined: bool
    membership: Literal["active", "alumni"] | None
    open_to_help: bool | None = None  # mine, once I'm in it
    help_note: str | None = None


# The API connects as postgres (RLS bypassed), so every query scopes to user_id itself.
_COURSE_SELECT = """
    select c.id, c.code, c.title, c.term, c.section, c.ends_on,
           (select count(*) from public.course_members m
             where m.course_id = c.id)::int as member_count,
           exists (select 1 from public.course_members m
                    where m.course_id = c.id and m.user_id = %(user_id)s) as joined,
           (select m.status from public.course_members m
             where m.course_id = c.id and m.user_id = %(user_id)s) as membership,
           (select m.open_to_help from public.course_members m
             where m.course_id = c.id and m.user_id = %(user_id)s) as open_to_help,
           (select m.help_note from public.course_members m
             where m.course_id = c.id and m.user_id = %(user_id)s) as help_note
      from public.courses c
"""

# An offering is superseded once a later offering of the same course exists (e.g. Spring 2026
# after Fall 2026 starts). Superseded offerings stay visible only to the students who took them.
_SUPERSEDED = """exists (select 1 from public.courses later
                          where later.code = c.code and later.ends_on > c.ends_on)"""


@router.get("", response_model=list[Course])
async def list_courses(
    user_id: str = Depends(get_current_user_id),
    conn: AsyncConnection = Depends(get_conn),
) -> list[Course]:
    async with conn.cursor(row_factory=class_row(Course)) as cur:
        await cur.execute(
            _COURSE_SELECT + f""" where not {_SUPERSEDED}
                                   or exists (select 1 from public.course_members m
                                               where m.course_id = c.id and m.user_id = %(user_id)s)
                                 order by c.ends_on desc, c.code, c.section""",
            {"user_id": user_id})
        return await cur.fetchall()


@router.post("/{course_id}/join", response_model=Course)
async def join_course(
    course_id: UUID,
    user_id: str = Depends(get_current_user_id),
    conn: AsyncConnection = Depends(get_conn),
) -> Course:
    """Idempotent: joining a course you're already in returns it unchanged."""
    async with conn.transaction():
        found = await (await conn.execute(
            f"""select {_SUPERSEDED},
                       exists (select 1 from public.course_members where course_id = c.id and user_id = %s)
                  from public.courses c where c.id = %s""", (user_id, course_id))).fetchone()
        if found is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Course not found")
        superseded, already_in = found
        if superseded and not already_in:
            raise HTTPException(status.HTTP_409_CONFLICT, "That offering has ended. Join the current one.")

        profile = await (await conn.execute(
            "select 1 from public.users where id = %s", (user_id,))).fetchone()
        if profile is None:
            # Signup trigger should always create this row.
            raise HTTPException(status.HTTP_409_CONFLICT, "Profile not found")

        await conn.execute(
            """insert into public.course_members (user_id, course_id)
               values (%s, %s) on conflict do nothing""",
            (user_id, course_id),
        )

        async with conn.cursor(row_factory=class_row(Course)) as cur:
            await cur.execute(_COURSE_SELECT + " where c.id = %(course_id)s",
                              {"user_id": user_id, "course_id": course_id})
            return await cur.fetchone()


@router.delete("/{course_id}/join", response_model=Course)
async def leave_course(
    course_id: UUID,
    user_id: str = Depends(get_current_user_id),
    conn: AsyncConnection = Depends(get_conn),
) -> Course:
    """Leave a course (active or alumni). Idempotent: leaving a course you're not in
    returns it unchanged. Only the membership row goes; nothing else references it,
    and matches are computed live, so you simply drop out of classmates' lists."""
    async with conn.transaction():
        await conn.execute(
            "delete from public.course_members where user_id = %s and course_id = %s",
            (user_id, course_id),
        )
        async with conn.cursor(row_factory=class_row(Course)) as cur:
            await cur.execute(_COURSE_SELECT + " where c.id = %(course_id)s",
                              {"user_id": user_id, "course_id": course_id})
            course = await cur.fetchone()
        if course is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Course not found")
        return course



class HelpIn(BaseModel):
    open_to_help: bool
    help_note: str | None = Field(default=None, max_length=200)


_NOTE_REASON = {
    "email": "Leave out email addresses. Students see your contact details only if you accept them.",
    "phone": "Leave out phone numbers. Students see your contact details only if you accept them.",
    "link": "Leave out links.",
    "profanity": "Please keep it friendly.",
}


@router.put("/{course_id}/help", response_model=Course)
async def set_help(
    course_id: UUID,
    body: HelpIn,
    user_id: str = Depends(get_current_user_id),
    conn: AsyncConnection = Depends(get_conn),
) -> Course:
    """Opt in (or out) of "Been there" for a course you've finished: later students taking
    it see you and can ask you about it, through the usual consent-based request."""
    note = (body.help_note or "").strip() or None
    if note:
        verdict = check_message(note)
        if not verdict.ok:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY,
                                _NOTE_REASON.get(verdict.reason, "Edit your note and try again."))
    async with conn.transaction():
        row = await (await conn.execute(
            "select status from public.course_members where course_id = %s and user_id = %s",
            (course_id, user_id))).fetchone()
        if row is None:
            exists = await (await conn.execute("select 1 from public.courses where id = %s", (course_id,))).fetchone()
            raise HTTPException(status.HTTP_403_FORBIDDEN if exists else status.HTTP_404_NOT_FOUND,
                                "Join this course first" if exists else "Course not found")
        if row[0] != "alumni":
            raise HTTPException(status.HTTP_409_CONFLICT, "You can offer help once the course has ended")
        await conn.execute(
            """update public.course_members set open_to_help = %s, help_note = %s
                where course_id = %s and user_id = %s""",
            (body.open_to_help, note if body.open_to_help else None, course_id, user_id))
        async with conn.cursor(row_factory=class_row(Course)) as cur:
            await cur.execute(_COURSE_SELECT + " where c.id = %(course_id)s",
                              {"user_id": user_id, "course_id": course_id})
            return await cur.fetchone()
