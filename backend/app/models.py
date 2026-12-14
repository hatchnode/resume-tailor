"""Pydantic models shared by the API and the Claude calls."""

from typing import Literal

from pydantic import BaseModel, Field

FlagType = Literal["clearance", "cybersecurity", "government", "non_us", "hybrid", "onsite"]


# ---------- Sheet ----------

class Job(BaseModel):
    row: int = Field(description="1-based row number in the job sheet")
    date: str = ""
    company: str = ""
    link: str = ""
    tailored: str = ""


# ---------- Screening ----------

class Flag(BaseModel):
    type: FlagType
    evidence: str = Field(description="Short quote from the job description that triggered the flag")


class Screening(BaseModel):
    company: str
    title: str
    location: str
    closed: bool = Field(description="True if the posting says it is closed, filled, or no longer accepting applications")
    flags: list[Flag]


# ---------- Tailored resume ----------

class SkillGroup(BaseModel):
    category: str
    items: list[str]


class Role(BaseModel):
    company: str
    title: str
    location: str
    dates: str
    bullets: list[str]


class Education(BaseModel):
    degree: str
    school: str
    location: str
    dates: str


class KeywordPlacement(BaseModel):
    keyword: str
    placed_in: str = Field(description="Where it was integrated, e.g. 'Summary', 'Skills: Applied AI', 'Acme bullet 2'")


class TailoredResume(BaseModel):
    name: str
    headline: str = Field(description="One-line positioning statement under the name, aligned to the target role")
    contact_line: str = Field(description="Location, phone, LinkedIn, email exactly as in the master resume")
    summary: str
    competencies: list[SkillGroup] = Field(description="Technical & Core Competencies section")
    experience: list[Role]
    education: list[Education]
    certifications: list[str]
    ats_alignment: list[KeywordPlacement]
    interview_prep: list[str] = Field(description="Talking points for speaking naturally to the updated experience")


# ---------- API ----------

class TailorRequest(BaseModel):
    jd_text: str | None = Field(default=None, description="Paste the JD here when the site blocks fetching")
    force: bool = Field(default=False, description="Tailor even if warning flags were found")


class AdhocTailorRequest(BaseModel):
    company: str
    title: str = ""
    jd_text: str


class TailorResult(BaseModel):
    status: Literal["done", "warned", "closed", "needs_jd"]
    screening: Screening | None = None
    resume: TailoredResume | None = None
    pdf_url: str | None = None
    message: str = ""
