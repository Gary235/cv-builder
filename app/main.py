from __future__ import annotations

import base64
import os
import secrets
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from . import config, export, i18n, llm, onboarding, premium, storage
from .parser import parse_posting
from .schemas import ExportRequest, Profile, TailorRequest
from .scoring import match
from .tailor import tailor

app = FastAPI(title="CV Tailor", version="0.1.0")
STATIC = Path(__file__).parent / "static"


@app.middleware("http")
async def basic_auth(request: Request, call_next):
    """Optional HTTP basic auth for the single-user app: active when CV_BASIC_AUTH_PASSWORD is set."""
    pw = os.environ.get("CV_BASIC_AUTH_PASSWORD", "")
    if pw:
        user = os.environ.get("CV_BASIC_AUTH_USER", "cv")
        ok = False
        h = request.headers.get("authorization", "")
        if h.lower().startswith("basic "):
            try:
                u, _, p = base64.b64decode(h[6:]).decode().partition(":")
                ok = secrets.compare_digest(u.encode(), user.encode()) & secrets.compare_digest(p.encode(), pw.encode())
            except Exception:
                ok = False
        if not ok:
            return Response("Authentication required", status_code=401, headers={"WWW-Authenticate": 'Basic realm="CV Tailor"'})
    return await call_next(request)


@app.get("/api/health")
def health():
    return {"ok": True, **llm.info(), "paid_tier": config.paid_tier()}


@app.get("/api/i18n/{lang}")
def get_i18n(lang: str):
    if lang not in i18n.SUPPORTED:
        raise HTTPException(404, "unsupported language")
    return i18n.load(lang)


@app.get("/api/profile")
def get_profile():
    return storage.load_profile()


@app.put("/api/profile")
def put_profile(profile: Profile):
    storage.save_profile(profile)
    return profile


@app.get("/api/onboarding")
def get_onboarding(lang: str = "es"):
    return onboarding.status(storage.load_profile(), lang)


@app.post("/api/analyze")
def analyze(req: TailorRequest):
    """Parse posting -> match/gaps -> tailored CV, in one call."""
    if len(req.posting_text.strip()) < 40:
        raise HTTPException(422, "posting_text too short")
    profile = storage.load_profile()
    posting = parse_posting(req.posting_text)
    lang = req.lang or posting.language
    return {"posting": posting, "match": match(profile, posting, lang), "cv": tailor(profile, posting, lang)}


@app.post("/api/parse-job")
def parse_job(req: TailorRequest):
    return parse_posting(req.posting_text)


@app.post("/api/export/{fmt}")
def export_cv(fmt: str, req: ExportRequest):
    if fmt == "pdf":
        return Response(export.to_pdf(req.cv), media_type="application/pdf", headers={"Content-Disposition": 'attachment; filename="cv.pdf"'})
    if fmt == "docx":
        return Response(export.to_docx(req.cv), headers={"Content-Disposition": 'attachment; filename="cv.docx"'},
                        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    raise HTTPException(404, "format must be pdf or docx")


def _require_paid():
    if not config.paid_tier():
        raise HTTPException(402, "paid_tier_required")


@app.post("/api/premium/cover-letter")
def cover_letter(req: TailorRequest):
    _require_paid()
    profile = storage.load_profile()
    posting = parse_posting(req.posting_text)
    lang = req.lang or posting.language
    return premium.cover_letter(profile, posting, tailor(profile, posting, lang), lang)


@app.post("/api/premium/interview-prep")
def interview_prep(req: TailorRequest):
    _require_paid()
    profile = storage.load_profile()
    posting = parse_posting(req.posting_text)
    lang = req.lang or posting.language
    return premium.interview_prep(profile, posting, match(profile, posting, lang), lang)


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
