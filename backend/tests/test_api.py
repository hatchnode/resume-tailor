from fastapi.testclient import TestClient

from app import main
from app.config import settings
from app.models import Flag, Screening

from .test_pdf import sample

client = TestClient(main.app)


def fake_screen(flags=(), closed=False):
    return lambda jd, hints: Screening(company="Acme", title="AI Engineer", location="Remote, US",
                                       closed=closed, flags=list(flags))


def test_adhoc_done(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "output_dir", str(tmp_path))
    monkeypatch.setattr(main, "screen", fake_screen())
    monkeypatch.setattr(main, "tailor", lambda jd, c, t: sample())
    r = client.post("/api/tailor", json={"company": "Acme", "jd_text": "Remote AI engineer role."})
    assert r.status_code == 200 and r.json()["status"] == "done"
    pdf = client.get(r.json()["pdf_url"])
    assert pdf.status_code == 200 and pdf.headers["content-type"] == "application/pdf"


def test_adhoc_warned(monkeypatch):
    monkeypatch.setattr(main, "screen", fake_screen([Flag(type="onsite", evidence="on-site in Seattle")]))
    r = client.post("/api/tailor", json={"company": "Acme", "jd_text": "On-site in Seattle."})
    assert r.json()["status"] == "warned"


def test_adhoc_closed(monkeypatch):
    monkeypatch.setattr(main, "screen", fake_screen())
    r = client.post("/api/tailor", json={"company": "Acme", "jd_text": "This job is no longer accepting applications."})
    assert r.json()["status"] == "closed"


def test_file_traversal_blocked():
    assert client.get("/api/files/2026-12-14/..%2F..%2Fapp%2Fmain.py").status_code in (400, 404)
