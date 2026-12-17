"""Harvard-format CV: one neutral layout model, rendered to DOCX (by filling the owner's template, preserving
its formatting) and to PDF (reportlab, same metrics, Garamond taken from the template's embedded fonts)."""
from __future__ import annotations

import copy
import io
import zipfile
from functools import lru_cache
from pathlib import Path

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

from .i18n import t
from .schemas import TailoredCV

TEMPLATE = Path(__file__).resolve().parent.parent / "templates" / "harvard_resume_template.docx"
FONT_CACHE = Path(__file__).resolve().parent.parent / "templates" / ".fonts"

# paragraph indexes of the prototypes inside the template (see PLAN.md / README)
P_NAME, P_CONTACT, P_HEAD_GAP, P_HEADING, P_HEAD_SP1, P_HEAD_SP2 = 0, 1, 2, 3, 4, 5
P_ENTRY, P_SUB, P_BULLET, P_GAP, P_KV = 6, 7, 20, 11, 55

ADDITIONAL = {"es": "Adicional", "en": "Additional"}
PHONE = {"es": "Tel", "en": "P"}


def _period(start: str, end: str, lang: str) -> str:
    if not start and not end:
        return ""
    return f"{start} - {end or t(lang, 'cv.present')}"


def layout(cv: TailoredCV) -> list[tuple]:
    """Blocks: name|contact|heading(text) · entry(bold, normal, right) · sub(left, right) · bullet(text) · gap · kv(label, text) · para(text)."""
    L, b = cv.lang, cv.basics
    out: list[tuple] = [("name", b.name or "")]
    contact = [b.location, f"{PHONE[L]}: {b.phone}" if b.phone else "", b.email, *b.links]
    out.append(("contact", " | ".join(x for x in contact if x)))
    if cv.summary:
        out += [("heading", t(L, "cv.summary")), ("para", cv.summary)]
    if cv.education:
        out.append(("heading", t(L, "cv.education")))
        for i, e in enumerate(cv.education):
            out += ([("gap",)] if i else []) + [("entry", e.institution, "", ""), ("sub", e.degree, _period(e.start, e.end, L))]
    if cv.experience:
        out.append(("heading", t(L, "cv.experience")))
        for i, r in enumerate(cv.experience):
            out += ([("gap",)] if i else []) + [("entry", r.company, "", r.location), ("sub", r.role, _period(r.start, r.end, L))]
            out += [("bullet", x.text) for x in r.bullets]
    if cv.projects:
        out.append(("heading", t(L, "cv.projects")))
        for i, p in enumerate(cv.projects):
            out += ([("gap",)] if i else []) + [("entry", p.name, f" ({p.url})" if p.url else "", "")]
            if p.description:
                out.append(("para", p.description))
            out += [("bullet", x.text) for x in p.bullets]
    langs = ", ".join(x.name + (f" ({x.level})" if x.level else "") for x in b.languages)
    if cv.skills or langs:
        out.append(("heading", ADDITIONAL[L]))
        if cv.skills:
            out.append(("kv", t(L, "cv.skills"), ", ".join(cv.skills)))
        if langs:
            out.append(("kv", t(L, "cv.languages"), langs))
    return out


# ---------------------------------------------------------------- DOCX (fills the template)
def _run(proto_rpr, text: str | None, tab: bool = False):
    r = OxmlElement("w:r")
    if proto_rpr is not None:
        r.append(copy.deepcopy(proto_rpr))
    if tab:
        r.append(OxmlElement("w:tab"))
    if text:
        el = OxmlElement("w:t")
        el.set(qn("xml:space"), "preserve")
        el.text = text
        r.append(el)
    return r


def _fill(proto, segments: list[tuple[str, bool]]):
    """Clone a prototype paragraph, keeping its pPr, and refill runs. segment=(text, bold); text '\\t' = tab."""
    p = copy.deepcopy(proto)
    runs = p.findall(qn("w:r"))
    bold = next((r.find(qn("w:rPr")) for r in runs if r.find(qn("w:rPr")) is not None and r.find(qn("w:rPr")).find(qn("w:b")) is not None), None)
    plain = next((r.find(qn("w:rPr")) for r in runs if r.find(qn("w:rPr")) is not None and r.find(qn("w:rPr")).find(qn("w:b")) is None
                  and r.find(qn("w:rPr")).find(qn("w:rFonts")) is not None), bold)
    for r in runs:
        p.remove(r)
    for text, b in segments:
        p.append(_run(bold if b else plain, None if text == "\t" else text, tab=text == "\t"))
    return p


def to_docx(cv: TailoredCV) -> bytes:
    doc = Document(str(TEMPLATE))
    body = doc.element.body
    paras = [copy.deepcopy(p) for p in body.findall(qn("w:p"))]
    for p in body.findall(qn("w:p")):
        body.remove(p)
    sect = body.find(qn("w:sectPr"))
    add = lambda p: sect.addprevious(p)
    for blk in layout(cv):
        k = blk[0]
        if k == "name":
            add(_fill(paras[P_NAME], [(blk[1], True)]))
        elif k == "contact":
            add(_fill(paras[P_CONTACT], [(blk[1], False)])); add(copy.deepcopy(paras[P_HEAD_GAP]))
        elif k == "heading":
            add(_fill(paras[P_HEADING], [(blk[1].upper(), True), ("\t", False)]))
            add(copy.deepcopy(paras[P_HEAD_SP1])); add(copy.deepcopy(paras[P_HEAD_SP2]))
        elif k == "entry":
            segs = [(blk[1].upper(), True)] + ([(blk[2], False)] if blk[2] else []) + ([("\t", False), (blk[3], False)] if blk[3] else [])
            add(_fill(paras[P_ENTRY], segs))
        elif k == "sub":
            add(_fill(paras[P_SUB], [(blk[1], False)] + ([("\t", False), (blk[2], False)] if blk[2] else [])))
        elif k == "bullet":
            add(_fill(paras[P_BULLET], [(blk[1], False)]))
        elif k == "gap":
            add(copy.deepcopy(paras[P_GAP]))
        elif k == "kv":
            add(_fill(paras[P_KV], [(blk[1], True), (": " + blk[2], False)]))
        elif k == "para":
            add(_fill(paras[P_KV], [(blk[1], False)]))
    # the template header carries an advertisement for a third-party service: blank it
    for s in doc.sections:
        for hp in s.header.paragraphs:
            for r in list(hp.runs):
                r._r.getparent().remove(r._r)
    doc.core_properties.title = f"CV {cv.basics.name}"
    doc.core_properties.author = cv.basics.name
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


# ---------------------------------------------------------------- PDF (same metrics, Garamond from the template)
@lru_cache(maxsize=1)
def _fonts() -> tuple[str, str]:
    """Register Garamond regular/bold extracted from the template's embedded fonts; fall back to Times."""
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    try:
        FONT_CACHE.mkdir(exist_ok=True)
        with zipfile.ZipFile(TEMPLATE) as z:
            for n in ("regular", "bold"):
                f = FONT_CACHE / f"Garamond-{n}.ttf"
                if not f.exists():
                    f.write_bytes(z.read(f"word/fonts/Garamond-{n}.ttf"))
                pdfmetrics.registerFont(TTFont(f"Garamond-{n}", str(f)))
        return "Garamond-regular", "Garamond-bold"
    except Exception:
        return "Times-Roman", "Times-Bold"


def to_pdf(cv: TailoredCV) -> bytes:
    from reportlab.lib.colors import HexColor, black
    from reportlab.lib.enums import TA_CENTER
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import inch
    from reportlab.pdfbase.pdfmetrics import stringWidth
    from reportlab.platypus import Flowable, KeepTogether, Paragraph, SimpleDocTemplate, Spacer
    from xml.sax.saxutils import escape

    reg, bld = _fonts()
    W = 8.5 * inch - 2 * 0.6104 * inch
    ink = HexColor("#404040")
    S = lambda **k: ParagraphStyle("x", **{"fontName": reg, "fontSize": 10.5, "leading": 12.2, **k})
    st_name = S(fontName=bld, fontSize=16, leading=19, alignment=TA_CENTER, textColor=ink)
    st_contact = S(alignment=TA_CENTER)
    st_body = S()
    st_bullet = S(leftIndent=14.2, bulletIndent=0.7)

    class Row(Flowable):
        """left text (wraps) + right-aligned text on the same baseline, real text (no table)."""
        def __init__(self, left_xml: str, right: str, right_font: str):
            super().__init__()
            self.left_xml, self.right, self.rf = left_xml, right, right_font

        def wrap(self, aw, ah):
            self.rw = stringWidth(self.right, self.rf, 10.5) if self.right else 0
            self.p = Paragraph(self.left_xml, st_body)
            _, self.h = self.p.wrap(aw - self.rw - (8 if self.right else 0), ah)
            self.w = aw
            return aw, self.h

        def draw(self):
            self.p.drawOn(self.canv, 0, 0)
            if self.right:
                self.canv.setFont(self.rf, 10.5)
                self.canv.drawRightString(self.w, self.h - 10.5 + 2.4, self.right)

    class Heading(Flowable):
        def __init__(self, text):
            super().__init__(); self.text = text.upper()

        def wrap(self, aw, ah):
            self.w = aw
            return aw, 17

        def draw(self):
            c = self.canv
            c.setFillColor(ink); c.setFont(bld, 11); c.drawString(0, 6, self.text)
            c.setStrokeColor(black); c.setLineWidth(0.75); c.line(0, 2, self.w, 2)

    story: list = []
    cur: list = []
    def flush():
        nonlocal cur
        if cur:
            story.extend(cur); cur = []
    for blk in layout(cv):
        k = blk[0]
        if k == "name":
            story.append(Paragraph(escape(blk[1]), st_name))
        elif k == "contact":
            story += [Paragraph(escape(blk[1]), st_contact), Spacer(1, 8)]
        elif k == "heading":
            story += [Spacer(1, 6), Heading(blk[1]), Spacer(1, 3)]
        elif k == "entry":
            story.append(Row(f'<font name="{bld}">{escape(blk[1].upper())}</font>{escape(blk[2])}', blk[3], reg))
        elif k == "sub":
            story.append(Row(escape(blk[1]), blk[2], reg))
        elif k == "bullet":
            story.append(Paragraph(escape(blk[1]), st_bullet, bulletText="•"))
        elif k == "gap":
            story.append(Spacer(1, 7))
        elif k == "kv":
            story.append(Paragraph(f'<font name="{bld}">{escape(blk[1])}</font>: {escape(blk[2])}', st_body))
        elif k == "para":
            story.append(Paragraph(escape(blk[1]), st_body))
    buf = io.BytesIO()
    SimpleDocTemplate(buf, pagesize=(8.5 * inch, 11 * inch), leftMargin=0.6104 * inch, rightMargin=0.6104 * inch,
                      topMargin=0.53 * inch, bottomMargin=0.56 * inch, title=f"CV {cv.basics.name}", author=cv.basics.name).build(story)
    return buf.getvalue()
