"""Match score + gap report. Pure functions over Profile and JobPosting."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .i18n import t
from .schemas import Evidence, JobPosting, MatchReport, Profile, RequirementMatch
from .text import content_tokens, find_skills, related_to


@dataclass
class Item:
    kind: str  # achievement | skill | project | experience
    ref_id: str
    text: str
    skills: set = field(default_factory=set)
    role_id: str = ""


def _canon_skill(name: str) -> set[str]:
    found = set(find_skills(name))
    return found or {name.strip()}


def index_profile(p: Profile) -> list[Item]:
    items: list[Item] = []
    for s in p.skills:
        items.append(Item("skill", s.name, s.name, _canon_skill(s.name)))
    for e in p.experience:
        role_sk = set().union(*(_canon_skill(x) for x in e.skills)) if e.skills else set()
        head = f"{e.role} {e.company}".strip()
        items.append(Item("experience", e.id, f"{head}. {e.description}".strip(". "),
                          role_sk | set(find_skills(head + " " + e.description)), e.id))
        for a in e.achievements:
            txt = f"{a.text} {a.metric}".strip()
            sk = set(find_skills(txt)) | role_sk
            for x in a.skills:
                sk |= _canon_skill(x)
            items.append(Item("achievement", a.id, a.text, sk, e.id))
    for pr in p.projects:
        sk = set(find_skills(pr.name + " " + pr.description)) | (set().union(*(_canon_skill(x) for x in pr.skills)) if pr.skills else set())
        items.append(Item("project", pr.id, f"{pr.name}. {pr.description}".strip(". "), sk))
        for a in pr.achievements:
            items.append(Item("achievement", a.id, a.text, sk | set(find_skills(a.text)), pr.id))
    return items


def _months(s: str) -> int | None:
    m = re.match(r"(\d{4})-(\d{1,2})", s or "")
    return int(m.group(1)) * 12 + int(m.group(2)) - 1 if m else None


def total_years(p: Profile, today: tuple[int, int] = (2026, 12)) -> float:
    now = today[0] * 12 + today[1] - 1
    spans = []
    for e in p.experience:
        a = _months(e.start)
        if a is None:
            continue
        b = _months(e.end) if e.end else now
        spans.append((a, b if b is not None else now))
    spans.sort()
    total, cur_s, cur_e = 0, None, None
    for a, b in spans:
        if cur_e is None or a > cur_e:
            if cur_e is not None:
                total += cur_e - cur_s
            cur_s, cur_e = a, b
        else:
            cur_e = max(cur_e, b)
    if cur_e is not None:
        total += cur_e - cur_s
    return round(total / 12, 1)


def _ev(i: Item) -> Evidence:
    return Evidence(kind=i.kind, ref_id=i.ref_id, text=i.text[:200])


def profile_skill_set(items: list[Item]) -> set[str]:
    out: set[str] = set()
    for i in items:
        out |= i.skills
    return out


def match(profile: Profile, posting: JobPosting, lang: str = "en") -> MatchReport:
    items = index_profile(profile)
    have = profile_skill_set(items)
    years_have = total_years(profile)
    weights = covered_w = 0.0
    reqs: list[RequirementMatch] = []

    for r in posting.requirements:
        w = 2.0 if r.kind == "must" else 1.0
        kws = r.keywords
        evidence: list[Evidence] = []
        related: list[Evidence] = []
        missing: list[str] = []
        if kws:
            hit = [k for k in kws if k in have]
            missing = [k for k in kws if k not in have]
            ratio = len(hit) / len(kws)
            for k in hit:
                ev = [i for i in items if k in i.skills]
                ev.sort(key=lambda i: (i.kind != "achievement", i.kind != "project"))
                evidence += [_ev(i) for i in ev[:2]]
            for k in missing:
                rel = related_to(k) & have
                for i in items:
                    if i.skills & rel and i.kind in ("achievement", "project", "experience") and len(related) < 3:
                        related.append(_ev(i))
        else:
            toks = content_tokens(r.text)
            hits = [i for i in items if toks & content_tokens(i.text)]
            ratio = min(1.0, len({t_ for i in hits for t_ in toks & content_tokens(i.text)}) / max(1, len(toks))) if toks else 0.0
            evidence = [_ev(i) for i in hits[:2]]
            missing = [] if ratio >= 0.5 else [r.text[:60]]
        years_note = ""
        if r.years and years_have < r.years:
            ratio = min(ratio, 0.5) if ratio else 0
            years_note = t(lang, "gap.years", need=r.years, have=years_have)
        status = "covered" if ratio >= 0.99 else "partial" if ratio > 0 else "missing"
        if years_note and status == "covered":
            status = "partial"
        weights += w
        covered_w += w * (1.0 if status == "covered" else 0.5 if status == "partial" else 0.0)

        how = ""
        if status != "covered":
            m = ", ".join(missing) if missing else ""
            if status == "partial" and missing:
                how = t(lang, "gap.partial", missing=m)
            elif related:
                names = sorted({s for k in missing for s in (related_to(k) & have)})[:4]
                how = t(lang, "gap.related", related=", ".join(names), missing=m)
            elif missing:
                how = t(lang, "gap.none", missing=m)
            else:
                how = t(lang, "gap.generic")
            if years_note:
                how = (how + " " + years_note).strip()
        reqs.append(RequirementMatch(text=r.text, kind=r.kind, status=status, evidence=evidence[:3],
                                     related=related, missing_keywords=missing, how_to_close=how))

    matched = [k for k in posting.keywords if k in have]
    missing_kw = [k for k in posting.keywords if k not in have and k in _lex_names()]
    scorable = [k for k in posting.keywords if k in _lex_names()]
    coverage = round(100 * len([k for k in scorable if k in have]) / len(scorable)) if scorable else 0
    score = round(100 * covered_w / weights) if weights else coverage

    sen = posting.seniority
    if sen.years:
        note = t(lang, "senior.ok", have=years_have, level=sen.level) if years_have >= sen.years else t(lang, "senior.low", need=sen.years, have=years_have)
    elif sen.level != "unspecified":
        note = t(lang, "senior.ok", have=years_have, level=sen.level)
    else:
        note = t(lang, "senior.unknown")
    return MatchReport(score=score, keyword_coverage=coverage, matched_keywords=matched,
                       missing_keywords=missing_kw, requirements=reqs, seniority_note=note)


_LEX_CACHE: set[str] | None = None


def _lex_names() -> set[str]:
    global _LEX_CACHE
    if _LEX_CACHE is None:
        from .text import _LEX
        _LEX_CACHE = set(_LEX)
    return _LEX_CACHE
