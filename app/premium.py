"""Paid tier STUBS: cover letter + interview prep. Built only from real profile data; LLM upgrade is a TODO (see PLAN.md)."""
from __future__ import annotations

from .i18n import t
from .schemas import JobPosting, MatchReport, Profile, TailoredCV


def cover_letter(profile: Profile, posting: JobPosting, cv: TailoredCV, lang: str) -> dict:
    bullets = [b.text for r in cv.experience for b in r.bullets][:3]
    body = t(lang, "premium.cover.body", title=posting.title or "", summary=cv.summary, highlights=" ".join(bullets)).strip()
    text = "\n\n".join([t(lang, "premium.cover.greeting"), body, t(lang, "premium.cover.close"), profile.basics.name])
    return {"stub": True, "lang": lang, "text": text}


def interview_prep(profile: Profile, posting: JobPosting, match: MatchReport, lang: str) -> dict:
    qs = [{"type": "requirement", "question": t(lang, "premium.interview.q_req", req=r.text),
           "talking_points": [e.text for e in (r.evidence or r.related)][:2]}
          for r in match.requirements if r.status != "missing"][:5]
    qs += [{"type": "gap", "question": t(lang, "premium.interview.q_gap", kw=", ".join(r.missing_keywords)),
            "talking_points": [r.how_to_close]} for r in match.requirements if r.status == "missing"][:3]
    stars = [t(lang, "premium.interview.star", ach=a.text) for e in profile.experience for a in e.achievements][:3]
    return {"stub": True, "lang": lang, "questions": qs, "star_prompts": stars}
