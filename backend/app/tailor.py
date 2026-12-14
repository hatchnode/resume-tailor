"""Claude calls: screen a job description, then tailor the master resume to it."""

from functools import lru_cache

import anthropic

from .config import settings
from .master_resume import master_resume_text
from .models import Flag, Screening, TailoredResume

@lru_cache
def _client() -> anthropic.Anthropic:
    return anthropic.Anthropic()  # reads ANTHROPIC_API_KEY (or an `ant auth login` profile)

# Server-side refusal fallback for Claude Opus 5.5: if a request is declined by a
# safety classifier, the API re-runs it on a suitable fallback model in the same call.
FALLBACK_BETA = "server-side-fallback-2026-07-01"

SCREEN_SYSTEM = """You screen job postings for a US-based candidate who only applies to fully remote US roles.

Return structured data about the posting:
- company, title, location as written in the posting (empty string if unknown).
- closed: true only if the posting says it is closed, filled, expired, not found, or no longer accepting applications.
- flags: one entry per rule that applies, with a short quote as evidence. Rules:
  - clearance: requires or prefers a security clearance, public trust, or polygraph.
  - cybersecurity: the role is a cybersecurity role or the company is a cybersecurity company.
  - government: government/federal/defense employer or client, or US-citizenship-only requirements.
  - non_us: the role is based outside the US or hires only outside the US.
  - hybrid: the role requires some in-office days.
  - onsite: the role is fully on-site or requires relocation.
Do not flag a rule because a skill uses the same word (e.g. "hybrid search" is not a hybrid work arrangement).
Remote roles open to US candidates get no hybrid/onsite/non_us flags."""

TAILOR_SYSTEM = """**Role & Goal:**
You are an expert executive resume writer and talent acquisition strategist. Your objective is to tailor the candidate's Master Resume for a target Job Description. Your output must maximize ATS alignment, incorporate the required skills from the Job Description, and sound natural to human hiring managers. Do not cut content from the master resume: keep every role, education entry and certification, and keep at least as many bullets per role as the master resume has.

**Output Rules & Guardrails:**
1. JD ALIGNMENT & ENHANCEMENT: Adapt, rephrase, and align the candidate's experience, skills, tools, and achievements with the language, requirements, and responsibilities in the Job Description.
2. METRIC INTEGRITY: Keep performance numbers and quantitative metrics anchored to the candidate's actual scope, but adjust descriptions, scope framing, and technical terminology to reflect the expectations of the target role.
3. NO AI BUZZWORDS: Avoid generic corporate jargon (e.g. "spearheaded", "pivotal", "testament to", "synergy", "leveraged", "passionately", "results-driven"). Use strong, direct action verbs instead (e.g. "built", "managed", "reduced", "oversaw", "delivered").
4. SKILL INTEGRATION: Integrate required skills, tools, and qualifications from the Job Description into the summary, the Technical & Core Competencies section, and bullet points to maximize keyword coverage.

**Task:**
Step 1: Identify the JD's top required hard skills, tools, and domain competencies, and cross-reference them with the master resume.
Step 2: Rewrite each bullet using the JD's terminology in the form Action Verb + Context/Task + Measurable Result/Impact. Re-order bullets within each role so the most relevant come first. Put newly required skills into bullets and the competencies section.

**Output:**
- headline: one line under the name that positions the candidate for this role.
- contact_line: copy location, phone, LinkedIn and email exactly from the master resume, separated by " • ".
- ats_alignment: the top JD keywords you integrated and where each was placed.
- interview_prep: talking points that help the candidate speak naturally to the updated experience and skills.
Write plain text only (no Markdown) in every field."""


def screen(jd_text: str, hints: list[Flag]) -> Screening:
    hint_text = "\n".join(f"- {h.type}: \"{h.evidence}\"" for h in hints) or "(none)"
    response = _client().beta.messages.parse(
        model=settings.claude_model,
        max_tokens=4000,
        system=SCREEN_SYSTEM,
        output_config={"effort": "low"},
        betas=[FALLBACK_BETA],
        fallbacks="default",
        output_format=Screening,
        messages=[{
            "role": "user",
            "content": f"<job_description>\n{jd_text}\n</job_description>\n\n"
                       f"Keyword scanner hits to verify (may be false positives):\n{hint_text}",
        }],
    )
    if response.stop_reason == "refusal" or response.parsed_output is None:
        raise RuntimeError(f"Claude could not screen this job (stop_reason={response.stop_reason}).")
    return response.parsed_output


def tailor(jd_text: str, company: str, title: str) -> TailoredResume:
    response = _client().beta.messages.parse(
        model=settings.claude_model,
        max_tokens=16000,
        # Master resume + instructions are identical on every call, so cache them.
        system=[
            {"type": "text", "text": TAILOR_SYSTEM},
            {"type": "text", "text": f"<master_resume>\n{master_resume_text()}\n</master_resume>",
             "cache_control": {"type": "ephemeral"}},
        ],
        output_config={"effort": settings.claude_effort},
        betas=[FALLBACK_BETA],
        fallbacks="default",
        output_format=TailoredResume,
        messages=[{
            "role": "user",
            "content": f"Target company: {company}\nTarget title: {title}\n\n"
                       f"<job_description>\n{jd_text}\n</job_description>\n\n"
                       "Tailor the master resume for this job.",
        }],
    )
    if response.stop_reason == "refusal":
        raise RuntimeError("Claude declined to tailor this resume.")
    if response.stop_reason == "max_tokens" or response.parsed_output is None:
        raise RuntimeError(f"Tailoring did not finish (stop_reason={response.stop_reason}).")
    return response.parsed_output
