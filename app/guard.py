"""Anti-fabrication guardrails. An AI rewrite is accepted only if it adds no new numbers
and no new skills/technologies beyond what the source text (or allowed set) already supports."""
from __future__ import annotations

import re

from .text import find_skills

NUM = re.compile(r"\d+(?:[.,]\d+)?")


def numbers(s: str) -> set[str]:
    return {n.replace(",", ".") for n in NUM.findall(s)}


def check_rewrite(original: str, rewritten: str, allowed_skills: set[str] | None = None, allowed_numbers: set[str] | None = None) -> tuple[bool, str]:
    if not rewritten.strip():
        return False, "empty"
    if len(rewritten) > max(2 * len(original), 280):
        return False, "too long"
    extra_nums = numbers(rewritten) - numbers(original) - (allowed_numbers or set())
    if extra_nums:
        return False, f"new numbers: {sorted(extra_nums)}"
    new_skills = set(find_skills(rewritten)) - set(find_skills(original)) - (allowed_skills or set())
    if new_skills:
        return False, f"new skills: {sorted(new_skills)}"
    return True, ""
