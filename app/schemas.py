from __future__ import annotations

import uuid
from typing import Literal, Optional

from pydantic import BaseModel, Field


def _id() -> str:
    return uuid.uuid4().hex[:8]


# ---------- Profile (built once) ----------
class Achievement(BaseModel):
    id: str = Field(default_factory=_id)
    text: str
    metric: str = ""  # e.g. "-30% cloud cost"; strongly encouraged
    skills: list[str] = []


class Experience(BaseModel):
    id: str = Field(default_factory=_id)
    company: str = ""
    role: str = ""
    location: str = ""
    start: str = ""  # YYYY-MM
    end: str = ""  # YYYY-MM, empty = present
    description: str = ""
    achievements: list[Achievement] = []
    skills: list[str] = []


class Skill(BaseModel):
    name: str
    level: Literal["beginner", "intermediate", "advanced", "expert"] = "intermediate"
    category: str = ""
    years: Optional[float] = None


class Project(BaseModel):
    id: str = Field(default_factory=_id)
    name: str = ""
    description: str = ""
    url: str = ""
    skills: list[str] = []
    achievements: list[Achievement] = []


class Education(BaseModel):
    id: str = Field(default_factory=_id)
    institution: str = ""
    degree: str = ""
    start: str = ""
    end: str = ""


class LanguageSkill(BaseModel):
    name: str
    level: str = ""


class Basics(BaseModel):
    name: str = ""
    email: str = ""
    phone: str = ""
    location: str = ""
    headline: str = ""
    summary: str = ""
    links: list[str] = []
    languages: list[LanguageSkill] = []


class Profile(BaseModel):
    basics: Basics = Basics()
    experience: list[Experience] = []
    skills: list[Skill] = []
    projects: list[Project] = []
    education: list[Education] = []


# ---------- Job posting ----------
class Requirement(BaseModel):
    text: str
    kind: Literal["must", "nice"] = "must"
    keywords: list[str] = []
    years: Optional[int] = None


class Seniority(BaseModel):
    level: Literal["intern", "junior", "mid", "senior", "lead", "manager", "unspecified"] = "unspecified"
    years: Optional[int] = None
    signals: list[str] = []


class JobPosting(BaseModel):
    title: str = ""
    language: Literal["es", "en"] = "es"
    requirements: list[Requirement] = []
    responsibilities: list[str] = []
    keywords: list[str] = []
    seniority: Seniority = Seniority()
    tone: Literal["formal", "casual"] = "formal"


# ---------- Match / gaps ----------
class Evidence(BaseModel):
    kind: Literal["achievement", "skill", "project", "experience"]
    ref_id: str = ""
    text: str


class RequirementMatch(BaseModel):
    text: str
    kind: str
    status: Literal["covered", "partial", "missing"]
    evidence: list[Evidence] = []
    related: list[Evidence] = []
    missing_keywords: list[str] = []
    how_to_close: str = ""


class MatchReport(BaseModel):
    score: int
    keyword_coverage: int
    matched_keywords: list[str]
    missing_keywords: list[str]
    requirements: list[RequirementMatch]
    seniority_note: str = ""


# ---------- Tailored CV ----------
class CVBullet(BaseModel):
    id: str = ""
    text: str
    rewritten: bool = False
    keywords: list[str] = []


class CVRole(BaseModel):
    company: str
    role: str
    location: str = ""
    start: str = ""
    end: str = ""
    bullets: list[CVBullet] = []


class CVProject(BaseModel):
    name: str
    url: str = ""
    description: str = ""
    bullets: list[CVBullet] = []
    skills: list[str] = []


class TailoredCV(BaseModel):
    lang: Literal["es", "en"] = "es"
    mode: Literal["mock", "llm"] = "mock"
    basics: Basics = Basics()
    summary: str = ""
    experience: list[CVRole] = []
    skills: list[str] = []
    projects: list[CVProject] = []
    education: list[Education] = []
    matched_keywords: list[str] = []
    warnings: list[str] = []


class TailorRequest(BaseModel):
    posting_text: str
    lang: Optional[Literal["es", "en"]] = None  # CV output language; default = posting language


class ExportRequest(BaseModel):
    cv: TailoredCV
