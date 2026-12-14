"""Load the master resume as plain text (PDF, .txt or .md)."""

from functools import lru_cache
from pathlib import Path

from pypdf import PdfReader

from .config import settings


@lru_cache
def master_resume_text() -> str:
    path = Path(settings.master_resume_path)
    if not path.exists():
        raise FileNotFoundError(f"Master resume not found at {path.resolve()}. Set MASTER_RESUME_PATH in backend/.env.")
    if path.suffix.lower() == ".pdf":
        return "\n".join(page.extract_text() or "" for page in PdfReader(path).pages).strip()
    return path.read_text(encoding="utf-8").strip()
