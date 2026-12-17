import io
import zipfile
from pathlib import Path

import pytest
from docx import Document

from app import export, llm
from app.harvard import TEMPLATE, layout
from app.parser import parse_heuristic
from app.schemas import Profile
from app.tailor import tailor
from eval.postings import POSTINGS

PROFILE = Profile.model_validate_json(Path("eval/sample_profile.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("lang,idx,head", [("es", 0, "EDUCACIÓN"), ("en", 10, "EDUCATION")])
def test_harvard_docx_and_pdf(lang, idx, head):
    cv = tailor(PROFILE, parse_heuristic(POSTINGS[idx]["text"]), lang)
    assert TEMPLATE.exists()
    d = Document(io.BytesIO(export.to_docx(cv)))
    texts = [p.text for p in d.paragraphs]
    assert texts[0] == PROFILE.basics.name and any(x.startswith(head) for x in texts)
    assert not d.tables and "FIRST LAST" not in "".join(texts)
    assert all("jobbuddy" not in p.text.lower() for p in d.sections[0].header.paragraphs)
    bullets = [p for p in d.paragraphs if p._p.pPr is not None and p._p.pPr.numPr is not None]
    assert len(bullets) >= 5  # real list bullets from the template numbering
    assert {b.text for b in bullets} >= {x.text for r in cv.experience for x in r.bullets[:1]}
    assert "word/fonts/Garamond-regular.ttf" in zipfile.ZipFile(io.BytesIO(export.to_docx(cv))).namelist()
    pdf = export.to_pdf(cv)
    assert pdf[:4] == b"%PDF"


def test_layout_contains_only_cv_content():
    cv = tailor(PROFILE, parse_heuristic(POSTINGS[0]["text"]), "es")
    flat = " ".join(" ".join(str(x) for x in b[1:]) for b in layout(cv))
    assert "Kubernetes" not in flat and "Terraform" not in flat  # posting-only skills never leak into the CV
