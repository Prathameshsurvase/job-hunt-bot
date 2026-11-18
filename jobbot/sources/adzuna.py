"""Adzuna job search API (free key from developer.adzuna.com)."""
import logging
import os
import time

from ..http import TIMEOUT
from ..models import Job
from ..util import strip_html
from . import SourceSkipped

NAME = "Adzuna"
log = logging.getLogger(__name__)

COUNTRY_NAMES = {
    "in": "India", "gb": "United Kingdom", "de": "Germany", "ca": "Canada",
    "au": "Australia", "us": "United States", "fr": "France", "nl": "Netherlands",
    "sg": "Singapore", "nz": "New Zealand", "pl": "Poland", "at": "Austria",
    "ch": "Switzerland", "it": "Italy", "es": "Spain", "za": "South Africa",
}


def fetch(cfg, session):
    acfg = cfg["sources"]["adzuna"]
    app_id, app_key = os.environ.get("ADZUNA_APP_ID"), os.environ.get("ADZUNA_APP_KEY")
    if not (app_id and app_key):
        raise SourceSkipped("ADZUNA_APP_ID / ADZUNA_APP_KEY not set")

    jobs, errors, calls = [], [], 0
    for country, phrases in acfg["searches"].items():
        for phrase in phrases:
            calls += 1
            url = f"https://api.adzuna.com/v1/api/jobs/{country}/search/1"
            params = {
                "app_id": app_id,
                "app_key": app_key,
                "results_per_page": acfg.get("results_per_page", 50),
                "what_phrase": phrase,
                "max_days_old": acfg.get("max_days_old", 3),
                "sort_by": "date",
                "content-type": "application/json",
            }
            try:
                r = session.get(url, params=params, timeout=TIMEOUT)
                if r.status_code in (401, 403):
                    raise RuntimeError(f"Adzuna rejected the API key (HTTP {r.status_code})")
                r.raise_for_status()
                for item in r.json().get("results", []):
                    jobs.append(_to_job(item, country))
            except RuntimeError:
                raise  # bad credentials: stop early
            except Exception as exc:  # one failed search must not kill the rest
                errors.append(f"{country}/{phrase}: {exc}")
                log.warning("Adzuna search failed (%s / %s): %s", country, phrase, exc)
            time.sleep(acfg.get("pause_seconds", 1.5))
    if calls and len(errors) == calls:
        raise RuntimeError("all Adzuna searches failed; last error: " + errors[-1])
    return jobs


def _to_job(item, country):
    loc = (item.get("location") or {}).get("display_name", "")
    country_name = COUNTRY_NAMES.get(country, country.upper())
    if country_name.lower() not in loc.lower():
        loc = f"{loc}, {country_name}" if loc else country_name
    jtype = " ".join(x for x in (item.get("contract_time"), item.get("contract_type")) if x)
    return Job(
        title=item.get("title", "").strip(),
        company=(item.get("company") or {}).get("display_name", "") or "Unknown company",
        location=loc,
        url=item.get("redirect_url", ""),
        source=NAME,
        description=strip_html(item.get("description", ""), 1500),
        posted=(item.get("created") or "")[:10],
        job_type=jtype,
    )
