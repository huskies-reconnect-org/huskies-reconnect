"""Explainable, deterministic insights from profiles: why two students match, and what a
class is into. No AI calls, so no quota and the same input always gives the same answer."""
import re

# Broad themes so "Natural language processing" and "language model safety" both count as NLP.
INTEREST_THEMES: list[tuple[str, re.Pattern[str]]] = [
    (label, re.compile(pattern, re.I)) for label, pattern in [
        ("NLP & LLMs", r"natural language|\bnlp\b|language model|\bllms?\b|text mining|speech"),
        ("AI ethics & safety", r"ethic|safety|fairness|responsible|policy|governance"),
        ("Robotics & RL", r"robot|reinforcement|\brl\b|drone|autonomous"),
        ("Computer vision", r"computer vision|\bvision\b|image|augmented reality|\bar\b"),
        ("ML for health", r"health|clinical|medical|bio"),
        ("Fintech & forecasting", r"fintech|financ|forecast|quant|trading|time.series"),
        ("AI in education", r"educat|teaching|edtech|learning science"),
        ("Games", r"\bgames?\b|game ai|procedural"),
        ("Open source", r"open.source"),
        ("Data science", r"data science|analytics|statistic|visuali[sz]ation"),
        ("Systems & cloud", r"distributed|systems|cloud|devops|infrastructure"),
        ("Security", r"security|privacy|crypto"),
    ]
]

GOAL_THEMES: list[tuple[str, re.Pattern[str]]] = [
    (label, re.compile(pattern, re.I)) for label, pattern in [
        ("a study group", r"study (group|partner|buddy|buddies)|study together|mock.interview"),
        ("a co-op or internship", r"co-?op|internship|\bjob\b"),
        ("research", r"research|paper|publish"),
        ("a project partner", r"project|hackathon|game jam|co-?founder|build"),
        ("a mentor", r"mentor"),
    ]
]


def split_tags(text: str | None) -> list[str]:
    return [t.strip() for t in re.split(r"[,;\n]", text or "") if t.strip()]


def _themes(text: str | None, themes: list[tuple[str, re.Pattern[str]]]) -> list[str]:
    return [label for label, pattern in themes if pattern.search(text or "")]


def shared_reasons(my_interests: str | None, my_goals: str | None,
                   their_interests: str | None, their_goals: str | None, limit: int = 3) -> list[str]:
    """Short, human reasons two students match, e.g. ["NLP & LLMs", "Both want a study group"]."""
    reasons: list[str] = []
    mine = {t.lower() for t in split_tags(my_interests)}
    exact = [t for t in split_tags(their_interests) if t.lower() in mine]
    reasons += exact
    covered = " ".join(exact)
    for label in _themes(my_interests, INTEREST_THEMES):
        theme = dict(INTEREST_THEMES)[label]
        # Skip a theme an exact tag already explains ("Natural language processing" -> NLP).
        if label in _themes(their_interests, INTEREST_THEMES) and not theme.search(covered):
            reasons.append(label)
    for label in _themes(my_goals, GOAL_THEMES):
        if label in _themes(their_goals, GOAL_THEMES):
            reasons.append(f"Both want {label}")
    unique: list[str] = []
    for r in reasons:
        if r.lower() not in {u.lower() for u in unique}:
            unique.append(r)
    return unique[:limit]


def class_pulse(profiles: list[tuple[str | None, str | None]], min_count: int = 2) -> dict:
    """Theme counts across a class. Themes shared by fewer than `min_count` students are
    hidden so no single student's interests can be singled out."""
    def count(themes: list[tuple[str, re.Pattern[str]]], index: int) -> list[dict]:
        counts = {label: 0 for label, _ in themes}
        for p in profiles:
            for label in _themes(p[index], themes):
                counts[label] += 1
        ranked = sorted(((n, label) for label, n in counts.items() if n >= min_count), reverse=True)
        return [{"label": label, "count": n} for n, label in ranked]
    return {"interests": count(INTEREST_THEMES, 0), "goals": count(GOAL_THEMES, 1)}


def has_theme(text: str | None, kind: str, label: str) -> bool:
    """Does this interests (kind="interests") or goals (kind="goals") text mention the theme?"""
    themes = dict(INTEREST_THEMES if kind == "interests" else GOAL_THEMES)
    return label in themes and bool(themes[label].search(text or ""))
