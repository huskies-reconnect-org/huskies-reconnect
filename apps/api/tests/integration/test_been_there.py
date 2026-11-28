import pytest

from app.config import get_settings
from app.icebreakers import get_generator
from app.main import app
from app.routers import connections as conn_router
from app.routers import icebreakers as ib_router

QUESTION = ("Hi Rohan! I'm taking CS5100 this semester and I'm into NLP too. "
            "What helped you most with the search project? Happy to keep it to a quick chat.")


class FakeGenerator:
    model = "fake-gen"

    def __init__(self):
        self.asks = []

    async def draft(self, sender, classmate, course, reconnecting=False, ask=None):
        self.asks.append((classmate.full_name, course, ask))
        return QUESTION


@pytest.fixture(autouse=True)
def _reset_limits():
    conn_router._recent.clear()
    ib_router._recent.clear()


@pytest.fixture
def past(db):
    """An earlier CS5100 offering (Fall 2025), removed afterwards."""
    cid = db.execute(
        """insert into public.courses (code, title, term, ends_on)
           values ('CS5100', 'Foundations of Artificial Intelligence', '2025FA', '2025-12-12') returning id::text"""
    ).fetchone()[0]
    yield cid
    db.execute("delete from public.courses where id = %s", (cid,))


@pytest.fixture
def setup(db, make_user, past):
    current = db.execute("select id::text from public.courses where code = 'CS5100' and term = '2026FA'").fetchone()[0]

    def person(name, course, status="active", helps=False, note=None, demo=False,
               interests="NLP, robotics", goals="Find a study group"):
        uid = make_user(name)
        db.execute("""update public.users set full_name = %s, major = 'MS CS', interests = %s, goals = %s, is_demo = %s
                       where id = %s""", (name, interests, goals, demo, uid))
        db.execute("""insert into public.course_members (user_id, course_id, status, open_to_help, help_note)
                      values (%s, %s, %s, %s, %s)""", (uid, course, status, helps, note))
        return uid

    me = person("Poornima T", current)
    rohan = person("Rohan Mehta", past, "alumni", True, "The search project and picking electives", interests="NLP, LLMs")
    shy = person("Not Opted In", past, "alumni", False)
    demo = person("Grace Demo", past, "alumni", True, None, demo=True)
    return {"current": current, "past": past, "me": me, "rohan": rohan, "shy": shy, "demo": demo}


def test_lists_only_opted_in_alumni_of_earlier_offerings(client, setup):
    client.login(setup["me"])
    r = client.get(f"/courses/{setup['current']}/been-there")
    assert r.status_code == 200, r.text
    people = {h["full_name"]: h for h in r.json()}
    assert set(people) == {"Rohan Mehta", "Grace Demo"}  # not the one who didn't opt in
    rohan = people["Rohan Mehta"]
    assert rohan["took"] == "Fall 2025" and rohan["help_note"].startswith("The search project")
    assert rohan["connection"] == "none" and "NLP" in rohan["shared"]
    assert "email" not in rohan


def test_members_only(client, setup, make_user):
    client.login(make_user("outsider"))
    assert client.get(f"/courses/{setup['current']}/been-there").status_code == 403


def test_alumni_see_no_one_from_their_own_or_later_offerings(client, setup):
    client.login(setup["rohan"])  # took the earlier offering: nobody has "been there" before them
    assert client.get(f"/courses/{setup['past']}/been-there").json() == []


def test_ask_sends_a_consent_request(client, setup):
    c, rohan = setup["current"], setup["rohan"]
    client.login(setup["me"])
    r = client.post(f"/courses/{c}/been-there/{rohan}/ask", json={"message": "Email me at me@northeastern.edu"})
    assert r.status_code == 422
    r = client.post(f"/courses/{c}/been-there/{rohan}/ask", json={"message": QUESTION})
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "pending" and r.json()["person"]["email"] is None
    assert r.json()["course"]["code"] == "CS5100"
    states = {h["full_name"]: h["connection"] for h in client.get(f"/courses/{c}/been-there").json()}
    assert states == {"Rohan Mehta": "pending_out", "Grace Demo": "none"}

    client.login(rohan)
    incoming = client.get("/connections").json()["incoming"]
    assert len(incoming) == 1 and incoming[0]["message"] == QUESTION


def test_ask_demo_helper_accepts_and_non_helpers_404(client, setup):
    c = setup["current"]
    client.login(setup["me"])
    r = client.post(f"/courses/{c}/been-there/{setup['demo']}/ask", json={"message": "Hi Grace! Any tips for CS5100?"})
    assert r.json()["status"] == "connected"
    r = client.post(f"/courses/{c}/been-there/{setup['shy']}/ask", json={"message": "Hi!"})
    assert r.status_code == 404


def test_draft_uses_ask_mode(client, setup):
    g = FakeGenerator()
    app.dependency_overrides[get_generator] = lambda: g
    client.login(setup["me"])
    r = client.post(f"/courses/{setup['current']}/been-there/{setup['rohan']}/draft")
    assert r.status_code == 200 and r.json() == {"status": "ok", "message": QUESTION, "model": "fake-gen"}
    name, course, ask = g.asks[0]
    assert name == "Rohan Mehta" and course.startswith("CS5100")
    assert ask.term == "Fall 2025" and ask.note.startswith("The search project")
    assert client.post(f"/courses/{setup['current']}/been-there/{setup['shy']}/draft").status_code == 404


def test_superseded_offering_hidden_from_catalog_and_closed_to_join(client, setup):
    client.login(setup["me"])
    listed = [(c["code"], c["term"]) for c in client.get("/courses").json()]
    assert ("CS5100", "2025FA") not in listed and ("CS5100", "2026FA") in listed
    assert client.post(f"/courses/{setup['past']}/join").status_code == 409
    client.login(setup["rohan"])  # still sees the offering they took
    assert ("CS5100", "2025FA") in [(c["code"], c["term"]) for c in client.get("/courses").json()]


def test_opt_in_only_after_the_course_ends(client, setup, db, monkeypatch):
    c, me = setup["current"], setup["me"]
    client.login(me)
    r = client.put(f"/courses/{c}/help", json={"open_to_help": True})
    assert r.status_code == 409

    email = db.execute("select email from public.users where id = %s", (me,)).fetchone()[0]
    monkeypatch.setattr(get_settings(), "admin_emails", email)
    assert client.post(f"/courses/{c}/semester", json={"action": "end"}).status_code == 200

    assert client.put(f"/courses/{c}/help", json={"open_to_help": True, "help_note": "Call 617-555-0100"}).status_code == 422
    r = client.put(f"/courses/{c}/help", json={"open_to_help": True, "help_note": "  The midterm  "})
    assert r.status_code == 200 and r.json()["open_to_help"] is True and r.json()["help_note"] == "The midterm"
    r = client.put(f"/courses/{c}/help", json={"open_to_help": False, "help_note": "ignored"})
    assert r.json()["open_to_help"] is False and r.json()["help_note"] is None

    client.put(f"/courses/{c}/help", json={"open_to_help": True, "help_note": "The midterm"})
    client.post(f"/courses/{c}/semester", json={"action": "reset"})  # undo withdraws the offer
    row = db.execute("select open_to_help, help_note from public.course_members where course_id = %s and user_id = %s",
                     (c, me)).fetchone()
    assert row == (False, None)
