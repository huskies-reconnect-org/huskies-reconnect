"""Class pulse for students and an impact view for admins. Aggregates only."""
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from psycopg import AsyncConnection
from psycopg.rows import dict_row
from pydantic import BaseModel

from app.db import get_conn
from app.deps import get_current_user_id
from app.demo_sim import SIM_EMAIL_LIKE
from app.insights import class_pulse, has_theme
from app.routers.admin import require_admin

router = APIRouter(tags=["insights"])

MIN_GROUP = 2  # a theme shows only when at least this many students share it


class Theme(BaseModel):
    label: str
    count: int


class Pulse(BaseModel):
    members: int
    with_profiles: int
    interests: list[Theme]
    goals: list[Theme]
    connections: int


@router.get("/courses/{course_id}/pulse", response_model=Pulse)
async def pulse(course_id: UUID, me: str = Depends(get_current_user_id),
                conn: AsyncConnection = Depends(get_conn)) -> Pulse:
    """What this class is into, for members only, anonymized (themes need MIN_GROUP students)."""
    my_status = await (await conn.execute(
        "select status from public.course_members where course_id = %s and user_id = %s", (course_id, me))).fetchone()
    if my_status is None:
        exists = await (await conn.execute("select 1 from public.courses where id = %s", (course_id,))).fetchone()
        raise HTTPException(status.HTTP_403_FORBIDDEN if exists else status.HTTP_404_NOT_FOUND,
                            "Join this course to see its pulse" if exists else "Course not found")
    async with conn.cursor(row_factory=dict_row) as cur:
        await cur.execute(
            """select u.interests, u.goals from public.course_members m join public.users u on u.id = m.user_id
                where m.course_id = %s and m.status = %s""", (course_id, my_status[0]))
        profiles = await cur.fetchall()
        await cur.execute("select count(*) as n from public.connections where course_id = %s and status = 'accepted'",
                          (course_id,))
        connections = (await cur.fetchone())["n"]
    complete = [(p["interests"], p["goals"]) for p in profiles if p["interests"] and p["goals"]]
    themes = class_pulse(complete, MIN_GROUP)
    return Pulse(members=len(profiles), with_profiles=len(complete), connections=connections,
                 interests=themes["interests"], goals=themes["goals"])


class PulsePerson(BaseModel):
    user_id: UUID
    full_name: str | None
    major: str | None
    avatar_color: str | None
    avatar_badge: str | None
    is_demo: bool
    is_me: bool
    connection: Literal["none", "pending_out", "pending_in", "connected"]
    connection_id: UUID | None = None
    email: str | None = None  # only once you're connected


@router.get("/courses/{course_id}/pulse/people", response_model=list[PulsePerson])
async def pulse_people(course_id: UUID, kind: Literal["interests", "goals"], label: str = Query(max_length=60),
                       me: str = Depends(get_current_user_id),
                       conn: AsyncConnection = Depends(get_conn)) -> list[PulsePerson]:
    """Who's behind one pulse theme ("who's into research?"). Same people and fields classmates
    already see on profiles: members of your cohort only, and only for themes the pulse shows."""
    my_status = await (await conn.execute(
        "select status from public.course_members where course_id = %s and user_id = %s", (course_id, me))).fetchone()
    if my_status is None:
        exists = await (await conn.execute("select 1 from public.courses where id = %s", (course_id,))).fetchone()
        raise HTTPException(status.HTTP_403_FORBIDDEN if exists else status.HTTP_404_NOT_FOUND,
                            "Join this course to see its pulse" if exists else "Course not found")
    async with conn.cursor(row_factory=dict_row) as cur:
        await cur.execute(
            """select u.id as user_id, u.full_name, u.major, u.avatar_color, u.avatar_badge, u.is_demo,
                      u.interests, u.goals, u.email, u.id = %(me)s as is_me,
                      x.id as link_id, x.status as link, x.requester_id = %(me)s as i_asked
                 from public.course_members m join public.users u on u.id = m.user_id
                 left join public.connections x
                   on least(x.requester_id, x.addressee_id) = least(u.id, %(me)s::uuid)
                  and greatest(x.requester_id, x.addressee_id) = greatest(u.id, %(me)s::uuid)
                where m.course_id = %(c)s and m.status = %(s)s and u.interests is not null and u.goals is not null""",
            {"me": me, "c": course_id, "s": my_status[0]})
        rows = await cur.fetchall()
    people = [r for r in rows if has_theme(r[kind], kind, label)]
    if len(people) < MIN_GROUP:  # the pulse doesn't show this theme, so neither do we
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such theme in this class")
    people.sort(key=lambda r: (r["is_me"], r["link"] != "accepted", (r["full_name"] or "").lower()))
    return [_pulse_person(r) for r in people]


def _pulse_person(r: dict) -> PulsePerson:
    link, state = r["link"], "none"
    if link == "accepted":
        state = "connected"
    elif link == "pending" or (link == "declined" and r["i_asked"]):
        # A request I sent that they declined still reads as pending (silent declines);
        # one I declined doesn't follow them around.
        state = "pending_out" if r["i_asked"] else "pending_in"
    return PulsePerson(
        **{k: r[k] for k in ("user_id", "full_name", "major", "avatar_color", "avatar_badge", "is_demo", "is_me")},
        connection=state, connection_id=r["link_id"] if state != "none" else None,
        email=r["email"] if state == "connected" else None)


class CourseImpact(BaseModel):
    code: str
    members: int
    connections: int


class Impact(BaseModel):
    scope: Literal["live", "simulation"] = "live"
    students: int
    profiles_complete: int
    demo_students: int
    courses_in_use: int
    requests_sent: int
    connections: int
    acceptance_rate: float | None
    outlived_semester: int  # connections whose course has ended for both students
    cross_course: int  # connected pairs who share more than one course
    top_courses: list[CourseImpact]


# Who counts: real students (live), or only the simulated cohort (app/demo_sim.py). Never mixed.
_WHO = {"live": "not {u}.is_demo", "simulation": "{u}.email like %(sim)s"}


@router.get("/admin/impact", response_model=Impact)
async def impact(scope: Literal["live", "simulation"] = "live", _: str = Depends(require_admin),
                 conn: AsyncConnection = Depends(get_conn)) -> Impact:
    """Traction numbers for the pitch. Admins only (ADMIN_EMAILS).
    live: real students only (demo students, their memberships and any connection involving one
    are left out). simulation: only the labeled simulated cohort, to test the dashboard at scale."""
    who = lambda u: _WHO[scope].format(u=u)  # noqa: E731
    p = {"sim": SIM_EMAIL_LIKE}
    async with conn.cursor(row_factory=dict_row) as cur:
        await cur.execute(
            f"""select count(*) filter (where {who('u')}) as students,
                       count(*) filter (where {who('u')} and u.interests is not null and u.goals is not null) as profiles_complete,
                       count(*) filter (where u.is_demo and u.email not like %(sim)s) as demo_students
                  from public.users u""", p)
        users = await cur.fetchone()
        await cur.execute(
            f"""select count(distinct m.course_id) as n from public.course_members m
                  join public.users u on u.id = m.user_id and {who('u')}""", p)
        courses = (await cur.fetchone())["n"]
        await cur.execute(
            f"""select count(*) as sent,
                       count(*) filter (where status = 'accepted') as accepted,
                       count(*) filter (where status <> 'pending') as answered,
                       count(*) filter (where status = 'accepted' and exists (
                           select 1 from public.course_members a, public.course_members b
                            where a.course_id = c.course_id and a.user_id = c.requester_id and a.status = 'alumni'
                              and b.course_id = c.course_id and b.user_id = c.addressee_id and b.status = 'alumni'
                       )) as outlived,
                       count(*) filter (where status = 'accepted' and (
                           select count(*) from public.course_members a join public.course_members b
                               on b.course_id = a.course_id and b.user_id = c.addressee_id
                            where a.user_id = c.requester_id) > 1) as cross_course
                  from public.connections c
                  join public.users r on r.id = c.requester_id and {who('r')}
                  join public.users a on a.id = c.addressee_id and {who('a')}""", p)
        c = await cur.fetchone()
        await cur.execute(
            f"""select co.code, count(distinct m.user_id) as members,
                       (select count(*) from public.connections x
                          join public.users r on r.id = x.requester_id and {who('r')}
                          join public.users a on a.id = x.addressee_id and {who('a')}
                         where x.course_id = co.id and x.status = 'accepted') as connections
                  from public.courses co join public.course_members m on m.course_id = co.id
                  join public.users u on u.id = m.user_id and {who('u')}
                 group by co.id, co.code order by connections desc, members desc, co.code limit 6""", p)
        top = await cur.fetchall()
    return Impact(
        scope=scope,
        students=users["students"], profiles_complete=users["profiles_complete"], demo_students=users["demo_students"],
        courses_in_use=courses, requests_sent=c["sent"], connections=c["accepted"],
        acceptance_rate=(c["accepted"] / c["answered"]) if c["answered"] else None,
        outlived_semester=c["outlived"], cross_course=c["cross_course"],
        top_courses=[CourseImpact(**t) for t in top],
    )
