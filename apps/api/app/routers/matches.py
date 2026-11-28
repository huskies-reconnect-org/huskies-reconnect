from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from psycopg import AsyncConnection
from psycopg.rows import dict_row
from pydantic import BaseModel

from app.config import get_settings
from app.db import get_conn
from app.deps import get_current_user_id
from app.insights import shared_reasons

router = APIRouter(prefix="/courses", tags=["matches"])


class Match(BaseModel):
    user_id: UUID
    full_name: str | None
    major: str | None
    grad_year: int | None
    interests: str | None
    goals: str | None
    avatar_color: str | None
    avatar_badge: str | None
    similarity: float
    strength: Literal["strong", "good", "possible"]
    is_demo: bool
    shared: list[str] = []  # why you match, e.g. ["NLP & LLMs", "Both want a study group"]
    connection: Literal["none", "pending_out", "pending_in", "connected"] = "none"
    connection_id: UUID | None = None


# Operator is schema-qualified so this works whatever the search_path is.
_MATCHES_SQL = """
    with me as (
        select u.embedding, u.embedding_model, m.status
          from public.users u
          join public.course_members m on m.user_id = u.id and m.course_id = %(course)s
         where u.id = %(me)s)
    select u.id as user_id, u.full_name, u.major, u.grad_year, u.interests, u.goals, u.is_demo,
           u.avatar_color, u.avatar_badge,
           1 - (u.embedding OPERATOR(extensions.<=>) me.embedding) as similarity
      from public.course_members m
      join public.users u on u.id = m.user_id
      cross join me
     where m.course_id = %(course)s
       and m.status = me.status  -- same cohort: current students, or alumni after the semester ends
       and u.id <> %(me)s
       and u.embedding is not null
       and u.embedding_model = me.embedding_model  -- vectors from different models/formats aren't comparable
       and 1 - (u.embedding OPERATOR(extensions.<=>) me.embedding) >= %(min_similarity)s
     order by u.embedding OPERATOR(extensions.<=>) me.embedding, u.id
     limit %(limit)s
"""


@router.get("/{course_id}/matches", response_model=list[Match])
async def course_matches(
    course_id: UUID,
    limit: int = Query(default=5, ge=1, le=20),
    user_id: str = Depends(get_current_user_id),
    conn: AsyncConnection = Depends(get_conn),
) -> list[Match]:
    """Classmates in this course ranked by profile similarity, above the relevance bar."""
    row = await (await conn.execute(
        """select exists (select 1 from public.courses where id = %(course)s),
                  exists (select 1 from public.course_members
                           where course_id = %(course)s and user_id = %(me)s),
                  (select embedding is not null from public.users where id = %(me)s)""",
        {"course": course_id, "me": user_id},
    )).fetchone()
    course_exists, is_member, has_embedding = row

    if not course_exists:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Course not found")
    if not is_member:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Join this course to see classmates")
    if not has_embedding:
        raise HTTPException(status.HTTP_409_CONFLICT, "Complete your profile to see matches")

    settings = get_settings()
    async with conn.cursor(row_factory=dict_row) as cur:
        await cur.execute(_MATCHES_SQL, {
            "me": user_id,
            "course": course_id,
            "min_similarity": settings.match_min_similarity,
            "limit": limit,
        })
        rows = await cur.fetchall()
        await cur.execute("select interests, goals from public.users where id = %s", (user_id,))
        me = await cur.fetchone()
        await cur.execute(
            """select id, status, requester_id::text as requester,
                      case when requester_id = %(me)s then addressee_id else requester_id end::text as other
                 from public.connections
                where %(me)s in (requester_id, addressee_id)
                  and (case when requester_id = %(me)s then addressee_id else requester_id end) = any(%(others)s)""",
            {"me": user_id, "others": [r["user_id"] for r in rows]})
        links = {c["other"]: c for c in await cur.fetchall()}

    def link_state(other: str) -> tuple[str, UUID | None]:
        c = links.get(other)
        if c is None or (c["status"] == "declined" and c["requester"] != user_id):
            return "none", None  # a request I declined doesn't follow me around
        if c["status"] == "accepted":
            return "connected", c["id"]
        return ("pending_out" if c["requester"] == user_id else "pending_in"), c["id"]

    out = []
    for r in rows:
        state, cid = link_state(str(r["user_id"]))
        out.append(Match(**r, strength=strength(r["similarity"]),
                         shared=shared_reasons(me["interests"], me["goals"], r["interests"], r["goals"]),
                         connection=state, connection_id=cid))
    return out


def strength(similarity: float) -> Literal["strong", "good", "possible"]:
    s = get_settings()
    if similarity >= s.match_strong_similarity:
        return "strong"
    if similarity >= s.match_good_similarity:
        return "good"
    return "possible"
