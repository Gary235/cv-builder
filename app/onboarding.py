"""Guided onboarding: steps with time budget (total 14 min), completeness and quality lint."""
from __future__ import annotations

from .i18n import t
from .schemas import Profile

STEPS = [
    {"id": "basics", "minutes": 2},
    {"id": "experience", "minutes": 7},  # roles + 2-3 measurable achievements each
    {"id": "skills", "minutes": 2},
    {"id": "projects", "minutes": 2},
    {"id": "education", "minutes": 1},
]


def _done(p: Profile) -> dict[str, bool]:
    b = p.basics
    return {
        "basics": bool(b.name and b.email and b.headline),
        "experience": bool(p.experience) and all(e.achievements for e in p.experience),
        "skills": len(p.skills) >= 5,
        "projects": bool(p.projects),
        "education": bool(p.education),
    }


def status(p: Profile, lang: str = "en") -> dict:
    done = _done(p)
    total = sum(s["minutes"] for s in STEPS)
    left = sum(s["minutes"] for s in STEPS if not done[s["id"]])
    lint = []
    for e in p.experience:
        if not e.achievements:
            lint.append(t(lang, "lint.no_achievements", role=e.role or e.company))
        for a in e.achievements:
            if not any(c.isdigit() for c in a.text + a.metric):
                lint.append(t(lang, "lint.no_metric", text=a.text[:60]))
    if len(p.skills) < 8:
        lint.append(t(lang, "lint.few_skills"))
    return {"steps": [{**s, "done": done[s["id"]]} for s in STEPS], "total_minutes": total,
            "minutes_left": left, "percent": round(100 * (total - left) / total), "lint": lint}
