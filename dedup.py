#!/usr/bin/env python3
"""
Cross-platform job application deduplication.

Checks both LinkedIn (applications_log.json) and Indeed (indeed/application_log.json)
to prevent applying to the same company+role on both platforms.

Usage:
    from dedup import is_already_applied, normalize_job_key

    if is_already_applied("Senior Product Manager", "Meta"):
        print("Already applied — skip")
"""

import json
import re
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
LINKEDIN_LOG = BASE_DIR / "applications_log.json"
INDEED_LOG = BASE_DIR.parent / "indeed" / "applications_log.json"


def normalize_job_key(title, company):
    """Normalize title+company into a dedup key.

    Strips noise words, lowercases, removes punctuation.
    Returns 'company::title' slug for comparison.
    """
    def _clean(s):
        s = s.lower().strip()
        # Remove common noise
        for noise in [
            "- remote", "- hybrid", "(remote)", "(hybrid)", "(nyc)", "(new york)",
            "100% remote", "- 100% remote",
            "maternity leave cover", "maternity cover",
            "- contract", "(contract)",
        ]:
            s = s.replace(noise, "")
        # Remove leading/trailing punctuation and whitespace
        s = re.sub(r'[^a-z0-9\s]', '', s)
        # Collapse whitespace
        s = re.sub(r'\s+', ' ', s).strip()
        return s

    return f"{_clean(company)}::{_clean(title)}"


def _load_linkedin_jobs():
    """Load applied jobs from LinkedIn log → set of normalized keys."""
    keys = set()
    try:
        with open(LINKEDIN_LOG) as f:
            data = json.load(f)
        entries = data if isinstance(data, list) else data.get("applications", [])
        for entry in entries:
            # New format (entries 51+): direct company + title fields
            if entry.get("company") and entry.get("title"):
                keys.add(normalize_job_key(entry["title"], entry["company"]))

            notes = entry.get("notes", "")

            # Format 1: "Title @ Company, LinkedIn Easy Apply, ..."
            if " @ " in notes:
                parts = notes.split(",")[0]  # "Title @ Company"
                title_part, company_part = parts.rsplit(" @ ", 1)
                keys.add(normalize_job_key(title_part.strip(), company_part.strip()))

            # Format 2: "Company: X. Role: Y." (LinkedIn Easy Apply via job_agent)
            elif "Company:" in notes and "Role:" in notes:
                company_match = re.search(r'Company:\s*(.+?)\.', notes)
                role_match = re.search(r'Role:\s*(.+?)\.', notes)
                if company_match and role_match:
                    keys.add(normalize_job_key(
                        role_match.group(1).strip(),
                        company_match.group(1).strip(),
                    ))

            # Format 3: "Company, Title, Location, ..." (manual ATS entries)
            elif "," in notes:
                parts = [p.strip() for p in notes.split(",")]
                if len(parts) >= 2:
                    keys.add(normalize_job_key(parts[1], parts[0]))

            # Also add raw job_id for direct matching
            if entry.get("job_id"):
                keys.add(entry["job_id"])
    except Exception:
        pass
    return keys


def _load_indeed_jobs():
    """Load applied jobs from Indeed log → set of normalized keys."""
    keys = set()
    try:
        with open(INDEED_LOG) as f:
            data = json.load(f)
        entries = data if isinstance(data, list) else data.get("applications", [])
        for entry in entries:
            title = entry.get("title", "")
            company = entry.get("company", "")
            if title and company:
                keys.add(normalize_job_key(title, company))
            if entry.get("job_id"):
                keys.add(entry["job_id"])
    except Exception:
        pass
    return keys


def get_all_applied_keys():
    """Get all applied job keys from both platforms."""
    return _load_linkedin_jobs() | _load_indeed_jobs()


def is_already_applied(title, company):
    """Check if we've already applied to this role on ANY platform."""
    key = normalize_job_key(title, company)
    all_keys = get_all_applied_keys()
    return key in all_keys
