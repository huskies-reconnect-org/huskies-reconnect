import json

from app.icebreakers import Ask, Person, build_input
from app.routers.been_there import term_label

ME = Person("Poornima T", "MS CS", "NLP, LLMs", "Build real world projects")
THEM = Person("Rohan Mehta", "MS CS", "LLMs, RAG", "Help newer students")


def test_term_label():
    assert term_label("2026SP") == "Spring 2026"
    assert term_label("2025FA") == "Fall 2025"
    assert term_label("2026SU") == "Summer 2026"
    assert term_label("odd") == "odd"


def test_ask_mode_prompt_carries_term_and_note_as_data():
    text = build_input(ME, THEM, "CS5100 Foundations of AI", ask=Ask("Spring 2026", "The search project"))
    assert text.startswith("Situation: the sender is taking CS5100 Foundations of AI this semester")
    assert "Spring 2026" in text.split("\n")[0] and "Don't suggest studying together" in text
    data = json.loads(text.split("<profiles>\n")[1].split("\n</profiles>")[0])
    assert data["classmate"]["took_course_in"] == "Spring 2026"
    assert data["classmate"]["can_help_with"] == "The search project"
    assert data["reconnecting"] is False


def test_other_modes_unchanged():
    assert "took_course_in" not in build_input(ME, THEM, "CS5100")
    assert build_input(ME, THEM, "CS5100").startswith("Situation: you are both taking CS5100 right now")
