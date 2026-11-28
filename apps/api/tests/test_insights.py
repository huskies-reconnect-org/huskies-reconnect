from app.insights import class_pulse, shared_reasons
from app.safety import check_message


def test_shared_reasons_prefers_exact_tags_then_themes_then_goals():
    r = shared_reasons("Natural language processing, robotics", "Find a study group",
                       "natural language processing, drones", "Start a study group for CS6120")
    assert r == ["natural language processing", "Robotics & RL", "Both want a study group"]


def test_theme_not_repeated_when_exact_tag_explains_it():
    r = shared_reasons("Natural language processing", "x", "Natural language processing, LLMs", "y")
    assert r == ["Natural language processing"]


def test_no_overlap_gives_no_reasons():
    assert shared_reasons("accounting", "audit", "robotics", "co-op") == []
    assert shared_reasons(None, None, "robotics", "co-op") == []


def test_limit():
    r = shared_reasons("NLP, robotics, vision", "study group, co-op, research",
                       "NLP, robotics, vision", "study group, co-op, research", limit=3)
    assert len(r) == 3


def test_class_pulse_hides_themes_below_group_size():
    p = class_pulse([("NLP", "study group"), ("LLMs", "co-op"), ("robotics", "study group")], min_count=2)
    assert p["interests"] == [{"label": "NLP & LLMs", "count": 2}]
    assert p["goals"] == [{"label": "a study group", "count": 2}]


def test_check_message():
    assert check_message("Hi Maya, want to study for the midterm together?").ok
    for text, reason in [("mail me at a@b.co", "email"), ("call 617 555 0100", "phone"),
                         ("see www.example.com", "link"), ("   ", "empty"), ("x" * 1001, "too_long")]:
        assert check_message(text).reason == reason
