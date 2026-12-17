"""Job-posting parser: requirements, keywords, seniority signals. Heuristic first; LLM-refined when a key exists."""
from __future__ import annotations

import re
from collections import Counter

from . import llm
from .schemas import JobPosting, Requirement, Seniority
from .text import content_tokens, detect_lang, find_skills, fold

H_MUST = ("requisitos", "requerimientos", "requirements", "qualifications", "what you'll need", "what you will need",
          "lo que buscamos", "perfil", "se requiere", "must have", "you have", "about you", "tu perfil", "requeridos", "excluyente")
H_NICE = ("deseable", "deseables", "nice to have", "bonus", "plus", "se valora", "preferred", "valorable", "suma")
H_RESP = ("responsabilidades", "funciones", "what you'll do", "what you will do", "responsibilities", "tu rol", "tus tareas", "el rol", "role")
H_SKIP = ("ofrecemos", "beneficios", "we offer", "benefits", "perks", "about us", "sobre nosotros", "quienes somos", "compensation")

BULLET = re.compile(r"^\s*(?:[-*•·▪●]|\d+[.)])\s+")
YEARS_RANGE = re.compile(r"(\d{1,2})\s*(?:-|a|to)\s*(\d{1,2})\s*\+?\s*(?:anos|ano|years|year|yrs)\b")
YEARS = re.compile(r"(\d{1,2})\s*\+?\s*(?:anos|ano|years|year|yrs|yr)\b")

LEVEL_TERMS = [
    ("intern", ["intern", "internship", "practicante", "pasante", "trainee"]),
    ("manager", ["manager", "gerente", "director", "head of", "jefe de", "coordinador"]),
    ("lead", ["lead", "lider", "principal", "staff", "tech lead", "arquitecto", "architect"]),
    ("senior", ["senior", "sr", "sr.", "experto", "especialista"]),
    ("mid", ["semi senior", "semi-senior", "ssr", "mid", "intermedio", "mid-level"]),
    ("junior", ["junior", "jr", "jr.", "entry level", "entry-level", "recien egresado"]),
]
CASUAL = ["you'll", "join our", "startup", "tu ", "dinamico", "divertido", "familia", "fast-paced", "somos un equipo", "te vas a"]


def _years(f: str) -> int | None:
    m = YEARS_RANGE.search(f)
    if m:
        return int(m.group(1))
    m = YEARS.search(f)
    return int(m.group(1)) if m else None


def _section(line: str) -> str | None:
    f = fold(line).strip(" :*#-").strip()
    if not f or len(f) > 60 or (BULLET.match(line)):
        return None
    if not (line.rstrip().endswith(":") or line.strip().startswith("#") or len(f.split()) <= 4):
        return None
    for key, heads in (("skip", H_SKIP), ("nice", H_NICE), ("must", H_MUST), ("resp", H_RESP)):
        if any(f.startswith(h) or f == h for h in heads):
            return key
    return None


def _seniority(title: str, text: str) -> Seniority:
    ft, fa = fold(title), fold(text)
    signals: list[str] = []
    level = "unspecified"
    for lvl, terms in LEVEL_TERMS:
        for t in terms:
            if re.search(rf"(?<![a-z0-9]){re.escape(t)}(?![a-z0-9])", ft):
                level = lvl
                signals.append(f"title: {t}")
                break
        if level != "unspecified":
            break
    yrs = [int(m.group(1)) for m in YEARS_RANGE.finditer(fa)] + [int(m.group(1)) for m in YEARS.finditer(fa)]
    years = max(yrs) if yrs else None
    if years is not None:
        signals.append(f"{years}+ years")
    if level == "unspecified":
        for lvl, terms in LEVEL_TERMS:
            if any(re.search(rf"(?<![a-z0-9]){re.escape(t)}(?![a-z0-9])", fa) for t in terms):
                level = lvl
                signals.append(f"text: {lvl}")
                break
    if level == "unspecified" and years is not None:
        level = "junior" if years < 2 else "mid" if years < 5 else "senior"
        signals.append("inferred from years")
    for kw, label in (("autonom", "autonomy"), ("mentor", "mentoring"), ("ownership", "ownership"), ("estrateg", "strategy"), ("strateg", "strategy")):
        if kw in fa:
            signals.append(label)
    return Seniority(level=level, years=years, signals=list(dict.fromkeys(signals)))


def parse_heuristic(text: str) -> JobPosting:
    lang = detect_lang(text)
    lines = [l.rstrip() for l in text.splitlines()]
    title = ""
    for l in lines:
        m = re.match(r"\s*(?:title|puesto|cargo|position|vacante)\s*[:\-]\s*(.+)", l, re.I)
        if m:
            title = m.group(1).strip()
            break
    if not title:
        title = next((l.strip(" #*") for l in lines if l.strip() and len(l.strip()) < 100), "")

    sec = None
    must, nice, resp = [], [], []
    saw_section = False
    for l in lines:
        if not l.strip():
            continue
        s = _section(l)
        if s:
            sec, saw_section = s, True
            continue
        item = BULLET.sub("", l).strip()
        is_bullet = bool(BULLET.match(l))
        if sec == "must" and (is_bullet or len(item) > 25):
            must.append(item)
        elif sec == "nice" and (is_bullet or len(item) > 25):
            nice.append(item)
        elif sec == "resp" and (is_bullet or len(item) > 25):
            resp.append(item)
    if not saw_section or not (must or nice):
        # fallback: sentences/bullets with skills or requirement cues
        cues = ("experiencia", "experience", "conocimiento", "knowledge", "dominio", "proficien", "manejo", "years", "anos", "required", "requerido")
        for l in lines:
            item = BULLET.sub("", l).strip()
            if len(item) < 12 or item == title:
                continue
            f = fold(item)
            if find_skills(item) or any(c in f for c in cues):
                (nice if any(h in f for h in ("deseable", "nice to have", "plus", "se valora")) else must).append(item)

    reqs = []
    for kind, items in (("must", must), ("nice", nice)):
        for it in items:
            kws = list(find_skills(it))
            reqs.append(Requirement(text=it, kind=kind, keywords=kws, years=_years(fold(it))))

    freq: Counter = Counter()
    for r in reqs:
        for k in r.keywords:
            freq[k] += 2 if r.kind == "must" else 1
    for k, n in find_skills(text).items():
        freq[k] += n
    keywords = [k for k, _ in freq.most_common(25)]
    # Extra non-lexicon terms repeated in the posting (domain vocabulary)
    toks = Counter(w for w in re.findall(r"[a-z0-9]+", fold(text)) if w in content_tokens(w))
    covered = {fold(k) for k in keywords}
    extras = [w for w, n in toks.most_common(40) if n >= 3 and w not in covered][:5]
    keywords += extras

    f = fold(text)
    tone = "casual" if sum(c in f for c in CASUAL) >= 2 else "formal"
    return JobPosting(title=title, language=lang, requirements=reqs, responsibilities=resp[:10],
                      keywords=keywords, seniority=_seniority(title, text), tone=tone)


SYSTEM = ("You extract structured data from job postings. Reply with ONE JSON object only: "
          '{"title": str, "language": "es"|"en", "requirements": [{"text": str, "kind": "must"|"nice", "keywords": [str], "years": int|null}], '
          '"responsibilities": [str], "keywords": [str], "seniority": {"level": "intern|junior|mid|senior|lead|manager|unspecified", "years": int|null, "signals": [str]}, "tone": "formal"|"casual"}. '
          "Quote requirements from the posting; do not invent any.")


def parse_posting(text: str) -> JobPosting:
    base = parse_heuristic(text)
    data = llm.complete_json(SYSTEM, text[:12000])
    if data:
        try:
            refined = JobPosting.model_validate(data)
            if refined.requirements:
                return refined
        except Exception:
            pass
    return base
