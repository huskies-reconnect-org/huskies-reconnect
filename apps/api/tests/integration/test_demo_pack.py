import asyncio

from psycopg import AsyncConnection

from app import demo_pack, demo_seed


def _reset(url, email, **kw):
    async def go():
        async with await AsyncConnection.connect(url) as conn:
            me, first = await demo_pack.presenter(conn, email)
            out = await demo_pack.reset(conn, me, first, **kw)
            await conn.commit()
            return out
    return asyncio.run(go())


def _setup(migrated_db, db, embedder, make_user, client):
    asyncio.run(_seed(migrated_db, embedder))
    me = make_user("Poornima")
    client.login(me)
    assert client.put("/me/profile", json={"full_name": "Poornima T", "major": "MS Computer Science",
                                           "interests": "NLP, LLMs", "goals": "study group"}).status_code == 200
    ids = dict(db.execute("select code, id from public.courses where term = '2026FA'").fetchall())
    for code, status in (("CS5100", "active"), ("CS6120", "active"), ("CS5200", "alumni")):
        db.execute("insert into public.course_members (user_id, course_id, status) values (%s, %s, %s)",
                   (me, ids[code], status))
    email = db.execute("select email from public.users where id = %s", (me,)).fetchone()[0]
    return me, email


async def _seed(url, embedder):
    async with await AsyncConnection.connect(url) as conn:
        await demo_seed.seed(conn, embedder)


def test_baseline_pack(migrated_db, db, embedder, make_user, client):
    me, email = _setup(migrated_db, db, embedder, make_user, client)
    assert _reset(migrated_db, email) == (0, len(demo_pack.BASELINE))

    client.login(me)
    pack = client.get("/connections").json()
    names = sorted(c["person"]["full_name"] for c in pack["connected"])
    assert names == ["Daniel Okafor", "Ethan Liu", "Jordan Kim", "Priya Raman"]
    assert all(c["person"]["is_demo"] for c in pack["connected"])
    assert [c["person"]["full_name"] for c in pack["incoming"]] == ["Aisha Hassan", "Sofia Ramirez", "Lucas Moreau"]
    assert pack["incoming"][0]["message"].startswith("Hi Poornima!")
    assert [n["text"] for n in pack["nudges"]] == [
        "CS5200 has ended. Catch up with Jordan?",
        "CS5200 has ended. Catch up with Priya?",
        "You and Daniel are both in CS6120 now.",
    ]
    assert client.get("/connections/summary").json() == {"incoming": 3, "connected": 4}

    # Maya is untouched, so the live "Send to Maya" step still works.
    cs5100 = db.execute("select id::text from public.courses where code = 'CS5100' and term = '2026FA'").fetchone()[0]
    from app.config import get_settings
    get_settings().match_min_similarity, old = -1.0, get_settings().match_min_similarity
    try:
        maya = next(m for m in client.get(f"/courses/{cs5100}/matches?limit=20").json() if m["full_name"] == "Maya Patel")
    finally:
        get_settings().match_min_similarity = old
    assert maya["connection"] == "none"


def test_reset_restores_baseline_and_spares_real_students(migrated_db, db, embedder, make_user, client):
    me, email = _setup(migrated_db, db, embedder, make_user, client)
    _reset(migrated_db, email)
    friend = make_user("friend")
    cs5100 = db.execute("select id from public.courses where code = 'CS5100' and term = '2026FA'").fetchone()[0]
    db.execute("insert into public.connections (requester_id, addressee_id, course_id, status) values (%s, %s, %s, 'accepted')",
               (friend, me, cs5100))
    maya = next(s.id for s in demo_seed.STUDENTS if s.slug == "maya.patel")
    db.execute("insert into public.connections (requester_id, addressee_id, course_id, status) values (%s, %s, %s, 'accepted')",
               (me, maya, cs5100))  # the live demo step

    assert _reset(migrated_db, email) == (len(demo_pack.BASELINE) + 1, len(demo_pack.BASELINE))
    others = {r[0] for r in db.execute(
        "select case when requester_id = %(me)s then addressee_id else requester_id end::text from public.connections where %(me)s in (requester_id, addressee_id)",
        {"me": me}).fetchall()}
    assert friend in others and maya not in others

    assert _reset(migrated_db, email, empty=True) == (len(demo_pack.BASELINE), 0)
    assert db.execute("select count(*) from public.connections").fetchone()[0] == 1  # only the real one
