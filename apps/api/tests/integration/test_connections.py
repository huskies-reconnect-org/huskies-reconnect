import math

import pytest

from app.config import get_settings
from app.embeddings import EMBED_DIM, to_pgvector
from app.routers import connections as conn_router


def vec(*w):
    v = list(w) + [0.0] * (EMBED_DIM - len(w))
    n = math.sqrt(sum(x * x for x in v))
    return to_pgvector([x / n for x in v])


@pytest.fixture(autouse=True)
def _reset_rate_limit():
    conn_router._recent.clear()


@pytest.fixture
def courses(db):
    ids = dict(db.execute("select code, id::text from public.courses where code in ('CS5100', 'CS6120', 'CS5200')").fetchall())
    return ids


@pytest.fixture
def student(db, make_user):
    def _make(name, *course_ids, interests="NLP, robotics", goals="Find a study group", status="active", demo=False):
        uid = make_user(name)
        db.execute(
            """update public.users set full_name = %s, major = 'CS', interests = %s, goals = %s, is_demo = %s,
                      embedding = %s::extensions.vector, embedding_model = 'test#ig1' where id = %s""",
            (name, interests, goals, demo, vec(1, 0.05), uid))
        for c in course_ids:
            db.execute("insert into public.course_members (user_id, course_id, status) values (%s, %s, %s)", (uid, c, status))
        return uid
    return _make


def connect(client, course, them, message=None):
    return client.post(f"/courses/{course}/matches/{them}/connect", json={"message": message})


def test_request_accept_reveals_contact(client, student, courses, db):
    c = courses["CS5100"]
    alice, bob = student("Alice Chen", c), student("Bob Lee", c)

    client.login(alice)
    r = connect(client, c, bob, "Hi Bob! Want to study for the midterm?")
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "pending" and r.json()["direction"] == "outgoing"
    assert r.json()["person"]["email"] is None
    m = client.get(f"/courses/{c}/matches").json()[0]
    assert m["connection"] == "pending_out"

    client.login(bob)
    assert client.get("/connections/summary").json() == {"incoming": 1, "connected": 0}
    pack = client.get("/connections").json()
    assert len(pack["incoming"]) == 1 and pack["incoming"][0]["message"].startswith("Hi Bob")
    assert client.get(f"/courses/{c}/matches").json()[0]["connection"] == "pending_in"

    cid = pack["incoming"][0]["id"]
    r = client.post(f"/connections/{cid}/accept")
    assert r.status_code == 200 and r.json()["status"] == "connected"
    assert r.json()["person"]["email"].lower().startswith("alice")
    assert client.post(f"/connections/{cid}/accept").status_code == 409

    client.login(alice)
    pack = client.get("/connections").json()
    assert len(pack["connected"]) == 1 and pack["connected"][0]["person"]["email"].lower().startswith("bob")
    assert "robotics" in pack["connected"][0]["shared"]
    assert client.get(f"/courses/{c}/matches").json()[0]["connection"] == "connected"


def test_decline_is_silent(client, student, courses):
    c = courses["CS5100"]
    alice, bob = student("Alice", c), student("Bob", c)
    client.login(alice)
    cid = connect(client, c, bob).json()["id"]
    client.login(bob)
    assert client.post(f"/connections/{cid}/decline").status_code == 204
    assert client.get("/connections").json()["incoming"] == []
    assert client.get(f"/courses/{c}/matches").json()[0]["connection"] == "none"
    client.login(alice)
    # Alice still sees "pending": she isn't told she was declined.
    assert client.get("/connections").json()["outgoing"][0]["status"] == "pending"
    assert connect(client, c, bob).json()["status"] == "pending"


def test_reaching_out_after_declining_starts_fresh(client, student, courses):
    c = courses["CS5100"]
    alice, bob = student("Alice", c), student("Bob", c)
    client.login(alice)
    cid = connect(client, c, bob).json()["id"]
    client.login(bob)
    client.post(f"/connections/{cid}/decline")
    r = connect(client, c, alice, "Changed my mind, want to study?")
    assert r.json()["direction"] == "outgoing" and r.json()["status"] == "pending"
    client.login(alice)
    assert len(client.get("/connections").json()["incoming"]) == 1


def test_mutual_request_connects(client, student, courses):
    c = courses["CS5100"]
    alice, bob = student("Alice", c), student("Bob", c)
    client.login(alice)
    connect(client, c, bob)
    client.login(bob)
    assert connect(client, c, alice).json()["status"] == "connected"


def test_demo_students_accept_immediately(client, student, courses):
    c = courses["CS5100"]
    me, maya = student("Me", c), student("Maya Patel", c, demo=True)
    client.login(me)
    r = connect(client, c, maya).json()
    assert r["status"] == "connected" and r["person"]["is_demo"] is True


def test_requests_are_idempotent(client, student, courses, db):
    c = courses["CS5100"]
    alice, bob = student("Alice", c), student("Bob", c)
    client.login(alice)
    first, second = connect(client, c, bob).json(), connect(client, c, bob).json()
    assert first["id"] == second["id"]
    assert db.execute("select count(*) from public.connections").fetchone()[0] == 1


def test_guards(client, student, courses):
    c, other = courses["CS5100"], courses["CS5200"]
    alice, bob, carol = student("Alice", c), student("Bob", c), student("Carol", other)
    alumni = student("Dana", c, status="alumni")
    client.login(alice)
    assert connect(client, c, alice).status_code == 422
    assert connect(client, c, carol).status_code == 404  # not in this course
    assert connect(client, c, alumni).status_code == 404  # different cohort
    assert connect(client, other, bob).status_code == 403  # I'm not in that course
    r = connect(client, c, bob, "email me at alice@gmail.com")
    assert r.status_code == 422 and "email" in r.json()["detail"].lower()
    client.login(bob)
    assert client.post("/connections/00000000-0000-0000-0000-000000000000/accept").status_code == 404


def test_only_the_addressee_can_answer(client, student, courses):
    c = courses["CS5100"]
    alice, bob = student("Alice", c), student("Bob", c)
    client.login(alice)
    cid = connect(client, c, bob).json()["id"]
    assert client.post(f"/connections/{cid}/accept").status_code == 404


def test_rate_limit(client, student, courses, monkeypatch):
    monkeypatch.setattr(conn_router, "_RATE_LIMIT", 2)
    c = courses["CS5100"]
    me = student("Me", c)
    others = [student(f"S{i}", c) for i in range(3)]
    client.login(me)
    assert [connect(client, c, o).status_code for o in others] == [200, 200, 429]


def test_nudges_after_semester_end_and_shared_course(client, student, courses, db):
    c, nlp = courses["CS5100"], courses["CS6120"]
    alice, bob = student("Alice", c, nlp), student("Bob Lee", c, nlp)
    client.login(alice)
    cid = connect(client, c, bob).json()["id"]
    client.login(bob)
    client.post(f"/connections/{cid}/accept")
    client.login(alice)
    nudges = client.get("/connections").json()["nudges"]
    assert [n["kind"] for n in nudges] == ["shared_course"] and "CS6120" in nudges[0]["text"]
    db.execute("update public.course_members set status = 'alumni' where course_id = %s", (c,))
    pack = client.get("/connections").json()
    assert pack["connected"][0]["course"]["my_membership"] == "alumni"
    kinds = [n["kind"] for n in pack["nudges"]]
    assert kinds == ["catch_up"] and "Catch up with Bob" in pack["nudges"][0]["text"]  # one nudge per person


def test_pulse_is_members_only_and_anonymized(client, student, courses):
    c = courses["CS5100"]
    me = student("Me", c, interests="NLP, robotics", goals="study group")
    student("A", c, interests="language models", goals="study group")
    student("B", c, interests="accounting", goals="co-op")
    outsider = student("Out", courses["CS5200"])
    client.login(me)
    p = client.get(f"/courses/{c}/pulse").json()
    assert p["members"] == 3 and p["with_profiles"] == 3
    assert p["interests"] == [{"label": "NLP & LLMs", "count": 2}]  # robotics (1) and accounting stay hidden
    assert p["goals"] == [{"label": "a study group", "count": 2}]
    client.login(outsider)
    assert client.get(f"/courses/{c}/pulse").status_code == 403


def test_impact_admin_only(client, student, courses, db, monkeypatch):
    c = courses["CS5100"]
    alice, bob = student("Alice", c), student("Bob", c)
    maya = student("Maya", c, demo=True)
    client.login(alice)
    cid = connect(client, c, bob).json()["id"]
    client.login(bob)
    client.post(f"/connections/{cid}/accept")
    connect(client, c, maya)  # demo student: accepted instantly, but never counted as traction
    assert client.get("/admin/impact").status_code == 403
    email = db.execute("select email from public.users where id = %s", (bob,)).fetchone()[0]
    monkeypatch.setattr(get_settings(), "admin_emails", email)
    db.execute("update public.course_members set status = 'alumni' where course_id = %s", (c,))
    i = client.get("/admin/impact").json()
    assert i["students"] == 2 and i["demo_students"] == 1
    assert i["requests_sent"] == 1 and i["connections"] == 1 and i["acceptance_rate"] == 1.0
    assert i["outlived_semester"] == 1
    assert i["top_courses"][0] == {"code": "CS5100", "members": 2, "connections": 1}


def test_pulse_people_shows_who_is_behind_a_theme(client, student, courses, make_user):
    c = courses["CS5100"]
    me = student("Me", c, interests="NLP, robotics", goals="study group")
    a = student("Ann", c, interests="language models", goals="research")
    student("Ben", c, interests="robotics", goals="co-op")
    student("Cal", c, interests="accounting", goals="study group")
    client.login(me)
    assert connect(client, c, a).status_code == 200
    client.login(a)
    pack = client.get("/connections").json()
    client.post(f"/connections/{pack['incoming'][0]['id']}/accept")

    client.login(me)
    url = f"/courses/{c}/pulse/people"
    nlp = client.get(url, params={"kind": "interests", "label": "NLP & LLMs"}).json()
    assert [(p["full_name"], p["connection"], p["is_me"]) for p in nlp] == [("Ann", "connected", False), ("Me", "none", True)]
    assert nlp[0]["email"] and nlp[1]["email"] is None  # contact details only once connected
    assert "interests" not in nlp[0]
    cal = [p for p in client.get(url, params={"kind": "goals", "label": "a study group"}).json() if not p["is_me"]][0]
    assert cal["full_name"] == "Cal" and cal["connection"] == "none" and cal["email"] is None
    connect(client, c, cal["user_id"], "Want to study together?")
    cal = client.get(url, params={"kind": "goals", "label": "a study group"}).json()[0]
    assert cal["connection"] == "pending_out" and cal["email"] is None
    client.login(cal["user_id"])
    me_row = [p for p in client.get(url, params={"kind": "goals", "label": "a study group"}).json() if not p["is_me"]][0]
    assert me_row["connection"] == "pending_in" and me_row["connection_id"]
    client.login(me)
    # A theme the pulse hides (fewer than 2 students) stays hidden here too.
    assert client.get(url, params={"kind": "goals", "label": "research"}).status_code == 404
    assert client.get(url, params={"kind": "interests", "label": "Games"}).status_code == 404
    client.login(make_user("outsider"))
    assert client.get(url, params={"kind": "interests", "label": "NLP & LLMs"}).status_code == 403
