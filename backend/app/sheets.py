"""Google Sheets access: the job tracker and the Do Not Apply list."""

from datetime import date
from functools import lru_cache

import gspread

from .config import settings
from .models import Job


@lru_cache
def _client() -> gspread.Client:
    return gspread.service_account(filename=settings.google_service_account_file)


def _jobs_ws() -> gspread.Worksheet:
    return _client().open_by_key(settings.jobs_sheet_id).worksheet(settings.jobs_worksheet)


def _dna_ws() -> gspread.Worksheet:
    return _client().open_by_key(settings.do_not_apply_sheet_id).worksheet(settings.do_not_apply_worksheet)


def _header_index(header: list[str], name: str) -> int:
    for i, h in enumerate(header):
        if h.strip().lower() == name.strip().lower():
            return i
    raise KeyError(f"Column '{name}' not found in sheet header {header}")


def today_label(d: date | None = None) -> str:
    """The sheet stores dates like '10/22' (month/day, no padding)."""
    d = d or date.today()
    return f"{d.month}/{d.day}"


def list_jobs(only_today: bool = True, include_done: bool = False) -> list[Job]:
    rows = _jobs_ws().get_all_values()
    if not rows:
        return []
    header = rows[0]
    i_date = _header_index(header, settings.col_date)
    i_company = _header_index(header, settings.col_company)
    i_link = _header_index(header, settings.col_link)
    i_tail = _header_index(header, settings.col_tailored)
    today = today_label()

    def cell(r: list[str], i: int) -> str:
        return r[i].strip() if i < len(r) else ""

    jobs = []
    for n, r in enumerate(rows[1:], start=2):
        job = Job(row=n, date=cell(r, i_date), company=cell(r, i_company),
                  link=cell(r, i_link), tailored=cell(r, i_tail))
        if not job.link:
            continue
        if only_today and job.date != today:
            continue
        if not include_done and job.tailored.lower() == "done":
            continue
        jobs.append(job)
    return jobs


def get_job(row: int) -> Job:
    ws = _jobs_ws()
    header = ws.row_values(1)
    values = ws.row_values(row)

    def cell(name: str) -> str:
        i = _header_index(header, name)
        return values[i].strip() if i < len(values) else ""

    return Job(row=row, date=cell(settings.col_date), company=cell(settings.col_company),
               link=cell(settings.col_link), tailored=cell(settings.col_tailored))


def set_tailored(row: int, value: str) -> None:
    ws = _jobs_ws()
    col = _header_index(ws.row_values(1), settings.col_tailored) + 1
    ws.update_cell(row, col, value)


def do_not_apply_companies() -> list[str]:
    return [c.strip() for c in _dna_ws().col_values(1)[1:] if c.strip()]


def add_to_do_not_apply(company: str) -> bool:
    """Append the company unless it is already listed. Returns True if added."""
    existing = {c.lower() for c in do_not_apply_companies()}
    if company.strip().lower() in existing:
        return False
    _dna_ws().append_row([company.strip()], value_input_option="USER_ENTERED")
    return True


def delete_job_row(row: int, expected_link: str) -> None:
    """Delete a row from the job sheet, after checking it is still the same job."""
    ws = _jobs_ws()
    current = get_job(row)
    if current.link != expected_link:
        raise ValueError("The sheet changed since it was loaded; refresh and try again.")
    ws.delete_rows(row)
