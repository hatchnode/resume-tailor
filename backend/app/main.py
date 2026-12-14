"""FastAPI app: the job list, the tailoring pipeline, and the Do Not Apply action.

Run from backend/:  uvicorn app.main:app --reload
"""

from datetime import date
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import rules, sheets
from .config import settings
from .fetcher import FetchError, fetch_job_description
from .models import AdhocTailorRequest, Job, Screening, TailoredResume, TailorRequest, TailorResult
from .pdf import render_notes, render_resume
from .tailor import screen, tailor

app = FastAPI(title="Resume Tailor")
app.add_middleware(CORSMiddleware, allow_origins=[settings.frontend_origin], allow_methods=["*"], allow_headers=["*"])


def _pdf_url(path: Path) -> str:
    rel = path.resolve().relative_to(settings.output_path.resolve())
    return f"/api/files/{rel.as_posix()}"


def _screen(jd_text: str) -> Screening:
    hints = rules.scan(jd_text)
    result = screen(jd_text, hints)
    if rules.looks_closed(jd_text):
        result.closed = True
    return result


def _tailor_and_render(jd_text: str, company: str, title: str) -> tuple[TailoredResume, str]:
    resume = tailor(jd_text, company, title)
    path = render_resume(resume, company, title)
    render_notes(resume, company, title)
    return resume, _pdf_url(path)


def _run_pipeline(jd_text: str, company: str, force: bool) -> TailorResult:
    screening = _screen(jd_text)
    company = company or screening.company
    if screening.closed:
        return TailorResult(status="closed", screening=screening, message="The posting is closed.")
    if screening.flags and not force:
        kinds = ", ".join(sorted({f.type for f in screening.flags}))
        return TailorResult(status="warned", screening=screening, message=f"Not tailored. Warnings: {kinds}.")
    resume, url = _tailor_and_render(jd_text, company, screening.title or "Role")
    return TailorResult(status="done", screening=screening, resume=resume, pdf_url=url, message="Tailored.")


@app.get("/api/health")
def health() -> dict:
    return {"ok": True, "model": settings.claude_model, "today": sheets.today_label()}


@app.get("/api/jobs", response_model=list[Job])
def list_jobs(today_only: bool = True, include_done: bool = False) -> list[Job]:
    return sheets.list_jobs(only_today=today_only, include_done=include_done)


@app.post("/api/jobs/{row}/tailor", response_model=TailorResult)
def tailor_job(row: int, body: TailorRequest) -> TailorResult:
    job = sheets.get_job(row)
    if not job.link:
        raise HTTPException(404, f"Row {row} has no job link.")
    if job.tailored.lower() == "done" and not body.force:
        return TailorResult(status="done", message="Already tailored.")

    jd_text = body.jd_text
    if not jd_text:
        try:
            jd_text = fetch_job_description(job.link)
        except FetchError as e:
            return TailorResult(status="needs_jd", message=str(e))

    result = _run_pipeline(jd_text, job.company, body.force)
    if result.status == "closed":
        sheets.set_tailored(row, "Closed")
    elif result.status == "warned":
        sheets.set_tailored(row, "Warned: " + ", ".join(sorted({f.type for f in result.screening.flags})))
    elif result.status == "done":
        sheets.set_tailored(row, "done")
    return result


@app.post("/api/tailor", response_model=TailorResult)
def tailor_adhoc(body: AdhocTailorRequest) -> TailorResult:
    """Tailor from a pasted JD without touching the sheet."""
    return _run_pipeline(body.jd_text, body.company, force=False)


class DoNotApplyRequest(BaseModel):
    link: str


@app.post("/api/jobs/{row}/do-not-apply")
def do_not_apply(row: int, body: DoNotApplyRequest) -> dict:
    """Add the company to the Do Not Apply list and remove the row from the job sheet."""
    job = sheets.get_job(row)
    if job.link != body.link:
        raise HTTPException(409, "The sheet changed since it was loaded; refresh and try again.")
    if not job.company:
        raise HTTPException(400, f"Row {row} has no company name.")
    added = sheets.add_to_do_not_apply(job.company)
    sheets.delete_job_row(row, body.link)
    return {"company": job.company, "added": added, "removed_row": row}


@app.get("/api/files/{day}/{name}")
def get_file(day: str, name: str) -> FileResponse:
    try:
        date.fromisoformat(day)
    except ValueError:
        raise HTTPException(400, "Bad date.")
    base = settings.output_path.resolve()
    path = (base / day / name).resolve()
    if base not in path.parents or not path.is_file() or path.suffix != ".pdf":
        raise HTTPException(404, "File not found.")
    return FileResponse(path, media_type="application/pdf", filename=path.name)
