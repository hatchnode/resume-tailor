# Resume Tailor

A small full-stack app that runs my daily job-application routine:

1. Read today's job links from a Google Sheet (rows whose **Tailored** column isn't `done`).
2. Fetch each posting and extract the job description (public ATS APIs for Greenhouse, Lever and Ashby, then schema.org JSON-LD, then page text). Sites that need a login or block bots fall back to **paste the JD**.
3. Screen it: a keyword scan plus a Claude check flag **clearance, cybersecurity, government, non-US, hybrid, onsite** and **closed** postings.
4. Tailor the master resume with Claude (`claude-opus-5-5`, structured output) using my tailoring prompt.
5. Render an ATS-friendly PDF to `output/<YYYY-MM-DD>/`, plus a notes PDF with the ATS alignment summary and interview prep.
6. Update the sheet: `done`, `Closed`, or `Warned: …`. Warned jobs can be sent to the **Do Not Apply** sheet and removed from the job sheet with one click.

```
frontend/  Next.js (App Router) UI: job list, Tailor / Tailor all, paste-JD fallback, PDF preview
backend/   FastAPI: Sheets, fetcher, rules, Claude calls, PDF rendering
```

## Setup

### 1. Google service account (one time)

1. In [Google Cloud Console](https://console.cloud.google.com/), create a project and enable the **Google Sheets API**.
2. Create a **service account**, add a JSON key, and save it as `backend/service_account.json`.
3. Share both spreadsheets (job tracker and Do Not Apply) with the service account's email as **Editor**.

### 2. Backend

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate          # Windows  (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env          # macOS/Linux: cp .env.example .env
```

Edit `backend/.env`:

- `ANTHROPIC_API_KEY`: your Claude API key (or run `ant auth login` and leave it empty).
- `MASTER_RESUME_PATH`: path to your master resume (`.pdf`, `.txt` or `.md`).
- `OUTPUT_DIR`: where tailored PDFs go, e.g. `D:\Resumes\Jamie Cook`.
- Sheet IDs and worksheet names are prefilled; column headers default to `Date`, `Company`, `Link`, `Tailored`.

Run it:

```bash
uvicorn app.main:app --reload --port 8000
```

API docs: http://localhost:8000/docs

### 3. Frontend

```bash
cd frontend
npm install
copy .env.local.example .env.local   # macOS/Linux: cp
npm run dev
```

Open http://localhost:3000.

## API

| Method | Path | What it does |
|---|---|---|
| GET | `/api/jobs?today_only=true` | Rows to tailor (today, not `done`) |
| POST | `/api/jobs/{row}/tailor` | Fetch, screen, tailor, render, update sheet. Body: `{ "jd_text": null, "force": false }` |
| POST | `/api/jobs/{row}/do-not-apply` | Add the company to Do Not Apply and delete the row. Body: `{ "link": "<row link>" }` |
| POST | `/api/tailor` | Tailor from a pasted JD without touching the sheet |
| GET | `/api/files/{date}/{name}` | Download a generated PDF |

`status` in a tailor result is one of `done`, `warned`, `closed`, `needs_jd`.

## Tests

```bash
cd backend
pytest
```

The tests cover the warning rules, PDF rendering and the API flow with Claude and Sheets stubbed out.

## Ideas for next steps

- Daily scheduled run (Windows Task Scheduler or cron calling `/api/jobs` then `/tailor` for each row).
- ATS keyword score before/after, and a side-by-side diff against the master resume.
- SQLite history of every tailored version.
