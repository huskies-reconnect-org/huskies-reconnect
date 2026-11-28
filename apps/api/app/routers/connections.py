"""Consent-based connections. A student sends a request (optionally with their intro) to a
classmate they matched with; contact details are shared only once the classmate accepts.
Declines are silent: the requester keeps seeing "pending", so nobody is told they were turned down."""
import time
from collections import defaultdict, deque
from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from psycopg import AsyncConnection
from psycopg.rows import dict_row
from pydantic import BaseModel, Field

from app.db import get_conn
from app.deps import get_current_user_id
from app.insights import shared_reasons
from app.safety import check_message

router = APIRouter(tags=["connections"])

_RATE_LIMIT, _RATE_WINDOW_S = 20, 3600  # requests per user per hour, against spam
_recent: dict[str, deque[float]] = defaultdict(deque)

_REASON_TEXT = {
    "email": "Leave out email addresses. You'll both see contact details once they accept.",
    "phone": "Leave out phone numbers. You'll both see contact details once they accept.",
    "link": "Leave out links for now.",
    "profanity": "Please keep it friendly.",
    "too_long": "Keep it under 1000 characters.",
    "empty": "Write a short message, or send the request without one.",
}


def _check_rate_limit(user_id: str) -> None:
    now = time.monotonic()
    q = _recent[user_id]
    while q and now - q[0] > _RATE_WINDOW_S:
        q.popleft()
    if len(q) >= _RATE_LIMIT:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "That's a lot of requests. Try again later.")
    q.append(now)


class ConnectIn(BaseModel):
    message: str | None = Field(default=None, max_length=1000)


class Person(BaseModel):
    user_id: UUID
    full_name: str | None
    major: str | None
    avatar_color: str | None
    avatar_badge: str | None
    is_demo: bool
    email: str | None  # only once connected


class CourseRef(BaseModel):
    id: UUID
    code: str
    title: str
    my_membership: Literal["active", "alumni"] | None


class Connection(BaseModel):
    id: UUID
    status: Literal["pending", "connected"]
    direction: Literal["incoming", "outgoing"]
    person: Person
    course: CourseRef
    message: str | None
    created_at: datetime
    responded_at: datetime | None
    shared: list[str] = []
    also_in: list[str] = []  # other courses you're both taking now


class Nudge(BaseModel):
    kind: Literal["catch_up", "shared_course"]
    text: str
    connection_id: UUID
    course_id: UUID
    user_id: UUID


class Pack(BaseModel):
    incoming: list[Connection]
    outgoing: list[Connection]
    connected: list[Connection]
    nudges: list[Nudge]


class PackSummary(BaseModel):
    incoming: int
    connected: int


_LIST_SQL = """
    select c.id, c.status, c.message, c.created_at, c.responded_at,
           c.requester_id = %(me)s as outgoing,
           o.id as other_id, o.full_name, o.major, o.avatar_color, o.avatar_badge, o.is_demo, o.email,
           o.interests as other_interests, o.goals as other_goals,
           co.id as course_id, co.code, co.title,
           (select m.status from public.course_members m
             where m.course_id = co.id and m.user_id = %(me)s) as my_membership
      from public.connections c
      join public.users o on o.id = case when c.requester_id = %(me)s then c.addressee_id else c.requester_id end
      join public.courses co on co.id = c.course_id
     where %(me)s in (c.requester_id, c.addressee_id)
       {extra}
     order by coalesce(c.responded_at, c.created_at) desc
"""


async def _rows(conn: AsyncConnection, me: str, extra: str = "", **params) -> list[dict]:
    async with conn.cursor(row_factory=dict_row) as cur:
        await cur.execute(_LIST_SQL.format(extra=extra), {"me": me, **params})
        return await cur.fetchall()


def _to_connection(r: dict, me_row: dict, also_in: list[str] | None = None) -> Connection:
    connected = r["status"] == "accepted"
    return Connection(
        id=r["id"],
        # A declined request still reads as pending to the person who sent it.
        status="connected" if connected else "pending",
        direction="outgoing" if r["outgoing"] else "incoming",
        person=Person(user_id=r["other_id"], full_name=r["full_name"], major=r["major"],
                      avatar_color=r["avatar_color"], avatar_badge=r["avatar_badge"], is_demo=r["is_demo"],
                      email=r["email"] if connected else None),
        course=CourseRef(id=r["course_id"], code=r["code"], title=r["title"], my_membership=r["my_membership"]),
        message=r["message"], created_at=r["created_at"], responded_at=r["responded_at"],
        shared=shared_reasons(me_row["interests"], me_row["goals"], r["other_interests"], r["other_goals"]),
        also_in=also_in or [],
    )


async def _me(conn: AsyncConnection, me: str) -> dict:
    async with conn.cursor(row_factory=dict_row) as cur:
        await cur.execute("select interests, goals from public.users where id = %s", (me,))
        row = await cur.fetchone()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Profile not found")
    return row


async def _one(conn: AsyncConnection, me: str, connection_id: UUID) -> Connection:
    rows = await _rows(conn, me, "and c.id = %(cid)s", cid=connection_id)
    if not rows:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Connection not found")
    return _to_connection(rows[0], await _me(conn, me))


@router.post("/courses/{course_id}/matches/{classmate_id}/connect", response_model=Connection)
async def connect(
    course_id: UUID,
    classmate_id: UUID,
    body: ConnectIn,
    me: str = Depends(get_current_user_id),
    conn: AsyncConnection = Depends(get_conn),
) -> Connection:
    """Ask a classmate to connect. Idempotent; if they already asked you, this accepts."""
    if str(classmate_id) == me:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "You can't connect with yourself")
    row = await (await conn.execute(
        """select exists (select 1 from public.courses where id = %(c)s),
                  (select status from public.course_members where course_id = %(c)s and user_id = %(me)s),
                  (select status from public.course_members where course_id = %(c)s and user_id = %(them)s),
                  (select is_demo from public.users where id = %(them)s)""",
        {"c": course_id, "me": me, "them": classmate_id})).fetchone()
    course_exists, my_status, their_status, their_demo = row
    if not course_exists:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Course not found")
    if my_status is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Join this course to connect with classmates")
    if their_status is None or their_status != my_status:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Classmate not found in this course")
    return await request_connection(conn, me, str(classmate_id), course_id, body.message, bool(their_demo))


async def request_connection(conn: AsyncConnection, me: str, them: str, course_id: UUID,
                             message: str | None, their_demo: bool) -> Connection:
    """Create (or settle) the one connection row between two students. The caller has already
    checked they're allowed to reach each other. Mutual interest accepts; a request I declined
    earlier restarts from me; anything else is left as it is."""
    if them == me:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "You can't connect with yourself")
    message = (message or "").strip() or None
    if message:
        verdict = check_message(message)
        if not verdict.ok:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, _REASON_TEXT.get(verdict.reason, "Edit your message and try again."))

    async with conn.transaction():
        existing = await (await conn.execute(
            """select id, requester_id::text, status from public.connections
                where least(requester_id, addressee_id) = least(%(me)s::uuid, %(them)s::uuid)
                  and greatest(requester_id, addressee_id) = greatest(%(me)s::uuid, %(them)s::uuid)
                for update""", {"me": me, "them": them})).fetchone()
        if existing:
            cid, requester, state = existing
            they_asked = requester == them
            if state == "pending" and they_asked:
                # Mutual interest: their pending request becomes a connection.
                await conn.execute("update public.connections set status = 'accepted', responded_at = now() where id = %s", (cid,))
            elif state == "declined" and they_asked:
                # I declined them before and now I'm reaching out: start fresh, from me.
                await conn.execute(
                    """update public.connections set requester_id = %s, addressee_id = %s, course_id = %s,
                              message = %s, status = 'pending', created_at = now(), responded_at = null
                        where id = %s""", (me, them, course_id, message, cid))
            # Otherwise (already connected, or my own request is outstanding): nothing changes.
            return await _one(conn, me, cid)

        _check_rate_limit(me)
        # Demo students can't sign in, so they accept straight away; the UI labels them.
        cid = (await (await conn.execute(
            """insert into public.connections (requester_id, addressee_id, course_id, message, status, responded_at)
               values (%(me)s, %(them)s, %(c)s, %(msg)s,
                       case when %(demo)s then 'accepted' else 'pending' end,
                       case when %(demo)s then now() end) returning id""",
            {"me": me, "them": them, "c": course_id, "msg": message, "demo": their_demo})).fetchone())[0]
        return await _one(conn, me, cid)


async def _respond(conn: AsyncConnection, me: str, connection_id: UUID, new_status: str) -> None:
    row = await (await conn.execute(
        "select addressee_id::text, status from public.connections where id = %s", (connection_id,))).fetchone()
    if row is None or row[0] != me:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Request not found")
    if row[1] != "pending":
        raise HTTPException(status.HTTP_409_CONFLICT, "This request was already answered")
    await conn.execute("update public.connections set status = %s, responded_at = now() where id = %s",
                       (new_status, connection_id))


@router.post("/connections/{connection_id}/accept", response_model=Connection)
async def accept(connection_id: UUID, me: str = Depends(get_current_user_id),
                 conn: AsyncConnection = Depends(get_conn)) -> Connection:
    await _respond(conn, me, connection_id, "accepted")
    return await _one(conn, me, connection_id)


@router.post("/connections/{connection_id}/decline", status_code=status.HTTP_204_NO_CONTENT)
async def decline(connection_id: UUID, me: str = Depends(get_current_user_id),
                  conn: AsyncConnection = Depends(get_conn)) -> None:
    await _respond(conn, me, connection_id, "declined")


@router.get("/connections/summary", response_model=PackSummary)
async def summary(me: str = Depends(get_current_user_id), conn: AsyncConnection = Depends(get_conn)) -> PackSummary:
    incoming, connected = await (await conn.execute(
        """select count(*) filter (where addressee_id = %(me)s and status = 'pending'),
                  count(*) filter (where status = 'accepted')
             from public.connections where %(me)s in (requester_id, addressee_id)""", {"me": me})).fetchone()
    return PackSummary(incoming=incoming, connected=connected)


@router.get("/connections", response_model=Pack)
async def pack(me: str = Depends(get_current_user_id), conn: AsyncConnection = Depends(get_conn)) -> Pack:
    """Your pack: requests waiting for you, requests you sent, your connections, and
    moments worth reconnecting (a course you shared has ended, or you share a new one)."""
    me_row = await _me(conn, me)
    rows = await _rows(conn, me)

    # Other courses each connection is taking with you right now.
    connected_ids = [r["other_id"] for r in rows if r["status"] == "accepted"]
    also: dict[str, list[tuple[str, str]]] = defaultdict(list)
    if connected_ids:
        for other, code, course_id in await (await conn.execute(
            """select theirs.user_id::text, co.code, co.id::text
                 from public.course_members mine
                 join public.course_members theirs on theirs.course_id = mine.course_id
                  and theirs.user_id = any(%(others)s) and theirs.status = 'active'
                 join public.courses co on co.id = mine.course_id
                where mine.user_id = %(me)s and mine.status = 'active'
                order by co.code""", {"me": me, "others": connected_ids})).fetchall():
            also[other].append((code, course_id))

    incoming, outgoing, connected, nudges = [], [], [], []
    for r in rows:
        if r["status"] == "accepted":
            extra = [(code, cid) for code, cid in also[str(r["other_id"])] if cid != str(r["course_id"])]
            c = _to_connection(r, me_row, [code for code, _ in extra])
            connected.append(c)
            first = (c.person.full_name or "your classmate").split()[0]
            if c.course.my_membership == "alumni":
                nudges.append(Nudge(kind="catch_up", text=f"{c.course.code} has ended. Catch up with {first}?",
                                    connection_id=c.id, course_id=c.course.id, user_id=c.person.user_id))
            for code, cid in extra[:1]:
                nudges.append(Nudge(kind="shared_course", text=f"You and {first} are both in {code} now.",
                                    connection_id=c.id, course_id=UUID(cid), user_id=c.person.user_id))
        elif r["outgoing"]:
            outgoing.append(_to_connection(r, me_row))
        elif r["status"] == "pending":
            incoming.append(_to_connection(r, me_row))
        # Requests I declined stay hidden.
    # Reconnecting after a course ends leads; one nudge per person (the catch-up wins).
    nudges.sort(key=lambda n: n.kind != "catch_up")
    seen: set[UUID] = set()
    nudges = [n for n in nudges if not (n.user_id in seen or seen.add(n.user_id))]
    return Pack(incoming=incoming, outgoing=outgoing, connected=connected, nudges=nudges[:4])
