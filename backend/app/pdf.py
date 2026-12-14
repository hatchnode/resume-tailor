"""Render a TailoredResume to a one-column, ATS-friendly PDF with ReportLab."""

import re
from datetime import date
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import HRFlowable, ListFlowable, ListItem, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .config import settings
from .models import TailoredResume

FONT, BOLD = "Helvetica", "Helvetica-Bold"
ACCENT = colors.HexColor("#1F3A5F")

S = {
    "name": ParagraphStyle("name", fontName=BOLD, fontSize=18, leading=22, alignment=TA_CENTER),
    "headline": ParagraphStyle("headline", fontName=FONT, fontSize=10, leading=13, alignment=TA_CENTER, textColor=ACCENT),
    "contact": ParagraphStyle("contact", fontName=FONT, fontSize=9, leading=12, alignment=TA_CENTER),
    "section": ParagraphStyle("section", fontName=BOLD, fontSize=10.5, leading=13, textColor=ACCENT, spaceBefore=8, spaceAfter=2),
    "body": ParagraphStyle("body", fontName=FONT, fontSize=9.5, leading=12.2),
    "role": ParagraphStyle("role", fontName=BOLD, fontSize=10, leading=12.5),
    "meta": ParagraphStyle("meta", fontName=FONT, fontSize=9.5, leading=12.2, alignment=2),
    "bullet": ParagraphStyle("bullet", fontName=FONT, fontSize=9.5, leading=12.2),
}


def safe_filename(text: str) -> str:
    return re.sub(r"[^\w\-. ]+", "", text).strip()[:80] or "job"


def _p(text: str, style: str) -> Paragraph:
    return Paragraph(escape(text), S[style])


def _section(title: str) -> list:
    return [_p(title.upper(), "section"), HRFlowable(width="100%", thickness=0.6, color=ACCENT, spaceAfter=4)]


def _two_col(left: Paragraph, right: Paragraph, width: float) -> Table:
    t = Table([[left, right]], colWidths=[width * 0.68, width * 0.32])
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                           ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
                           ("TOPPADDING", (0, 0), (-1, -1), 0)]))
    return t


def render_resume(resume: TailoredResume, company: str, title: str, day: date | None = None) -> Path:
    day = day or date.today()
    folder = settings.output_path / day.isoformat()
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{safe_filename(resume.name)} - {safe_filename(company)} - {safe_filename(title)}.pdf"

    doc = SimpleDocTemplate(str(path), pagesize=LETTER, leftMargin=0.6 * inch, rightMargin=0.6 * inch,
                            topMargin=0.5 * inch, bottomMargin=0.5 * inch,
                            title=f"{resume.name} - {company} - {title}", author=resume.name)
    width = doc.width

    story: list = [_p(resume.name, "name"), _p(resume.headline, "headline"), _p(resume.contact_line, "contact"),
                   Spacer(1, 4)]

    story += _section("Professional Summary") + [_p(resume.summary, "body")]

    story += _section("Technical & Core Competencies")
    for g in resume.competencies:
        story.append(Paragraph(f"<b>{escape(g.category)}:</b> {escape(', '.join(g.items))}", S["body"]))

    story += _section("Professional Experience")
    for role in resume.experience:
        story.append(Spacer(1, 3))
        story.append(_two_col(Paragraph(f"{escape(role.title)} | {escape(role.company)}", S["role"]),
                              _p(" | ".join(x for x in (role.location, role.dates) if x), "meta"), width))
        story.append(ListFlowable([ListItem(_p(b, "bullet"), leftIndent=10) for b in role.bullets],
                                  bulletType="bullet", start="•", leftIndent=10, bulletFontSize=8))

    story += _section("Education")
    for e in resume.education:
        story.append(_two_col(Paragraph(f"<b>{escape(e.degree)}</b> | {escape(e.school)}", S["body"]),
                              _p(" | ".join(x for x in (e.location, e.dates) if x), "meta"), width))

    if resume.certifications:
        story += _section("Certifications") + [_p(" • ".join(resume.certifications), "body")]

    doc.build(story)
    return path


def render_notes(resume: TailoredResume, company: str, title: str, day: date | None = None) -> Path:
    """A companion PDF with the ATS alignment summary and interview prep."""
    day = day or date.today()
    folder = settings.output_path / day.isoformat()
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"_Notes - {safe_filename(company)} - {safe_filename(title)}.pdf"
    doc = SimpleDocTemplate(str(path), pagesize=LETTER, leftMargin=0.7 * inch, rightMargin=0.7 * inch,
                            topMargin=0.6 * inch, bottomMargin=0.6 * inch, title=f"Notes - {company} - {title}")
    story: list = [_p(f"{company} | {title}", "name"), Spacer(1, 6)]
    story += _section("ATS Alignment Summary")
    for k in resume.ats_alignment:
        story.append(Paragraph(f"<b>{escape(k.keyword)}</b>: {escape(k.placed_in)}", S["body"]))
    story += _section("Interview Preparation & Positioning")
    story.append(ListFlowable([ListItem(_p(t, "bullet"), leftIndent=10) for t in resume.interview_prep],
                              bulletType="bullet", start="•", leftIndent=10, bulletFontSize=8))
    doc.build(story)
    return path
