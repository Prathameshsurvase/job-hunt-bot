"""Remotive public API. Terms: link back to the job URL and credit Remotive."""
from ..http import TIMEOUT
from ..models import Job
from ..util import strip_html

NAME = "Remotive"


def fetch(cfg, session):
    jobs = []
    for category in cfg["sources"]["remotive"].get("categories", ["design"]):
        r = session.get("https://remotive.com/api/remote-jobs",
                        params={"category": category}, timeout=TIMEOUT)
        r.raise_for_status()
        for item in r.json().get("jobs", []):
            jobs.append(Job(
                title=item.get("title", "").strip(),
                company=item.get("company_name", "") or "Unknown company",
                location=item.get("candidate_required_location", "") or "Remote",
                url=item.get("url", ""),
                source=NAME,
                description=strip_html(item.get("description", ""), 3000),
                posted=(item.get("publication_date") or "")[:10],
                job_type=(item.get("job_type") or "").replace("_", " "),
                remote_hint=True,
                default_region="Remote",
            ))
    return jobs
