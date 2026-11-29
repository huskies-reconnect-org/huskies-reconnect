from app.demo_sim import SIM_CODES, build


def test_build_is_deterministic_and_consistent():
    s1, c1 = build()
    s2, c2 = build()
    assert s1 == s2 and c1 == c2
    by_id = {s.id: s for s in s1}
    pairs = set()
    for c in c1:
        assert c.requester != c.addressee
        pair = frozenset((c.requester, c.addressee))
        assert pair not in pairs  # one row per pair, like the real unique index
        pairs.add(pair)
        assert c.course in by_id[c.requester].courses and c.course in by_id[c.addressee].courses
        assert (c.responded_at is None) == (c.status == "pending")
    assert all(s.email.startswith("sim.") and set(s.courses) <= set(SIM_CODES) for s in s1)
    assert len({s.email for s in s1}) == len(s1)
