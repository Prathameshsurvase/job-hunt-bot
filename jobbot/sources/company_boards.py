"""Public job-board APIs of Greenhouse, Lever and Ashby, for companies you choose."""
import logging

from ..http import TIMEOUT
from ..models import Job
from ..util import strip_html
from . import SourceSkipped

NAME = "Company boards"
log = logging.getLogger(__name__)


def fetch(cfg, session):
    companies = cfg["sources"]["company_boards"].get("companies") or []
    if not companies:
        raise SourceSkipped("no companies listed in config.yaml")
    jobs, errors = [], []
    for c in companies:
        try:
            jobs.extend(_fetch_one(c, session))
        except Exception as exc:
            errors.append(f"{c.get('name')}: {exc}")
            log.warning("Board failed for %s: %s", c.get("name"), exc)
    if errors and len(errors) == len(companies):
        raise RuntimeError("all company boards failed; last error: " + errors[-1])
    return jobs


def _fetch_one(c, session):
    ats, slug, name = c["ats"].lower(), c["slug"], c.get("name", c["slug"])
    if ats == "greenhouse":
        r = session.get(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs",
                        params={"content": "true"}, timeout=TIMEOUT)
        r.raise_for_status()
        return [Job(
            title=j.get("title", ""), company=name,
            location=(j.get("location") or {}).get("name", ""),
            url=j.get("absolute_url", ""), source=f"{name} (Greenhouse)",
            description=strip_html(j.get("content", "")),
            posted=(j.get("updated_at") or "")[:10],
        ) for j in r.json().get("jobs", [])]
    if ats == "lever":
        host = c.get("host", "api.lever.co")   # use api.eu.lever.co for EU accounts
        r = session.get(f"https://{host}/v0/postings/{slug}", params={"mode": "json"}, timeout=TIMEOUT)
        r.raise_for_status()
        out = []
        for j in r.json():
            cat = j.get("categories") or {}
            out.append(Job(
                title=j.get("text", ""), company=name, location=cat.get("location", ""),
                url=j.get("hostedUrl", ""), source=f"{name} (Lever)",
                description=strip_html(j.get("descriptionPlain") or j.get("description", "")),
                job_type=cat.get("commitment", "") or "",
            ))
        return out
    if ats == "ashby":
        r = session.get(f"https://api.ashbyhq.com/posting-api/job-board/{slug}", timeout=TIMEOUT)
        r.raise_for_status()
        return [Job(
            title=j.get("title", ""), company=name, location=j.get("location", "") or "",
            url=j.get("jobUrl") or j.get("applyUrl", ""), source=f"{name} (Ashby)",
            description=strip_html(j.get("descriptionPlain") or j.get("descriptionHtml", "")),
            posted=(j.get("publishedAt") or "")[:10],
            job_type=(j.get("employmentType") or ""),
            remote_hint=bool(j.get("isRemote")),
        ) for j in r.json().get("jobs", [])]
    raise ValueError(f"unknown ats '{ats}' (use greenhouse, lever or ashby)")
