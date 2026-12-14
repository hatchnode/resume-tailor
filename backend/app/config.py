"""App settings, read from environment variables or backend/.env."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Claude
    claude_model: str = "claude-opus-5-5"
    claude_effort: str = "high"

    # Google Sheets (service account JSON key; share both sheets with its email)
    google_service_account_file: str = "service_account.json"
    jobs_sheet_id: str = ""
    jobs_worksheet: str = "Sheet1"
    do_not_apply_sheet_id: str = ""
    do_not_apply_worksheet: str = "Sheet1"

    # Column headers in the job sheet
    col_date: str = "Date"
    col_company: str = "Company"
    col_link: str = "Link"
    col_tailored: str = "Tailored"

    # Resume
    candidate_name: str = "Jamie Cook"
    master_resume_path: str = "master_resume.pdf"
    output_dir: str = "output"

    # CORS origin for the Next.js frontend
    frontend_origin: str = "http://localhost:3000"

    @property
    def output_path(self) -> Path:
        return Path(self.output_dir)


settings = Settings()
