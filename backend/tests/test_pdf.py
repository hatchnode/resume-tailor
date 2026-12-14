from pypdf import PdfReader

from app import pdf
from app.config import settings
from app.models import Education, KeywordPlacement, Role, SkillGroup, TailoredResume


def sample():
    return TailoredResume(
        name="Jamie Cook", headline="Senior AI Engineer", contact_line="Ocala, FL • (000) 000-0000 • LinkedIn • me@example.com",
        summary="Builds LLM systems & agents <with> evals.",
        competencies=[SkillGroup(category="Applied AI", items=["RAG", "MCP", "LangGraph"])],
        experience=[Role(company="Acme", title="AI Engineer", location="Remote", dates="2022 - Present",
                         bullets=["Built a RAG service that cut support time 30%.", "Reduced latency 40%."])],
        education=[Education(degree="MS Computer Science", school="University of Miami", location="Miami, FL", dates="2018")],
        certifications=[], ats_alignment=[KeywordPlacement(keyword="RAG", placed_in="Summary")],
        interview_prep=["Explain the RAG eval loop."],
    )


def test_render(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "output_dir", str(tmp_path))
    path = pdf.render_resume(sample(), "Acme/Inc", "AI Engineer")
    assert path.exists() and path.parent.parent == tmp_path
    text = PdfReader(path).pages[0].extract_text()
    assert "PROFESSIONAL EXPERIENCE" in text and "<with>" in text
    assert pdf.render_notes(sample(), "Acme", "AI Engineer").exists()
