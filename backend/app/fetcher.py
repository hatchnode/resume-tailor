"""Fetch a job posting and extract the job description text.

Order of attempts:
1. Public ATS APIs (Greenhouse, Lever, Ashby) when the URL matches.
2. schema.org JobPosting JSON-LD embedded in the page.
3. Visible page text.

Sites with logins or bot checks will return little text; the caller then asks
the user to paste the JD by hand.
"""

import html
import json
import re
from urllib.parse import parse_qs, unquote, urlparse

import httpx
from bs4 import BeautifulSoup

MIN_JD_CHARS = 600
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/131.0 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9",
}


class FetchError(Exception):
    pass


def _html_to_text(markup: str) -> str:
    soup = BeautifulSoup(html.unescape(markup), "html.parser")
    for tag in soup(["script", "style", "noscript", "svg", "header", "footer", "nav"]):
        tag.decompose()
    text = soup.get_text("\n")
    return re.sub(r"\n\s*\n+", "\n\n", text).strip()


def _unwrap(url: str) -> str:
    """Follow LinkedIn 'safety/go' redirect links to the real posting."""
    parsed = urlparse(url)
    if "linkedin.com" in parsed.netloc and parsed.path.startswith("/safety/go"):
        target = parse_qs(parsed.query).get("url")
        if target:
            return unquote(target[0])
    return url


def _greenhouse(client: httpx.Client, url: str) -> str | None:
    p = urlparse(url)
    m = re.search(r"/([^/]+)/jobs/(\d+)", p.path)
    job_id = parse_qs(p.query).get("gh_jid", [None])[0]
    if "greenhouse.io" in p.netloc and m:
        board, job_id = m.group(1), m.group(2)
    elif job_id:
        return None  # embedded board on a company site: board token unknown
    else:
        return None
    r = client.get(f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs/{job_id}")
    if r.status_code != 200:
        return None
    data = r.json()
    return f"{data.get('title', '')}\n{data.get('location', {}).get('name', '')}\n\n{_html_to_text(data.get('content', ''))}"


def _lever(client: httpx.Client, url: str) -> str | None:
    p = urlparse(url)
    if "jobs.lever.co" not in p.netloc:
        return None
    parts = [x for x in p.path.split("/") if x]
    if len(parts) < 2:
        return None
    r = client.get(f"https://api.lever.co/v0/postings/{parts[0]}/{parts[1]}")
    if r.status_code != 200:
        return None
    d = r.json()
    lists = "\n".join(f"{x.get('text', '')}\n{_html_to_text(x.get('content', ''))}" for x in d.get("lists", []))
    return f"{d.get('text', '')}\n{d.get('categories', {}).get('location', '')}\n\n{d.get('descriptionPlain', '')}\n{lists}\n{d.get('additionalPlain', '')}"


def _ashby(client: httpx.Client, url: str) -> str | None:
    p = urlparse(url)
    if "jobs.ashbyhq.com" not in p.netloc:
        return None
    parts = [x for x in p.path.split("/") if x]
    if len(parts) < 2:
        return None
    org, job_id = parts[0], parts[1]
    r = client.get(f"https://api.ashbyhq.com/posting-api/job-board/{org}")
    if r.status_code != 200:
        return None
    for job in r.json().get("jobs", []):
        if job.get("id") == job_id:
            return (f"{job.get('title', '')}\n{job.get('location', '')} "
                    f"({'remote' if job.get('isRemote') else 'not remote'})\n\n{job.get('descriptionPlain', '')}")
    return "This job posting is closed or no longer listed on the company's Ashby job board."


def _json_ld(soup: BeautifulSoup) -> str | None:
    for tag in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(tag.string or "")
        except json.JSONDecodeError:
            continue
        items = data if isinstance(data, list) else data.get("@graph", [data])
        for item in items:
            if isinstance(item, dict) and item.get("@type") == "JobPosting":
                loc = item.get("jobLocation") or {}
                if isinstance(loc, list):
                    loc = loc[0] if loc else {}
                addr = (loc.get("address") or {}) if isinstance(loc, dict) else {}
                where = ", ".join(str(addr.get(k, "")) for k in ("addressLocality", "addressRegion", "addressCountry") if addr.get(k))
                remote = item.get("jobLocationType", "")
                return f"{item.get('title', '')}\n{where} {remote}\n\n{_html_to_text(item.get('description', ''))}"
    return None


def fetch_job_description(url: str, timeout: float = 20.0) -> str:
    """Return the JD text, or raise FetchError if the page is blocked or too thin."""
    url = _unwrap(url)
    with httpx.Client(headers=HEADERS, follow_redirects=True, timeout=timeout) as client:
        for api in (_greenhouse, _lever, _ashby):
            try:
                text = api(client, url)
            except (httpx.HTTPError, ValueError):
                text = None
            if text:
                return text.strip()

        try:
            r = client.get(url)
        except httpx.HTTPError as e:
            raise FetchError(f"Could not reach the page: {e}") from e
        if r.status_code in (401, 403, 429):
            raise FetchError(f"The site blocked automated access (HTTP {r.status_code}).")
        if r.status_code == 404:
            return "This job posting was not found (HTTP 404). It is likely closed."
        if r.status_code >= 400:
            raise FetchError(f"The site returned HTTP {r.status_code}.")

        soup = BeautifulSoup(r.text, "html.parser")
        text = _json_ld(soup) or _html_to_text(r.text)

    if len(text) < MIN_JD_CHARS:
        raise FetchError("The page has too little text (it may need a login or JavaScript). Paste the JD instead.")
    return text
