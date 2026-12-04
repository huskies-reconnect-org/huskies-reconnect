"""Go / no-go check to run ~10 minutes before presenting. Read-only, no Gemini quota.

    python scripts/predemo_check.py --presenter you@northeastern.edu

Wakes the Render API (free tier sleeps after ~15 idle minutes) and checks the live
site, CORS, the demo data and the presenter's account in the demo course.
"""
import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import httpx  # noqa: E402
import psycopg  # noqa: E402

from app import demo_pack, demo_seed, demo_sim  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.embeddings import embedding_tag  # noqa: E402

API = "https://huskies-reconnect-api.onrender.com"
WEB = "https://huskies-reconnect.vercel.app"
DEMO_COURSE = "CS5100"

problems: list[str] = []


def check(ok: bool, label: str, fix: str = "") -> None:
    print(f"  {'OK  ' if ok else 'FAIL'}  {label}")
    if not ok:
        problems.append(f"{label}" + (f" -> {fix}" if fix else ""))


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--presenter", help="presenter's NU email (checks their profile and matches)")
    p.add_argument("--api", default=API, help=f"API base URL to check (default {API}; e.g. the AWS Lightsail URL)")
    args = p.parse_args()
    api = args.api.rstrip("/")
    s = get_settings()

    print("Services")
    t = time.monotonic()
    try:
        r = httpx.get(f"{api}/health", timeout=120)
        took = time.monotonic() - t
        check(r.status_code == 200, f"API awake at {api} ({took:.1f}s{', was asleep' if took > 5 else ''})",
              "wait a minute and rerun")
        ready = httpx.get(f"{api}/health/ready", timeout=30).json()
        check(ready.get("status") == "ok", f"API ready: {ready.get('checks')}", "check Render env vars / logs")
    except httpx.HTTPError as e:
        check(False, f"API reachable at {api} ({type(e).__name__})", "check the Render dashboard")
    try:
        r = httpx.get(f"{WEB}/login", timeout=30)
        # "Northeastern email" is the login form's field label; it survives restyles of the headline.
        check(r.status_code == 200 and "Northeastern email" in r.text, "Vercel login page loads")
        r = httpx.options(f"{api}/me", timeout=30, headers={
            "Origin": WEB, "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "authorization"})
        check(r.status_code == 200 and r.headers.get("access-control-allow-origin") == WEB,
              "CORS allows the Vercel site", "Render CORS_ORIGINS must include the Vercel URL")
    except httpx.HTTPError as e:
        check(False, f"Vercel reachable ({type(e).__name__})")

    print("\nDemo data")
    tag = embedding_tag(s.gemini_embed_model)
    with psycopg.connect(s.database_url, connect_timeout=15) as c:
        course_id = c.execute("select id from public.courses where code = %s and term = '2026FA'",
                              (DEMO_COURSE,)).fetchone()[0]
        # Showcase demo students only; the simulated cohort (sim.NNN@) is checked separately.
        n, current = c.execute(
            """select count(*), count(*) filter (where embedding_model = %s) from public.users
                where is_demo and email not like %s""",
            (tag, demo_sim.SIM_EMAIL_LIKE)).fetchone()
        check(n == len(demo_seed.STUDENTS) and current == n, f"{n} demo students, {current} with current embeddings",
              "python scripts/seed_demo.py --yes")
        sims = c.execute("select count(*) from public.users where email like %s", (demo_sim.SIM_EMAIL_LIKE,)).fetchone()[0]
        check(sims == demo_sim.N_STUDENTS, f"simulated cohort for Impact: {sims} students (want {demo_sim.N_STUDENTS})",
              "python scripts/seed_sim.py --yes")
        statuses = dict(c.execute("select status, count(*) from public.course_members where course_id = %s group by 1",
                                  (course_id,)).fetchall())
        check(set(statuses) == {"active"}, f"{DEMO_COURSE} is mid-semester (statuses: {statuses})",
              "a previous run left it ended: press 'Undo semester end' on the course page")
        helpers = c.execute(
            """select count(distinct h.user_id) from public.courses cur
                 join public.courses past on past.code = cur.code and past.ends_on < cur.ends_on
                 join public.course_members h on h.course_id = past.id and h.status = 'alumni' and h.open_to_help
                where cur.id = %s""", (course_id,)).fetchone()[0]
        check(helpers >= 2, f"Been there in {DEMO_COURSE}: {helpers} helpers (want 2+)",
              "python scripts/seed_demo.py --yes")

        if not args.presenter:
            print("\nPresenter: skipped (pass --presenter you@northeastern.edu)")
        else:
            print("\nPresenter")
            row = c.execute(
                """select u.id, u.embedding_model, u.interests is not null and u.goals is not null,
                          m.status
                     from public.users u
                     left join public.course_members m on m.user_id = u.id and m.course_id = %s
                    where lower(u.email) = lower(%s)""", (course_id, args.presenter)).fetchone()
            check(row is not None, "presenter account exists", "sign in once on the live site")
            if row:
                uid, model, has_profile, status = row
                check(has_profile, "presenter profile has interests and goals", "fill in /profile")
                check(model == tag, "presenter embedding is current", "re-save /profile")
                check(status is not None, f"presenter is in {DEMO_COURSE}", f"join {DEMO_COURSE} on /courses")
                n_matches = c.execute(
                    """select count(*) from public.course_members m join public.users u on u.id = m.user_id,
                              public.users me
                        where me.id = %(me)s and m.course_id = %(course)s and u.id <> me.id
                          and m.status = %(status)s and u.embedding_model = me.embedding_model
                          and 1 - (u.embedding OPERATOR(extensions.<=>) me.embedding) >= %(min)s""",
                    {"me": uid, "course": course_id, "status": status or "active",
                     "min": s.match_min_similarity}).fetchone()[0]
                check(n_matches >= 2, f"presenter has {n_matches} matches in {DEMO_COURSE} (want 2+)",
                      "make interests/goals more specific to AI/ML topics in /profile")
                pairs = dict(c.execute(
                    """select d.email, x.status from public.connections x join public.users d on d.is_demo
                          and d.id = case when x.requester_id = %(me)s then x.addressee_id else x.requester_id end
                        where %(me)s in (x.requester_id, x.addressee_id)""", {"me": uid}).fetchall())
                reset = f"python scripts/reset_demo_connections.py --presenter {args.presenter} --yes"
                maya = next(st.email for st in demo_seed.STUDENTS if st.slug == demo_pack.LIVE_DEMO_SLUG)
                check(maya not in pairs, "Maya is not connected yet, so 'Send to Maya' works", reset)
                want = {st.email: ("accepted" if b.accepted else "pending")
                        for b in demo_pack.BASELINE for st in demo_seed.STUDENTS if st.slug == b.slug}
                n = lambda d, v: sum(x == v for x in d.values())  # noqa: E731
                check(pairs == want, f"starting pack in place ({n(pairs, 'accepted')} connected, "
                      f"{n(pairs, 'pending')} waiting; want {n(want, 'accepted')} and {n(want, 'pending')})", reset)
                past = c.execute(
                    """select m.status from public.course_members m join public.courses co on co.id = m.course_id
                        where m.user_id = %s and co.code = 'CS5200' and co.term = %s""",
                    (uid, demo_pack.TERM)).fetchone()
                check(past is not None and past[0] == "alumni",
                      "presenter is in the CS5200 alumni group (gives 'CS5200 has ended. Catch up with Jordan?')",
                      "keep CS5200 joined and ended; don't press 'Undo semester end' on CS5200")

    print("\nReminders: Gemini free tier = 15 drafts/min for the whole app; don't spam Regenerate.")
    print(f"\n{'GO' if not problems else 'NO-GO'}")
    for prob in problems:
        print(f"  - {prob}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
