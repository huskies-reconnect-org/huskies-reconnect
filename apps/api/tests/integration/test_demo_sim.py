import asyncio

from psycopg import AsyncConnection

from app import demo_sim
from app.config import get_settings


def _seed(url):
    async def go():
        async with await AsyncConnection.connect(url) as conn:
            return await demo_sim.seed(conn)
    return asyncio.run(go())


def test_simulated_cohort_is_separate_from_live_numbers(migrated_db, db, client, make_user, monkeypatch):
    admin = make_user("admin")
    fall = db.execute("select id from public.courses where code = 'CS5100' and term = '2026FA'").fetchone()[0]
    db.execute("insert into public.course_members (user_id, course_id) values (%s, %s)", (admin, fall))
    counts = _seed(migrated_db)
    assert counts == _seed(migrated_db)  # idempotent: refresh replaces, never duplicates
    students, conns = demo_sim.build()
    assert counts["students"] == len(students) and counts["requests"] == len(conns)

    email = db.execute("select email from public.users where id = %s", (admin,)).fetchone()[0]
    monkeypatch.setattr(get_settings(), "admin_emails", email)
    client.login(admin)
    live = client.get("/admin/impact").json()
    assert live["scope"] == "live" and live["students"] == 1 and live["requests_sent"] == 0
    sim = client.get("/admin/impact", params={"scope": "simulation"}).json()
    accepted = sum(c.status == "accepted" for c in conns)
    answered = sum(c.status != "pending" for c in conns)
    assert sim["scope"] == "simulation" and sim["students"] == len(students)
    assert sim["requests_sent"] == len(conns) and sim["connections"] == accepted
    assert abs(sim["acceptance_rate"] - accepted / answered) < 1e-9
    assert sim["outlived_semester"] == accepted  # every Spring 2026 course has ended
    assert sim["courses_in_use"] == len(demo_sim.SIM_CODES) and sim["top_courses"]

    # Invisible to students: not in Fall member counts, not in the catalog, not helpers.
    cs5100 = next(c for c in client.get("/courses").json() if c["code"] == "CS5100")
    assert cs5100["term"] == "2026FA" and cs5100["member_count"] == 1
    assert all(c["term"] == "2026FA" for c in client.get("/courses").json())
    assert client.get(f"/courses/{fall}/been-there").json() == []

    asyncio.run(_remove(migrated_db))
    assert db.execute("select count(*) from public.users where email like 'sim.%%'").fetchone()[0] == 0


async def _remove(url):
    async with await AsyncConnection.connect(url) as conn:
        await demo_sim.remove(conn)
