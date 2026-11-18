"""Fetch -> filter -> dedupe -> rank -> build the digest."""
import logging
from collections import Counter
from datetime import datetime
from zoneinfo import ZoneInfo

import yaml

from . import digest, drafts, links, state
from .filters import classify, detect_region
from .sources import SourceSkipped
from .sources import adzuna, company_boards, gmail_alerts, remotive, weworkremotely
from .util import job_keys

log = logging.getLogger(__name__)

SOURCES = [
    ("adzuna", adzuna), ("remotive", remotive), ("weworkremotely", weworkremotely),
    ("company_boards", company_boards), ("gmail_alerts", gmail_alerts),
]
TIER_ORDER = {"A": 0, "B": 1, "C": 2}


def load_config(path="config.yaml"):
    with open(path, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def now_local(cfg):
    return datetime.now(ZoneInfo(cfg["digest"].get("timezone", "Asia/Kolkata")))


def collect(cfg, session):
    """Run every enabled source. A failing source never stops the others."""
    jobs, status = [], []
    for key, module in SOURCES:
        if not cfg["sources"].get(key, {}).get("enabled", False):
            continue
        try:
            found = module.fetch(cfg, session)
            jobs.extend(found)
            status.append(f"{module.NAME} OK ({len(found)})")
        except SourceSkipped as exc:
            status.append(f"{module.NAME} skipped ({exc})")
        except Exception as exc:
            log.error("source %s failed: %s", key, exc)
            status.append(f"{module.NAME} FAILED ({str(exc)[:80]})")
    return jobs, status


def select(jobs, cfg, seen):
    """Filter, dedupe and rank. Returns (candidates, filter_stats)."""
    reasons, candidates, batch_keys = Counter(), [], set()
    for job in jobs:
        if not job.title or not job.url:
            reasons["missing title or link"] += 1
            continue
        keep, why = classify(job, cfg)
        if not keep:
            reasons[why] += 1
            continue
        detect_region(job, cfg)
        keys = job_keys(job)
        if any(k in seen or k in batch_keys for k in keys):
            reasons["already seen"] += 1
            continue
        batch_keys.update(keys)
        job._keys = keys  # remembered so we can mark it seen once it is actually sent
        candidates.append(job)
    candidates.sort(key=lambda j: (TIER_ORDER[j.tier], -j.score))
    return candidates, reasons


def build_sections(candidates, cfg):
    d = cfg["digest"]
    cap, ai_cap = d["max_per_section"], d["ai_builder_max"]
    ai = [j for j in candidates if j.ai_builder][:ai_cap]
    chosen = {id(j) for j in ai}
    sections = [("AI Builder", ai)]
    for region in ("India", "Remote", "Abroad"):
        pool = [j for j in candidates if j.region == region and id(j) not in chosen]
        picked = pool[:cap]
        chosen.update(id(j) for j in picked)
        sections.append((region, picked))
    shown = [j for _, js in sections for j in js]
    return sections, shown


def build_context(cfg, sections, shown, reasons, status, followups, today, warning=""):
    d = cfg["digest"]
    top = [j for j in shown if j.tier == "A" or j.ai_builder][: d["cover_notes_max"]]
    note_drafts = [(j, drafts.build_cover_note(j, cfg, index=i)) for i, j in enumerate(top)]
    bank = drafts.load_answer_bank() if d.get("include_answer_bank") else {}
    answers = [(k, v) for k, v in bank.items() if v.strip().upper() != "TODO"]
    todo = sum(1 for v in bank.values() if v.strip().upper() == "TODO")
    skipped = ", ".join(f"{n} {r}" for r, n in reasons.most_common(4))
    return {
        "date_str": today.strftime("%d %b %Y"),
        "sections": sections,
        "stats": f"Filtered out: {sum(reasons.values())}" + (f" ({skipped})." if skipped else "."),
        "status": status,
        "followups": followups,
        "links": links.build_search_links(cfg),
        "drafts": note_drafts,
        "answers": answers,
        "todo_count": todo,
        "warning": warning,
    }
