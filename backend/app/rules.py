"""Deterministic warning rules.

A fast keyword scan that runs before Claude. Its hits are passed to Claude's
screening step as hints, and Claude decides whether each one really applies
(e.g. "hybrid search" is a skill, not a hybrid work arrangement).
"""

import re

from .models import Flag

PATTERNS: dict[str, list[str]] = {
    "clearance": [r"security clearance", r"\bclearance\b", r"\bTS/SCI\b", r"\btop secret\b", r"\bsecret clearance\b",
                  r"\bpublic trust\b", r"\bpolygraph\b"],
    "cybersecurity": [r"\bcyber ?security\b", r"\bcyber\b", r"\bSOC analyst\b", r"\bthreat (?:detection|intelligence)\b",
                      r"\bpenetration test"],
    "government": [r"\bfederal (?:government|agency|contract)", r"\bgovernment (?:agency|client|contract)",
                   r"\bDoD\b", r"\bDepartment of (?:Defense|Homeland|Veterans)", r"\bU\.?S\.? citizens? only\b",
                   r"\bmust be a U\.?S\.? citizen\b", r"\bITAR\b"],
    "non_us": [r"\b(?:India|Canada|United Kingdom|UK|Germany|Poland|Philippines|Brazil|Mexico|Argentina|Portugal|Spain|"
               r"Netherlands|Ireland|Singapore|Australia|Israel|Romania|Ukraine|Colombia|Pakistan|Vietnam|Japan)\b(?:-based| only| remote)",
               r"\bEMEA\b", r"\bLATAM\b", r"\bAPAC\b"],
    "hybrid": [r"\bhybrid\b(?! search| retrieval| model| cloud| approach| rag)", r"\b\d days? (?:a|per) week in (?:the )?office\b"],
    "onsite": [r"\bon-?site\b", r"\bin-office\b", r"\bin office\b", r"\brelocat(?:e|ion) (?:to|required)\b"],
}

CLOSED_PATTERNS = [
    r"no longer accepting applications", r"this (?:job|position|posting) (?:is|has been) (?:closed|filled)",
    r"job (?:is )?no longer available", r"position has been filled", r"posting (?:is )?closed",
    r"job posting was not found", r"no longer listed",
]


def _snippet(text: str, m: re.Match, width: int = 60) -> str:
    start, end = max(0, m.start() - width), min(len(text), m.end() + width)
    return " ".join(text[start:end].split())


def scan(jd_text: str) -> list[Flag]:
    hits: list[Flag] = []
    for flag_type, patterns in PATTERNS.items():
        for p in patterns:
            m = re.search(p, jd_text, flags=re.IGNORECASE)
            if m:
                hits.append(Flag(type=flag_type, evidence=_snippet(jd_text, m)))
                break
    return hits


def looks_closed(jd_text: str) -> bool:
    return any(re.search(p, jd_text, flags=re.IGNORECASE) for p in CLOSED_PATTERNS)
