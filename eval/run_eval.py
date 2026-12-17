"""Eval harness STUB: keyword match of tailored CV vs a generic (one-size-fits-all) CV on 20 postings.

Metrics per posting (keywords = lexicon skills the posting asks for):
  generic_match   share of posting keywords present in the generic CV text
  tailored_match  same for the tailored CV
  fabricated      keywords in the tailored CV text that the profile does not support (must be 0)
Usage: python -m eval.run_eval [--profile eval/sample_profile.json] [--llm]
(--llm uses CV_LLM_PROVIDER (default auto); without it the run is deterministic mock.)
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
from pathlib import Path

from app import export, llm
from app.parser import parse_heuristic, parse_posting
from app.schemas import CVBullet, CVRole, Profile, TailoredCV
from app.scoring import index_profile, profile_skill_set
from app.tailor import tailor
from app.text import _LEX as LEX, find_skills
from eval.postings import POSTINGS

GENERIC_BULLETS, GENERIC_SKILLS = 3, 10


def cv_text(cv: TailoredCV) -> str:
    parts = [cv.summary, " ".join(cv.skills)]
    for r in cv.experience:
        parts += [r.role, *[b.text for b in r.bullets]]
    for p in cv.projects:
        parts += [p.name, p.description, *[b.text for b in p.bullets], *p.skills]
    return "\n".join(parts)


def generic_cv(p: Profile, lang: str) -> TailoredCV:
    """What a person sends to everyone: profile order, first N bullets/skills, no reordering."""
    return TailoredCV(
        lang=lang, basics=p.basics, summary=p.basics.summary or p.basics.headline, skills=[s.name for s in p.skills][:GENERIC_SKILLS],
        experience=[CVRole(company=e.company, role=e.role, bullets=[CVBullet(text=a.text) for a in e.achievements[:GENERIC_BULLETS]]) for e in p.experience])


def keyword_match(text: str, kws: list[str]) -> float:
    have = set(find_skills(text))
    return len([k for k in kws if k in have]) / len(kws) if kws else 0.0


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", default="eval/sample_profile.json")
    ap.add_argument("--llm", action="store_true")
    a = ap.parse_args()
    if not a.llm:
        os.environ["CV_LLM_PROVIDER"] = "mock"
    llm.set_provider(None)
    print("provider:", llm.info())
    profile = Profile.model_validate_json(Path(a.profile).read_text(encoding="utf-8"))
    supported = profile_skill_set(index_profile(profile))
    rows = []
    for post in POSTINGS:
        posting = (parse_posting if a.llm else parse_heuristic)(post["text"])
        # measured against ALL posting keywords so real gaps stay visible (no filtering to the profile).
        kws = [k for k in posting.keywords if k in LEX]
        g, tcv = generic_cv(profile, post["lang"]), tailor(profile, posting, post["lang"])
        gm, tm = keyword_match(cv_text(g), kws), keyword_match(cv_text(tcv), kws)
        fabricated = sorted(set(find_skills(cv_text(tcv))) - supported)
        rows.append({"id": post["id"], "lang": post["lang"], "title": posting.title, "keywords": len(kws),
                     "generic_match": round(gm, 3), "tailored_match": round(tm, 3), "delta": round(tm - gm, 3), "fabricated": fabricated})
        export.to_pdf(tcv)  # smoke: export never crashes
    mg, mt = statistics.mean(r["generic_match"] for r in rows), statistics.mean(r["tailored_match"] for r in rows)
    summary = {"postings": len(rows), "mean_generic": round(mg, 3), "mean_tailored": round(mt, 3), "mean_delta": round(mt - mg, 3),
               "wins": sum(r["delta"] > 0 for r in rows), "ties": sum(r["delta"] == 0 for r in rows), "losses": sum(r["delta"] < 0 for r in rows),
               "fabrication_incidents": sum(len(r["fabricated"]) for r in rows), "mode": llm.info()["mode"], "provider": llm.info()["provider"], "model": llm.info()["model"]}
    out = "eval/results.json" if llm.info()["mode"] == "mock" else f"eval/results_{llm.info()['provider']}.json"
    Path(out).write_text(json.dumps({"summary": summary, "rows": rows}, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"{'#':>2} {'lang':4} {'title':32} {'kw':>3} {'generic':>8} {'tailored':>9} {'delta':>6}")
    for r in rows:
        print(f"{r['id']:>2} {r['lang']:4} {r['title'][:32]:32} {r['keywords']:>3} {r['generic_match']:>8.0%} {r['tailored_match']:>9.0%} {r['delta']:>+6.0%}")
    print("\n" + json.dumps(summary, indent=2))
    if summary["fabrication_incidents"]:
        raise SystemExit("FAIL: tailored CV contains unsupported keywords")


if __name__ == "__main__":
    main()
