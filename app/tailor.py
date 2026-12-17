"""Tailoring engine. Selects and orders REAL content by relevance to the posting; optionally has Claude
rewrite wording (same facts, posting vocabulary/tone). Every AI rewrite passes app.guard or is discarded."""
from __future__ import annotations

import json

from . import guard, llm
from .i18n import t
from .schemas import CVBullet, CVProject, CVRole, JobPosting, Profile, TailoredCV
from .scoring import _canon_skill, total_years
from .text import find_skills

MAX_BULLETS_TOP, MAX_BULLETS_OTHER, MAX_PROJECTS = 5, 3, 3


def _weights(posting: JobPosting) -> dict[str, float]:
    w: dict[str, float] = {}
    for r in posting.requirements:
        for k in r.keywords:
            w[k] = max(w.get(k, 0), 2.0 if r.kind == "must" else 1.0)
    for i, k in enumerate(posting.keywords):
        w.setdefault(k, 0.5)
    return w


def _rel(text: str, extra: set[str], w: dict[str, float]) -> tuple[float, list[str]]:
    found = set(find_skills(text)) | extra
    hits = [k for k in found if k in w]
    return sum(w[k] for k in hits), sorted(hits, key=lambda k: -w[k])


def tailor(profile: Profile, posting: JobPosting, lang: str | None = None) -> TailoredCV:
    lang = lang or posting.language
    w = _weights(posting)
    cv = TailoredCV(lang=lang, basics=profile.basics, education=profile.education)
    profile_skills: set[str] = set()
    for s in profile.skills:
        profile_skills |= _canon_skill(s.name)

    # --- experience: keep chronological order (ATS/recruiter convention), rank bullets inside each role
    roles = []
    for e in profile.experience:
        role_extra = set().union(*(_canon_skill(x) for x in e.skills)) if e.skills else set()
        scored = []
        for a in e.achievements:
            own = set().union(*(_canon_skill(x) for x in a.skills)) if a.skills else set()
            sc, hits = _rel(f"{a.text} {a.metric}", own, w)
            sc += 0.3 if any(ch.isdigit() for ch in a.text + a.metric) else 0
            text = a.text if not a.metric or a.metric in a.text else f"{a.text} ({a.metric})"
            scored.append((sc, CVBullet(id=a.id, text=text, keywords=hits), role_extra))
        scored.sort(key=lambda x: -x[0])
        role_sc = sum(s for s, _, _ in scored[:3])
        roles.append((role_sc, e, scored))
    top_idx = max(range(len(roles)), key=lambda i: roles[i][0], default=None)
    for i, (_, e, scored) in enumerate(roles):
        limit = MAX_BULLETS_TOP if i == top_idx else MAX_BULLETS_OTHER
        cv.experience.append(CVRole(company=e.company, role=e.role, location=e.location, start=e.start, end=e.end,
                                    bullets=[b for _, b, _ in scored[:limit]]))

    # --- skills: posting-relevant first; only skills the user actually declared
    names = [s.name for s in profile.skills]
    rel = [n for n in names if _canon_skill(n) & set(w)]
    rel.sort(key=lambda n: -max(w.get(c, 0) for c in _canon_skill(n)))
    cv.skills = rel + [n for n in names if n not in rel]

    # --- projects
    ps = []
    for p in profile.projects:
        sk = set(find_skills(p.name + " " + p.description))
        for x in p.skills:
            sk |= _canon_skill(x)
        sc, hits = _rel("", sk, w)
        ps.append((sc, p, hits))
    ps.sort(key=lambda x: -x[0])
    for _, p, hits in ps[:MAX_PROJECTS]:
        cv.projects.append(CVProject(name=p.name, url=p.url, description=p.description, skills=p.skills,
                                     bullets=[CVBullet(id=a.id, text=a.text) for a in p.achievements[:2]]))

    cv.matched_keywords = [k for k in posting.keywords if k in profile_skills]
    cv.summary = _safe_summary(profile, posting, cv, lang)

    if llm.available():
        _llm_rewrite(profile, posting, cv, lang)
    return cv


def _safe_summary(profile: Profile, posting: JobPosting, cv: TailoredCV, lang: str) -> str:
    parts = []
    b = profile.basics
    base = b.summary.strip() or b.headline.strip()
    if base:
        parts.append(base.rstrip(".") + ".")
    yrs = int(total_years(profile))
    if yrs >= 1 and "años" not in base and "years" not in base:
        parts.append(t(lang, "summary.years", n=yrs))
    display = {}
    for sk in profile.skills:
        for c in _canon_skill(sk.name):
            display.setdefault(c, sk.name)
    top = [display.get(k, k) for k in cv.matched_keywords[:5]]
    if top:
        parts.append(t(lang, "summary.strengths", skills=", ".join(top)))
    return " ".join(parts)


SYSTEM = """You tailor a CV to a job posting. HARD RULES:
- Use ONLY facts present in the input. Never add skills, tools, employers, numbers, titles, or achievements that are not in the source text.
- Do not change any number. Do not add technologies that the source bullet does not mention.
- You may: reword for clarity, use the posting's vocabulary for things the source already states, lead with the most relevant part, and translate to the target language.
- Match the posting tone (formal/casual) in the summary. Keep each bullet to one sentence.
Reply with ONE JSON object: {"summary": str, "bullets": {"<id>": "<rewritten text>"}}. Include only bullets you improved."""


def _llm_rewrite(profile: Profile, posting: JobPosting, cv: TailoredCV, lang: str) -> None:
    payload = {
        "target_language": lang, "tone": posting.tone, "posting_title": posting.title,
        "posting_keywords": posting.keywords[:20],
        "requirements": [r.text for r in posting.requirements[:12]],
        "profile_summary": profile.basics.summary or profile.basics.headline,
        "profile_skills": [s.name for s in profile.skills],
        "bullets": {b.id: b.text for r in cv.experience for b in r.bullets if b.id},
    }
    data = llm.complete_json(SYSTEM, json.dumps(payload, ensure_ascii=False))
    if not data:
        cv.warnings.append("llm_unavailable_fallback_mock")
        return
    cv.mode = "llm"
    allowed_all = {c for s in profile.skills for c in _canon_skill(s.name)}
    rejected = 0
    new = data.get("bullets") or {}
    # Per-role allowed skills: skills attached to that same role/achievement
    role_allowed = {}
    for e in profile.experience:
        base = set().union(*(_canon_skill(x) for x in e.skills)) if e.skills else set()
        for a in e.achievements:
            role_allowed[a.id] = base | (set().union(*(_canon_skill(x) for x in a.skills)) if a.skills else set())
    for r in cv.experience:
        for b in r.bullets:
            cand = new.get(b.id)
            if not isinstance(cand, str):
                continue
            ok, _why = guard.check_rewrite(b.text, cand, role_allowed.get(b.id, set()))
            if ok and cand.strip() != b.text:
                b.text, b.rewritten = cand.strip(), True
                b.keywords = sorted(set(find_skills(cand)) & set(posting.keywords))
            elif not ok:
                rejected += 1
    if rejected:
        cv.warnings.append(t(lang, "guard.rejected"))
    s = data.get("summary")
    if isinstance(s, str) and s.strip():
        src = " ".join([profile.basics.summary, profile.basics.headline, cv.summary] + [a.text for e in profile.experience for a in e.achievements])
        ok, _ = guard.check_rewrite(src, s, allowed_all, guard.numbers(src))
        if ok and len(s) < 600:
            cv.summary = s.strip()
        else:
            cv.warnings.append(t(lang, "guard.summary"))
